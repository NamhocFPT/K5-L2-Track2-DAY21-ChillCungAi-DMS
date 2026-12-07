"""Unit test cho Bonus B (chạy: python -m pytest submission/bonus -q). Mỗi rule có ca lỗi và ca hợp lệ."""
from types import SimpleNamespace

from submission.bonus.bonus_temporal import EXTENSION


def clip(n=120, **spans):
    """Clip n frame mặc định open/closed/front/road; spans: field=[(start, end, value), ...]."""
    rows = [{"clip_id": "t", "task_frame": str(i), "source_frame": str(i), "visible_track": "1", "eye": "open",
             "mouth": "closed", "head": "front", "gaze": "road", "review_reason": "none",
             "eyes_closed_event": "false", "yawn_event": "false", "phone_event": "false"} for i in range(n)]
    for field, items in spans.items():
        for s, e, v in items:
            for i in range(s, e + 1):
                rows[i][field] = v
    return rows


def rules(rows):
    return sorted(i.rule_id for i in EXTENSION.run(SimpleNamespace(states=rows, cfg=None)))


# --- X_TEMPORAL_NEAR_THRESHOLD
def test_eyes_closed_15_frames_flagged():
    assert rules(clip(eye=[(20, 34, "closed")])) == ["X_TEMPORAL_NEAR_THRESHOLD"]


def test_yawn_29_frames_flagged():
    assert rules(clip(mouth=[(20, 48, "yawn")])) == ["X_TEMPORAL_NEAR_THRESHOLD"]


def test_eyes_closed_25_frames_not_flagged():
    assert rules(clip(eye=[(20, 44, "closed")])) == []


def test_blink_3_frames_not_flagged():
    assert rules(clip(eye=[(50, 52, "closed")])) == []


def test_partial_event_at_clip_end_not_flagged():
    assert rules(clip(eye=[(105, 119, "closed")])) == []   # 15 frame nhưng chạm cuối clip -> partial_event


# --- X_TEMPORAL_BROKEN_EVENT
def test_yawn_broken_by_unknown_flagged():
    r = rules(clip(mouth=[(10, 29, "yawn"), (30, 31, "unknown"), (32, 46, "yawn")]))
    assert "X_TEMPORAL_BROKEN_EVENT" in r


def test_two_separate_yawns_not_broken():
    assert "X_TEMPORAL_BROKEN_EVENT" not in rules(clip(mouth=[(10, 25, "yawn"), (36, 50, "yawn")]))


# --- X_TEMPORAL_STATE_ISLAND
def test_gaze_island_1_frame_flagged():
    assert rules(clip(gaze=[(40, 40, "phone")])) == ["X_TEMPORAL_STATE_ISLAND"]


def test_head_island_2_frames_flagged():
    assert rules(clip(head=[(40, 41, "down")])) == ["X_TEMPORAL_STATE_ISLAND"]


def test_head_turn_3_frames_not_flagged():
    assert rules(clip(head=[(40, 42, "left")])) == []


def test_unknown_with_reason_not_flagged():
    rows = clip(gaze=[(40, 40, "unknown")], review_reason=[(40, 40, "blur")])
    assert rules(rows) == []


def test_unknown_without_reason_flagged():
    assert rules(clip(head=[(40, 40, "unknown")])) == ["X_TEMPORAL_STATE_ISLAND"]


def test_rule_ids_have_x_prefix():
    assert all(r.startswith("X_") for r in EXTENSION.rule_ids)
