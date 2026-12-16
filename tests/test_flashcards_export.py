import csv
import io
from pathlib import Path

from study_forge import cli
from study_forge.generator.flashcards import (
    Flashcard,
    FlashcardDeck,
    format_flashcards_anki,
    format_flashcards_csv,
)


def test_format_flashcards_csv_and_anki():
    deck = FlashcardDeck(
        topic="Operating Systems",
        cards=[
            Flashcard(
                front="What is a deadlock?",
                back="Circular wait\nwith hold and wait",
                source_ref="Page 2",
            ),
            Flashcard(
                front="Define paging",
                back="Fixed-size block mapping",
                source_ref="Page 3",
            ),
        ],
    )

    csv_text = format_flashcards_csv(deck)
    rows = list(csv.reader(io.StringIO(csv_text)))
    assert rows[0] == ["front", "back", "topic", "source_ref"]
    assert rows[1] == [
        "What is a deadlock?",
        "Circular wait\nwith hold and wait",
        "Operating Systems",
        "Page 2",
    ]

    anki_text = format_flashcards_anki(deck)
    lines = anki_text.splitlines()
    assert lines[0] == "#separator:tab"
    assert lines[1] == "#html:false"
    assert lines[2] == "What is a deadlock?\tCircular wait with hold and wait\tOperating Systems :: Page 2"
    assert lines[3] == "Define paging\tFixed-size block mapping\tOperating Systems :: Page 3"


def test_cli_generate_flashcards_anki_output(tmp_path: Path, monkeypatch, capsys):
    src_md = tmp_path / "notes.md"
    src_md.write_text("# Scheduling\n\nSJF minimizes average waiting time.\n", encoding="utf-8")
    out_txt = tmp_path / "anki_deck.txt"

    def fake_flashcards(doc, *, topic="Active Recall", count=6, model=None, temperature=None, settings=None, max_chars=14000):
        return FlashcardDeck(
            topic=topic,
            cards=[Flashcard(front="What does SJF minimize?", back="Average waiting time", source_ref="Scheduling")],
        )

    monkeypatch.setattr(cli, "generate_flashcards", fake_flashcards)

    exit_code = cli.main(
        [
            "generate",
            str(src_md),
            "--kind",
            "flashcards",
            "--format",
            "anki",
            "--topic",
            "CPU Scheduling",
            "--output",
            str(out_txt),
        ]
    )
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "Saved flashcards" in captured.out
    content = out_txt.read_text(encoding="utf-8")
    assert "#separator:tab" in content
    assert "What does SJF minimize?\tAverage waiting time\tCPU Scheduling :: Scheduling" in content
