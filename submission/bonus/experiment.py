"""Thực nghiệm Bonus B (chạy từ gốc repo):
    python submission/bonus/experiment.py --work work/after --before work/before --review qc/review_log.csv --out submission/bonus/results

A. Seeded: chèn 16 ca (8 lỗi, 8 hợp lệ) vào một đoạn "yên tĩnh" của clip thật trong work/after, chạy checker và
   `dms_lab check` gốc, chỉ tính flag MỚI chồng lên đoạn đã chèn. Ground truth ghi sẵn trong CASES.
B. Dữ liệu thật: chạy checker trên work/before và work/after, đối chiếu từng flag với qc/review_log.csv.
Không sửa file nào trong work/: mọi thay đổi làm trên bản sao trong bộ nhớ / thư mục tạm.
"""
from __future__ import annotations

import argparse, copy, csv, json, shutil, sys, tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from dms_lab.config import load_config
from dms_lab.base_checks import run_checks
from dms_lab.events import expected_event_attr
from submission.bonus.bonus_temporal import EXTENSION

# (case_id, kind, mô tả, rule kỳ vọng hoặc None, các span (offset tính từ đầu đoạn yên tĩnh))
CASES = [
    ("I01", "invalid", "eyes_closed 15 frame (dưới ngưỡng 1 frame)", "X_TEMPORAL_NEAR_THRESHOLD", [("eye", 10, 24, "closed")]),
    ("I02", "invalid", "eyes_closed 17 frame (trên ngưỡng 1 frame)", "X_TEMPORAL_NEAR_THRESHOLD", [("eye", 10, 26, "closed")]),
    ("I03", "invalid", "yawn 29 frame", "X_TEMPORAL_NEAR_THRESHOLD", [("mouth", 10, 38, "yawn")]),
    ("I04", "invalid", "gaze=phone 31 frame", "X_TEMPORAL_NEAR_THRESHOLD", [("gaze", 10, 40, "phone")]),
    ("I05", "invalid", "yawn 20 + 2 frame unknown + 15", "X_TEMPORAL_BROKEN_EVENT",
     [("mouth", 10, 29, "yawn"), ("mouth", 30, 31, "unknown"), ("mouth", 32, 46, "yawn")]),
    ("I06", "invalid", "eyes_closed 10 + 1 frame open + 10", "X_TEMPORAL_BROKEN_EVENT", [("eye", 10, 19, "closed"), ("eye", 21, 30, "closed")]),
    ("I07", "invalid", "gaze=phone island 1 frame", "X_TEMPORAL_STATE_ISLAND", [("gaze", 20, 20, "phone")]),
    ("I08", "invalid", "head=down island 2 frame", "X_TEMPORAL_STATE_ISLAND", [("head", 20, 21, "down")]),
    ("V01", "valid", "chớp mắt 3 frame", None, [("eye", 20, 22, "closed")]),
    ("V02", "valid", "eyes_closed 25 frame (xa ngưỡng)", None, [("eye", 10, 34, "closed")]),
    ("V03", "valid", "gaze=phone 45 frame", None, [("gaze", 5, 49, "phone")]),
    ("V04", "valid", "2 lần ngáp 15 frame cách nhau 8 frame", None, [("mouth", 5, 19, "yawn"), ("mouth", 28, 42, "yawn")]),
    ("V05", "valid", "quay đầu trái 4 frame", None, [("head", 20, 23, "left")]),
    ("V06", "valid", "gaze=unknown 1 frame có review_reason=blur", None, [("gaze", 20, 20, "unknown"), ("review_reason", 20, 20, "blur")]),
    ("V07", "valid", "eye=half 2 frame", None, [("eye", 20, 21, "half"), ("eye_left", 20, 21, "half"), ("eye_right", 20, 21, "half")]),
    ("V08", "valid", "mouth=talk 10 frame", None, [("mouth", 20, 29, "talk")]),
]
SPAN = 55
EYE_FIELDS = ("eye_left", "eye_right")


def rd(p):
    return list(csv.DictReader(open(p, encoding="utf-8")))


def wr(p, rows, cols=None):
    cols = cols or list(rows[0])
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)


def quiet_window(rows, need=SPAN + 10):
    ok = lambda r: (r["eye"], r["mouth"], r["head"], r["gaze"], r["review_reason"]) == ("open", "closed", "front", "road", "none")
    s = None
    for i, r in enumerate(rows):
        if ok(r):
            s = i if s is None else s
            if i - s + 1 >= need:
                return s + 5
        else:
            s = None
    return None


def overlaps(iss, clip, a, b):
    return iss.clip_id == clip and int(iss.source_frame_start) <= b and int(iss.source_frame_end) >= a


