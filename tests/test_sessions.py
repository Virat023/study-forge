import pytest

from study_forge.config import Settings
from study_forge.sessions import (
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
