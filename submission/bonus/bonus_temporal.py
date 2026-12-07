"""Bonus B — Temporal consistency checker (read-only) cho Day 21 DMS.

Chỉ ĐỌC states.csv đã normalize, không sửa nhãn. Bổ sung cho `dms_lab check`, không lặp lại luật có sẵn:
EVENT_DURATION / EVENT_STATE_CONFLICT / EVENT_UNKNOWN đã bắt event ngắn, event lệch evidence và event bị bỏ sót.

Rule (đều là severity "review" = đề nghị người xem lại, không kết luận nhãn sai):
  X_TEMPORAL_NEAR_THRESHOLD  đoạn evidence (eye=closed / mouth=yawn / gaze=phone) dài trong khoảng ±1 frame quanh ngưỡng
                             (15/16/17 với eyes_closed, 29/30/31 với yawn/phone): lệch biên 1 frame là đổi kết luận event.
  X_TEMPORAL_BROKEN_EVENT    hai đoạn evidence cách nhau 1–2 frame, gộp lại thì đạt ngưỡng nhưng từng đoạn riêng thì không
                             (event bị ngắt bởi một frame open/unknown/blur...).
  X_TEMPORAL_STATE_ISLAND    giá trị gaze/head/mouth chỉ kéo dài 1–2 frame, kẹp giữa hai đoạn cùng một giá trị khác
                             (dấu hiệu keyframe nhầm trong CVAT track mode). Bỏ qua island unknown/occluded đã có review_reason.

Không kiểm tra island của `eye`: chớp mắt 1–3 frame là hành vi thật.
Ngưỡng lấy từ config/taxonomy.v1.1.yaml (rule gt_half_s / ge_1s) và fps của config, không hard-code theo 30 fps.
"""
from __future__ import annotations

from collections import defaultdict

from dms_lab.report import Issue

MAX_GAP = 2          # frame: khoảng ngắt tối đa coi là "event bị ngắt"
MAX_ISLAND = 2       # frame: độ dài tối đa của một island
NEAR = 1             # frame: biên độ quanh ngưỡng
ISLAND_FIELDS = ("gaze", "head", "mouth")
UNOBSERVABLE = {"unknown", "occluded"}
DEFAULT_EVENTS = {  # dùng khi không có cfg (unit test)
    "eyes_closed": {"field": "eye", "value": "closed", "min_frames": 16},
    "yawn": {"field": "mouth", "value": "yawn", "min_frames": 30},
    "phone": {"field": "gaze", "value": "phone", "min_frames": 30},
}


def event_defs(cfg) -> dict:
    if cfg is None:
        return DEFAULT_EVENTS
    from dms_lab.timeutil import min_frames
    out = {}
    for name, d in cfg.taxonomy["events"].items():
        out[name] = {"field": d["evidence"]["field"], "value": d["evidence"]["value"],
                     "min_frames": min_frames(d["rule"], cfg.fps_num, cfg.fps_den)}
    return out


def _runs(vals, pred):
    out, s = [], None
    for i, v in enumerate(vals):
        if pred(v):
            s = i if s is None else s
        elif s is not None:
            out.append((s, i - 1)); s = None
    if s is not None:
        out.append((s, len(vals) - 1))
    return out


def _value_runs(vals):
    """[(start, end, value)] cho chuỗi giá trị liên tiếp giống nhau."""
    out = []
    for i, v in enumerate(vals):
        if out and out[-1][2] == v and out[-1][1] == i - 1:
            out[-1] = (out[-1][0], i, v)
        else:
            out.append((i, i, v))
    return out


def _by_clip(states):
    g = defaultdict(list)
    for r in states:
        g[r.get("clip_id", "")].append(r)
    for rows in g.values():
        rows.sort(key=lambda r: int(r["task_frame"]))
    return g


def _sf(rows, i):
    return int(rows[i].get("source_frame") or rows[i]["task_frame"])


def _issue(rule, clip, rows, s, e, field, observed, expected):
    a, b = _sf(rows, s), _sf(rows, e)
    return Issue(rule, "review", clip_id=clip, source_frame_start=a, source_frame_end=b, field=field,
                 observed=observed, expected=expected, evidence_ref=f"states.csv {clip} frame {a}..{b}")


def check_near_threshold(clip, rows, ev):
    out, last = [], len(rows) - 1
    for name, d in ev.items():
        thr = d["min_frames"]
        for s, e in _runs(rows, lambda r: r.get(d["field"]) == d["value"]):
            n = e - s + 1
            if s == 0 or e == last or abs(n - thr) > NEAR:   # chạm biên clip: thuộc partial_event, không xét ở đây
                continue
            attr = rows[s].get(f"{name}_event", "")
            out.append(_issue("X_TEMPORAL_NEAR_THRESHOLD", clip, rows, s, e, f"{name}_event",
                              f"{d['field']}={d['value']} {n} frames (ngưỡng {thr}); {name}_event={attr}",
                              f"xác nhận lại frame bắt đầu/kết thúc (end+1): lệch 1 frame sẽ đổi kết luận event"))
    return out


def check_broken(clip, rows, ev):
    out = []
    for name, d in ev.items():
        thr = d["min_frames"]
        rr = _runs(rows, lambda r: r.get(d["field"]) == d["value"])
        for (s1, e1), (s2, e2) in zip(rr, rr[1:]):
            gap = s2 - e1 - 1
            if 1 <= gap <= MAX_GAP and (e2 - s1 + 1) >= thr and min(e1 - s1 + 1, e2 - s2 + 1) < thr:
                gv = "/".join(sorted({rows[i].get(d["field"], "") for i in range(e1 + 1, s2)}))
                out.append(_issue("X_TEMPORAL_BROKEN_EVENT", clip, rows, s1, e2, f"{name}_event",
                                  f"{d['field']}={d['value']} {e1 - s1 + 1}+{e2 - s2 + 1} frame, ngắt {gap} frame ({gv})",
                                  f"gộp {e2 - s1 + 1} frame >= {thr}: xem frame ngắt là nhãn thật hay keyframe nhầm"))
    return out


def check_islands(clip, rows):
    out = []
    for field in ISLAND_FIELDS:
        vr = _value_runs([r.get(field, "") for r in rows])
        for (_, _, pv), (s, e, v), (_, _, nv) in zip(vr, vr[1:], vr[2:]):
            if e - s + 1 > MAX_ISLAND or pv != nv:
                continue
            if v in UNOBSERVABLE and all(rows[i].get("review_reason", "none") not in ("none", "") for i in range(s, e + 1)):
                continue   # unknown/occluded có lý do: island hợp lệ (vd. frame mờ)
            out.append(_issue("X_TEMPORAL_STATE_ISLAND", clip, rows, s, e, field,
                              f"{field}={v} {e - s + 1} frame giữa {field}={pv}",
                              f"xem lại keyframe: giá trị thật hay nhảy nhãn 1–2 frame"))
    return out


class TemporalExtension:
    name = "Bonus B — temporal consistency"
    rule_ids = ("X_TEMPORAL_NEAR_THRESHOLD", "X_TEMPORAL_BROKEN_EVENT", "X_TEMPORAL_STATE_ISLAND")

    def run(self, ctx):
        ev = event_defs(getattr(ctx, "cfg", None))
        out = []
        for clip, rows in _by_clip(ctx.states).items():
            rows = [r for r in rows if r.get("visible_track", "1") == "1"]
            out += check_near_threshold(clip, rows, ev) + check_broken(clip, rows, ev) + check_islands(clip, rows)
        return out


EXTENSION = TemporalExtension()