def seeded(work: Path, cfg, out: Path):
    states = rd(work / "states.csv")
    clips = sorted({r["clip_id"] for r in states})
    by = {c: sorted([r for r in states if r["clip_id"] == c], key=lambda r: int(r["task_frame"])) for c in clips}
    carrier = next(c for c in clips if quiet_window(by[c]) is not None)
    w0 = quiet_window(by[carrier])
    tax = cfg.taxonomy["events"]
    base_ext = EXTENSION.run(SimpleNamespace(states=states, cfg=cfg))
    res = []
    for cid, kind, desc, exp_rule, spans in CASES:
        rows = copy.deepcopy(by[carrier])
        for field, s, e, v in spans:
            for i in range(w0 + s, w0 + e + 1):
                rows[i][field] = v
                if field == "eye":
                    for f2 in EYE_FIELDS:
                        rows[i][f2] = v
        for name, d in tax.items():   # gán event attr đúng chính sách v1.1 -> ca seeded là "nhãn nhất quán với luật"
            vals = expected_event_attr(rows, d["evidence"]["field"], d["evidence"]["value"], d["rule"], cfg.fps_num, cfg.fps_den)
            for r, v in zip(rows, vals):
                r[d["attribute"]] = v
        mod = [r for r in states if r["clip_id"] != carrier] + rows
        a, b = int(rows[w0]["source_frame"]), int(rows[w0 + SPAN - 1]["source_frame"])
        new_ext = [i for i in EXTENSION.run(SimpleNamespace(states=mod, cfg=cfg)) if overlaps(i, carrier, a, b)
                   and not any(overlaps(j, carrier, int(i.source_frame_start), int(i.source_frame_end)) and j.rule_id == i.rule_id for j in base_ext)]
        with tempfile.TemporaryDirectory() as td:
            for f in ("landmarks.csv", "faces.csv", "events.csv", "unknown.csv", "normalization_report.json"):
                if (work / f).exists():
                    shutil.copy(work / f, Path(td) / f)
            wr(Path(td) / "states.csv", mod, list(states[0]))
            base_new = [i for i in run_checks(Path(td), cfg)[0] if i.clip_id == carrier and str(i.source_frame_start).isdigit()
                        and overlaps(i, carrier, a, b) and i.rule_id.startswith(("EVENT", "UNKNOWN"))]
        hit = bool(new_ext) if exp_rule is None else any(i.rule_id == exp_rule for i in new_ext)
        pred = "flag" if new_ext else "no_flag"
        res.append({"case_id": cid, "kind": kind, "description": desc, "ground_truth": "flag" if kind == "invalid" else "no_flag",
                    "expected_rule": exp_rule or "", "prediction": pred, "rules_fired": ";".join(sorted({i.rule_id for i in new_ext})),
                    "correct_rule": "yes" if (exp_rule and hit) else ("n/a" if not exp_rule else "no"),
                    "base_check_flags": ";".join(sorted({i.rule_id for i in base_new}))})
    wr(out / "seeded_cases.csv", res)
    tp = sum(r["ground_truth"] == "flag" and r["prediction"] == "flag" and r["correct_rule"] == "yes" for r in res)
    fn = sum(r["ground_truth"] == "flag" for r in res) - tp
    fp = sum(r["ground_truth"] == "no_flag" and r["prediction"] == "flag" for r in res)
    tn = sum(r["ground_truth"] == "no_flag" and r["prediction"] == "no_flag" for r in res)
    base_tp = sum(r["ground_truth"] == "flag" and r["base_check_flags"] != "" for r in res)
    return {"carrier_clip": carrier, "window_start_frame": int(by[carrier][w0]["source_frame"]), "cases": len(res),
            "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": tp / (tp + fp) if tp + fp else None, "recall": tp / (tp + fn) if tp + fn else None,
            "false_positive_rate": fp / (fp + tn) if fp + tn else None,
            "base_check_detects_invalid": base_tp, "base_check_invalid_total": tp + fn}


def real(work: Path, cfg, review: list[dict], label: str):
    states = rd(work / "states.csv")
    out = []
    for i in EXTENSION.run(SimpleNamespace(states=states, cfg=cfg)):
        a, b = int(i.source_frame_start), int(i.source_frame_end)
        hits = [r for r in review if r["clip_id"] == i.clip_id and str(r["source_frame_start"]).isdigit()
                and int(r["source_frame_start"]) <= b and int(r["source_frame_end"]) >= a and r["status"] in ("fixed", "confirmed", "unresolved")]
        out.append({"run": label, "rule_id": i.rule_id, "clip_id": i.clip_id, "start": a, "end": b, "field": i.field, "observed": i.observed,
                    "overlaps_review_log": ";".join(sorted({f"{r['rule_id']}:{r['status']}" for r in hits}))})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="work/after"); ap.add_argument("--before", default="work/before")
    ap.add_argument("--review", default="qc/review_log.csv"); ap.add_argument("--out", default="submission/bonus/results")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    cfg = load_config(None)
    m = seeded(Path(a.work), cfg, out)
    review = rd(a.review) if Path(a.review).exists() else []
    flags = real(Path(a.before), cfg, review, "before") + real(Path(a.work), cfg, review, "after")
    wr(out / "real_flags.csv", flags, ["run", "rule_id", "clip_id", "start", "end", "field", "observed", "overlaps_review_log", ])
    for lab in ("before", "after"):
        f = [x for x in flags if x["run"] == lab]
        m[f"real_{lab}_flags"] = len(f)
        m[f"real_{lab}_by_rule"] = {r: sum(x["rule_id"] == r for x in f) for r in EXTENSION.rule_ids}
        m[f"real_{lab}_overlap_confirmed_errors"] = sum(bool(x["overlaps_review_log"]) for x in f)
    m["note"] = "Seeded experiment trên 1 clip thật + chạy trên dữ liệu thật của nhóm; không phải đánh giá trên tập độc lập."
    (out / "metrics.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(m, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
