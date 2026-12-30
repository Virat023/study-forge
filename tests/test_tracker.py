from datetime import datetime, timedelta, timezone
from study_forge.tracker import build_review_queue
from study_forge.tracker import summarize_mastery
from pathlib import Path
import pytest

from study_forge.tracker import build_revision_plan, get_weak_topics, load_mastery, record_attempt


def test_load_mastery_missing_file_returns_empty(tmp_path: Path):
    missing = tmp_path / "nonexistent.json"
    assert load_mastery(mastery_path=missing) == {}


def test_record_attempt_updates_stats_and_clamps_score(tmp_path: Path):
    mastery_file = tmp_path / "mastery.json"

    record_attempt("OS Paging", 60.0, mastery_path=mastery_file)
    updated = record_attempt("OS Paging", 140.0, mastery_path=mastery_file)

    rec = updated["OS Paging"]
    assert rec.attempts == 2
    assert rec.last_score == 100.0
    assert rec.best_score == 100.0
    assert rec.average_score == 80.0
    assert rec.updated_at != ""


def test_record_attempt_rejects_empty_topic(tmp_path: Path):
    mastery_file = tmp_path / "mastery.json"
    with pytest.raises(ValueError):
        record_attempt("   ", 75.0, mastery_path=mastery_file)


def test_get_weak_topics_filters_and_sorts_by_average(tmp_path: Path):
    mastery_file = tmp_path / "mastery.json"
    record_attempt("TCP Congestion", 55.0, mastery_path=mastery_file)
    record_attempt("Routing Protocols", 90.0, mastery_path=mastery_file)
    record_attempt("Subnetting", 68.0, mastery_path=mastery_file)

    weak = get_weak_topics(threshold=70.0, mastery_path=mastery_file)
    assert [w.topic for w in weak] == ["TCP Congestion", "Subnetting"]


def test_build_revision_plan_prioritizes_and_recommends(tmp_path: Path):
    mastery_file = tmp_path / "mastery.json"
    record_attempt("Deadlocks", 40.0, mastery_path=mastery_file)
    record_attempt("Scheduling", 80.0, mastery_path=mastery_file)
    record_attempt("Scheduling", 60.0, mastery_path=mastery_file)
    record_attempt("Strong Topic", 92.0, mastery_path=mastery_file)

    plan = build_revision_plan(threshold=75.0, mastery_path=mastery_file)
    assert [item.topic for item in plan] == ["Deadlocks", "Scheduling"]
    assert [item.priority for item in plan] == [1, 2]
    assert "Re-read source notes" in plan[0].suggested_action
    assert "Recent dip" in plan[1].suggested_action


def test_summarize_mastery(tmp_path):
    mfile = tmp_path / "mastery.json"
    assert summarize_mastery(mastery_path=mfile).topic_count == 0
    record_attempt("OS Scheduling", 60.0, mastery_path=mfile)
    record_attempt("DBMS Indexing", 90.0, mastery_path=mfile)
    summary = summarize_mastery(mastery_path=mfile)
    assert summary.topic_count == 2
    assert summary.total_attempts == 2
    assert summary.weakest_topic == "OS Scheduling"
    assert summary.strongest_topic == "DBMS Indexing"
    assert summary.overall_average == 75.0


def test_build_review_queue_ranks_weak_and_overdue_topics(tmp_path):
    mfile = tmp_path / "mastery.json"
    record_attempt("Deadlocks", 45.0, mastery_path=mfile)
    record_attempt("Deadlocks", 50.0, mastery_path=mfile)
    record_attempt("Virtual Memory", 88.0, mastery_path=mfile)
    record_attempt("Virtual Memory", 92.0, mastery_path=mfile)

    now = datetime.now(timezone.utc) + timedelta(days=20)
    queue = build_review_queue(threshold=75.0, max_items=2, now=now, mastery_path=mfile)
    assert len(queue) == 2
    assert queue[0].rank == 1
    assert queue[0].topic == "Deadlocks"
    assert queue[0].due_now is True
    assert queue[1].rank == 2
    assert queue[1].days_since_review >= 19.0

