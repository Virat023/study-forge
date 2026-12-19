from study_forge.ollama_guard import call_ollama_with_fallback, classify_ollama_exception


def test_call_ollama_with_fallback_success():
    res = call_ollama_with_fallback(lambda: "  OS scheduling summary  ")
    assert res.ok is True
    assert res.content == "  OS scheduling summary  "
    assert res.error_kind is None
    assert res.error_message is None


def test_call_ollama_with_fallback_timeout():
    def slow_call():
        raise TimeoutError("read timed out after 30s")

    res = call_ollama_with_fallback(slow_call, fallback_content="Fallback summary")
    assert res.ok is False
    assert res.error_kind == "timeout"
    assert res.content == "Fallback summary"
    assert "30s" in (res.error_message or "")


def test_call_ollama_with_fallback_connection_refused():
    def offline_call():
        raise ConnectionError("WinError 10061: No connection could be made")

    res = call_ollama_with_fallback(offline_call)
    assert res.ok is False
    assert res.error_kind == "connection_error"
    assert res.to_dict()["ok"] is False


def test_call_ollama_with_fallback_empty_response():
    res = call_ollama_with_fallback(lambda: "   \n  ", fallback_content="Empty fallback")
    assert res.ok is False
    assert res.error_kind == "empty_response"
    assert res.content == "Empty fallback"


def test_classify_ollama_exception_message_fallback():
    kind, msg = classify_ollama_exception(RuntimeError("model runner crashed"))
    assert kind == "runtime_error"
    assert "model runner crashed" in msg
