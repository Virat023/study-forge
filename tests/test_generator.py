from pathlib import Path
from types import SimpleNamespace
import pytest

from study_forge.config import Settings
from study_forge.generator import flashcards, llm, questions, summaries
from study_forge.ingestion.document_loader import DocumentChunk, LoadedDocument


class _FakeClient:
    def __init__(self, host: str, reply_text: str = "Mocked response", should_fail: bool = False):
        self.host = host
        self.reply_text = reply_text
        self.should_fail = should_fail
        self.last_kwargs = None

    def list(self):
        if self.should_fail:
            raise RuntimeError("connection refused")
        return SimpleNamespace(models=[SimpleNamespace(model="qwen3:1.7b")])

    def chat(self, **kwargs):
        if self.should_fail:
            raise RuntimeError("chat failed")
        self.last_kwargs = kwargs
        return SimpleNamespace(message=SimpleNamespace(content=self.reply_text))


def _sample_doc() -> LoadedDocument:
    return LoadedDocument(
        source_path=Path("networks_unit3.md"),
        source_name="networks_unit3.md",
        file_type="md",
        chunks=[
            DocumentChunk(
                chunk_id=1,
                source_name="networks_unit3.md",
                file_type="md",
                section_title="Congestion Control",
                text="AIMD increases cwnd by 1 MSS per RTT and halves cwnd on packet loss.",
            ),
            DocumentChunk(
                chunk_id=2,
                source_name="networks_unit3.md",
                file_type="md",
                section_title="Throughput Formula",
                text="Approximate throughput is (0.75 * W_max * MSS) / RTT.",
            ),
        ],
    )


def test_check_ollama_health_success(monkeypatch):
    fake = _FakeClient("http://127.0.0.1:11434")
    monkeypatch.setattr(llm, "build_client", lambda _cfg=None: fake)

    ok, msg = llm.check_ollama_health(Settings())
    assert ok is True
    assert "1 model(s)" in msg


def test_check_ollama_health_failure(monkeypatch):
    fake = _FakeClient("http://127.0.0.1:11434", should_fail=True)
    monkeypatch.setattr(llm, "build_client", lambda _cfg=None: fake)

    ok, msg = llm.check_ollama_health(Settings())
    assert ok is False
    assert "unreachable" in msg.lower()


def test_generate_text_passes_model_and_temperature(monkeypatch):
    fake = _FakeClient("http://127.0.0.1:11434", reply_text="  Structured notes  ")
    monkeypatch.setattr(llm, "build_client", lambda _cfg=None: fake)

    out = llm.generate_text(
        "Explain TCP sliding window",
        system_prompt="Be concise.",
        model="qwen3:1.7b",
        temperature=0.1,
        settings=Settings(),
    )
    assert out == "Structured notes"
    assert fake.last_kwargs["model"] == "qwen3:1.7b"
    assert fake.last_kwargs["options"]["temperature"] == 0.1
    assert fake.last_kwargs["messages"][0]["role"] == "system"


def test_generate_text_rejects_empty_prompt():
    with pytest.raises(ValueError):
        llm.generate_text("   ")


def test_generate_text_raises_llm_client_error_on_failure(monkeypatch):
    fake = _FakeClient("http://127.0.0.1:11434", should_fail=True)
    monkeypatch.setattr(llm, "build_client", lambda _cfg=None: fake)

    with pytest.raises(llm.LLMClientError):
        llm.generate_text("Explain DNS", settings=Settings())


def test_generate_concept_summary_and_extract_formulas(monkeypatch):
    captured = []

    def fake_gen(prompt, **kwargs):
        captured.append((prompt, kwargs.get("system_prompt", "")))
        return "Grounded output"

    monkeypatch.setattr(summaries, "generate_text", fake_gen)
    doc = _sample_doc()

    summary_out = summaries.generate_concept_summary(doc, topic="Congestion Control", settings=Settings())
    formula_out = summaries.extract_formulas(doc, topic="Throughput Formula", settings=Settings())

    assert summary_out == "Grounded output"
    assert formula_out == "Grounded output"
    assert len(captured) == 2
    assert "Not found in the provided source material." in captured[0][1]
    assert "AIMD increases cwnd" in captured[0][0]


def test_generate_flashcards_parses_json_and_falls_back(monkeypatch):
    doc = _sample_doc()
    monkeypatch.setattr(
        flashcards,
        "generate_text",
        lambda *a, **kw: (
            '```json\n[{"front": "What does AIMD do on loss?", '
            '"back": "Halves cwnd.", "source_ref": "Congestion Control"}]\n```'
        ),
    )

    deck = flashcards.generate_flashcards(doc, topic="Congestion Control", count=3, settings=Settings())
    assert len(deck.cards) == 1
    assert deck.cards[0].front == "What does AIMD do on loss?"

    monkeypatch.setattr(flashcards, "generate_text", lambda *a, **kw: "Plain text fallback card answer")
    fallback_deck = flashcards.generate_flashcards(doc, topic="Congestion Control", count=2, settings=Settings())
    assert len(fallback_deck.cards) == 1
    assert fallback_deck.cards[0].back == "Plain text fallback card answer"


def test_generate_exam_questions_parses_marks_and_type(monkeypatch):
    doc = _sample_doc()
    monkeypatch.setattr(
        questions,
        "generate_text",
        lambda *a, **kw: (
            '[{"question_type": "long", "marks": 15, '
            '"question": "Compare AIMD behavior during congestion.", '
            '"model_answer": "Additive increase on ACK; multiplicative decrease on loss.", '
            '"source_ref": "Congestion Control"}]'
        ),
    )

    qset = questions.generate_exam_questions(
        doc,
        topic="Congestion Control",
        short_count=0,
        long_count=1,
        settings=Settings(),
    )
    assert len(qset.questions) == 1
    assert qset.questions[0].question_type == "long"
    assert qset.questions[0].marks == 15

def test_list_local_models_returns_sorted_unique_names(monkeypatch):
    from types import SimpleNamespace
    from study_forge.generator import llm

    class FakeClient:
        def list(self):
            return SimpleNamespace(
                models=[
                    SimpleNamespace(model="qwen3:1.7b"),
                    SimpleNamespace(model="llama3.2:3b"),
                    SimpleNamespace(model="qwen3:1.7b"),
                    SimpleNamespace(model="", name="gemma3:4b"),
                ]
            )

    monkeypatch.setattr(llm, "build_client", lambda settings=None: FakeClient())
    assert llm.list_local_models() == ["gemma3:4b", "llama3.2:3b", "qwen3:1.7b"]