def test_export_mastery_csv_and_json(tmp_path):
    import json
    from study_forge.tracker import export_mastery_csv, export_mastery_json, record_attempt

    m_path = tmp_path / "mastery.json"
    assert export_mastery_csv(mastery_path=m_path).strip() == "topic,attempts,average_score,best_score,last_score,updated_at"
    assert json.loads(export_mastery_json(mastery_path=m_path)) == []

    record_attempt(topic="OS: Deadlocks, Recovery", score_pct=60.0, mastery_path=m_path)
    record_attempt(topic="DBMS BCNF", score_pct=92.0, mastery_path=m_path)

    csv_out = export_mastery_csv(mastery_path=m_path)
    assert '"OS: Deadlocks, Recovery"' in csv_out
    assert csv_out.index("OS: Deadlocks, Recovery") < csv_out.index("DBMS BCNF")

    json_out = json.loads(export_mastery_json(mastery_path=m_path))
    assert len(json_out) == 2
    assert json_out[0]["topic"] == "OS: Deadlocks, Recovery"
    assert json_out[1]["topic"] == "DBMS BCNF"

def test_build_mastery_chart_rows():
    from study_forge.tracker import build_mastery_chart_rows

    assert build_mastery_chart_rows({}) == []

    sample = {
        "Graphs": {"average_score": 88.4, "best_score": 92.0, "attempts": 3},
        "DP": {"average_score": 45.0, "best_score": 50.0, "attempts": 2},
        "OS Scheduling": {"average_score": 72.5, "best_score": 75.0, "attempts": 4},
    }
    rows = build_mastery_chart_rows(sample)
    assert [r["topic"] for r in rows] == ["DP", "OS Scheduling", "Graphs"]
    assert [r["status"] for r in rows] == ["Weak", "Developing", "Strong"]
    assert rows[0]["average_score"] == 45.0
    assert rows[2]["best_score"] == 92.0

def test_compute_study_streak():
    from study_forge.tracker import compute_study_streak

    assert compute_study_streak({}, today="2026-12-18") == {"current_streak": 0, "attempts_today": 0}
    sample = {
        "OS": {"last_reviewed": "2026-12-18T10:00:00"},
        "CN": {"last_reviewed": "2026-12-17T09:00:00"},
        "DBMS": {"last_reviewed": "2026-12-15T08:00:00"},
    }
    assert compute_study_streak(sample, today="2026-12-18") == {"current_streak": 2, "attempts_today": 1}

def test_compute_daily_goal_progress():
    from study_forge.tracker import compute_daily_goal_progress

    assert compute_daily_goal_progress(0, target=5) == {"attempts_today": 0, "target": 5, "ratio": 0.0, "remaining": 5, "goal_met": False}
    assert compute_daily_goal_progress(2, target=5) == {"attempts_today": 2, "target": 5, "ratio": 0.4, "remaining": 3, "goal_met": False}
    assert compute_daily_goal_progress(5, target=5) == {"attempts_today": 5, "target": 5, "ratio": 1.0, "remaining": 0, "goal_met": True}
    assert compute_daily_goal_progress(8, target=5) == {"attempts_today": 8, "target": 5, "ratio": 1.0, "remaining": 0, "goal_met": True}

def test_build_mastery_chart_rows_accepts_record_models():
    from study_forge.tracker import TopicMasteryRecord, build_mastery_chart_rows

    rows = build_mastery_chart_rows(
        {
            "DBMS": TopicMasteryRecord(
                topic="DBMS",
                attempts=3,
                best_score=95.0,
                last_score=90.0,
                average_score=88.5,
            )
        }
    )
    assert len(rows) == 1
    assert rows[0]["topic"] == "DBMS"
    assert rows[0]["average_score"] == 88.5
    assert rows[0]["best_score"] == 95.0
    assert rows[0]["attempts"] == 3
    assert rows[0]["status"] == "Strong"

def test_get_stat_and_streak_normalize_record_and_dict():
    from datetime import datetime, timezone
    from study_forge.tracker import TopicMasteryRecord, _get_stat, compute_study_streak

    now_iso = datetime.now(timezone.utc).isoformat()
    rec = TopicMasteryRecord(
        topic="OS",
        attempts=2,
        best_score=90.0,
        last_score=85.0,
        average_score=87.5,
        updated_at=now_iso,
    )

    assert _get_stat(rec, "average_score", 0.0) == 87.5
    assert _get_stat({"average_score": 72.0}, "average_score", 0.0) == 72.0
    assert _get_stat(rec, "missing_field", "fallback") == "fallback"

    streak_rec = compute_study_streak({"OS": rec})
    streak_dict = compute_study_streak({"OS": {"attempts": 2, "updated_at": now_iso}})
    assert streak_rec == streak_dict
