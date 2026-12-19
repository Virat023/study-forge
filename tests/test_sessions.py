import pytest

from study_forge.config import Settings
from study_forge.sessions import (
    format_session_bundle_md,
    rename_session,
    filter_sessions,
    StudySession,
    build_session_id,
    delete_session,
    list_sessions,
    load_session,
    save_session,
)


def test_session_round_trip(tmp_path):
    settings = Settings(data_dir=tmp_path)
    assert list_sessions(settings) == []

    sid = build_session_id("Unit 1: COA")
    sess = StudySession(
        session_id=sid,
        topic="Unit 1: COA",
        kind="flashcards",
        sources=["notes.pdf"],
        markdown_output="# Flashcards",
        cards=[{"front": "Q1", "back": "A1", "source_ref": "p.1"}],
    )
    saved_path = save_session(sess, settings)
    assert saved_path.exists()

    listed = list_sessions(settings)
    assert len(listed) == 1
    assert listed[0].session_id == sid

    loaded = load_session(sid, settings)
    assert loaded.topic == "Unit 1: COA"
    assert loaded.cards == [{"front": "Q1", "back": "A1", "source_ref": "p.1"}]

    assert delete_session(sid, settings) is True
    assert delete_session(sid, settings) is False
    assert list_sessions(settings) == []


def test_load_missing_session_raises(tmp_path):
    settings = Settings(data_dir=tmp_path)
    with pytest.raises(FileNotFoundError):
        load_session("does_not_exist", settings)


def test_filter_sessions():
    s1 = StudySession(session_id="a", topic="Operating Systems", kind="flashcards", tags=["deadlock", "midterm"])
    s2 = StudySession(session_id="b", topic="Computer Networks", kind="questions", tags=["tcp"])
    assert len(filter_sessions([s1, s2], query="deadlock")) == 1
    assert filter_sessions([s1, s2], query="deadlock")[0].session_id == "a"
    assert len(filter_sessions([s1, s2], kind="questions")) == 1
    assert filter_sessions([s1, s2], kind="questions")[0].session_id == "b"


def test_rename_and_bundle_session(tmp_path):
    from study_forge.config import Settings
    cfg = Settings(data_dir=tmp_path)
    s = StudySession(
        session_id="net_tcp_1",
        topic="TCP Congestion",
        kind="study_pack",
        tags=["old"],
        markdown_output="AIMD overview",
        cards=[{"front": "AIMD?", "back": "Additive Increase Multiplicative Decrease"}],
    )
    save_session(s, settings=cfg)
    renamed = rename_session("net_tcp_1", "TCP Congestion Control", new_tags=["networks", "exam"], settings=cfg)
    assert renamed.topic == "TCP Congestion Control"
    assert renamed.tags == ["networks", "exam"]
    bundle = format_session_bundle_md(renamed)
    assert "TCP Congestion Control" in bundle
    assert "AIMD?" in bundle

def test_format_merged_session_filename():
    from study_forge.sessions import format_merged_session_filename

    assert format_merged_session_filename("OS Midterm Pack!") == "os-midterm-pack.md"
    assert format_merged_session_filename("   ") == "merged-session.md"

def test_filter_sessions_by_kind():
    from study_forge.sessions import StudySession, filter_sessions_by_kind
    items = [StudySession(session_id="1", topic="A", kind="summary"), StudySession(session_id="2", topic="B", kind="merged")]
    assert len(filter_sessions_by_kind(items, "all")) == 2
    assert [s.session_id for s in filter_sessions_by_kind(items, "merged")] == ["2"]
