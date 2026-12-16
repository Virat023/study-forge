from __future__ import annotations

from pathlib import Path
import tempfile
import pandas as pd
import streamlit as st

from study_forge.config import get_settings
from study_forge.evaluation.answer_evaluator import evaluate_answer
from study_forge.generator.flashcards import generate_flashcards
from study_forge.generator.llm import LLMClientError, check_ollama_health
from study_forge.generator.questions import generate_exam_questions
from study_forge.generator.summaries import extract_formulas, generate_concept_summary
from study_forge.ingestion.document_loader import LoadedDocument, load_documents
from study_forge.tracker import build_revision_plan, load_mastery, record_attempt


st.set_page_config(page_title="StudyForge", page_icon="??", layout="wide")
settings = get_settings()

st.title("StudyForge ? Local-First Exam Revision Assistant")
st.caption("Source-grounded summaries, formulas, flashcards, exam questions, answer evaluation, and mastery tracking.")

with st.sidebar:
    st.header("Configuration")
    model_name = st.text_input("Ollama Model", value=settings.model_name)
    temperature = st.slider(
        "Temperature",
        min_value=0.0,
        max_value=1.0,
        value=float(settings.temperature),
        step=0.1,
    )
    ok, health_msg = check_ollama_health(settings)
    if ok:
        st.success(health_msg)
    else:
        st.error(health_msg)

    st.divider()
    st.subheader("Upload & Scope Material")
    uploaded_files = st.file_uploader(
        "PDF, Markdown, or TXT (one or more)",
        type=["pdf", "md", "markdown", "txt"],
        accept_multiple_files=True,
    )
    page_range_input = st.text_input(
        "PDF Page Range (Optional)",
        placeholder="e.g., 1-4, 7, 10-12",
        help="1-based page numbers or ranges applied to uploaded PDFs.",
    )
    syllabus_input = st.text_input(
        "Syllabus Topics (Optional)",
        placeholder="e.g., Deadlocks, Semaphores",
        help="Comma-separated syllabus keywords to filter relevant sections/pages.",
    )

loaded_doc: LoadedDocument | None = None
if uploaded_files:
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_paths: list[Path] = []
        seen_names: dict[str, int] = {}
        for uf in uploaded_files:
            base_name = Path(uf.name).name
            count = seen_names.get(base_name, 0)
            seen_names[base_name] = count + 1
            safe_name = (
                f"{Path(base_name).stem}_{count}{Path(base_name).suffix}"
                if count > 0
                else base_name
            )
            dest = Path(tmp_dir) / safe_name
            dest.write_bytes(uf.getbuffer())
            tmp_paths.append(dest)

        try:
            loaded_doc = load_documents(
                tmp_paths,
                pages=page_range_input.strip() or None,
                syllabus_topics=syllabus_input.strip() or None,
            )
            file_label = (
                uploaded_files[0].name
                if len(uploaded_files) == 1
                else f"{len(uploaded_files)} files ({loaded_doc.source_name})"
            )
            st.success(
                f"Loaded **{file_label}** ({len(loaded_doc.chunks)} scoped chunks)"
            )
            with st.expander("Preview Scoped Context Chunks"):
                for chunk in loaded_doc.chunks[:10]:
                    loc = (
                        f"Page {chunk.page_number}"
                        if chunk.page_number is not None
                        else chunk.section_title
                    )
                    st.markdown(f"**[{chunk.chunk_id}] {chunk.source_name} ? {loc}**")
                    st.caption(chunk.text[:240] + ("..." if len(chunk.text) > 240 else ""))
        except Exception as exc:
            st.error(f"Could not load document(s): {exc}")

tab_generate, tab_evaluate, tab_mastery = st.tabs(
    ["Generate Study Pack", "Evaluate Practice Answer", "Mastery & Revision Plan"]
)

with tab_generate:
    col_t, col_k = st.columns([2, 1])
    with col_t:
        topic = st.text_input("Topic or Unit Focus", value="Core Concepts")
    with col_k:
        kind = st.selectbox(
            "Output Type",
            options=["Concept Summary", "Formula Sheet", "Flashcards", "Exam Questions"],
        )

    c1, c2, c3 = st.columns(3)
    with c1:
        card_count = st.number_input("Flashcard Count", min_value=1, max_value=15, value=6)
    with c2:
        short_q = st.number_input("Short Questions", min_value=0, max_value=10, value=3)
    with c3:
        long_q = st.number_input("Long (10/15-Mark) Questions", min_value=0, max_value=8, value=2)

    if st.button("Generate", type="primary"):
        if loaded_doc is None:
            st.warning("Upload one or more PDF, Markdown, or TXT files in the sidebar first.")
        else:
            try:
                with st.spinner("Generating source-grounded study material locally..."):
                    if kind == "Concept Summary":
                        md_out = generate_concept_summary(
                            loaded_doc,
                            topic=topic,
                            model=model_name,
                            temperature=temperature,
                            settings=settings,
                        )
                    elif kind == "Formula Sheet":
                        md_out = extract_formulas(
                            loaded_doc,
                            topic=topic,
                            model=model_name,
                            temperature=temperature,
                            settings=settings,
                        )
                    elif kind == "Flashcards":
                        deck = generate_flashcards(
                            loaded_doc,
                            topic=topic,
                            count=int(card_count),
                            model=model_name,
                            temperature=temperature,
                            settings=settings,
                        )
                        lines = [f"# Flashcards: {deck.topic}", ""]
                        for i, card in enumerate(deck.cards, start=1):
                            lines.append(f"### Card {i} ? *{card.source_ref}*")
                            lines.append(f"- **Front:** {card.front}")
                            lines.append(f"- **Back:** {card.back}")
                            lines.append("")
                        md_out = "\n".join(lines).strip()
                    else:
                        qset = generate_exam_questions(
                            loaded_doc,
                            topic=topic,
                            short_count=int(short_q),
                            long_count=int(long_q),
                            model=model_name,
                            temperature=temperature,
                            settings=settings,
                        )
                        lines = [f"# Exam Questions: {qset.topic}", ""]
                        for i, q in enumerate(qset.questions, start=1):
                            lines.append(
                                f"### Q{i} ({q.question_type.upper()} | {q.marks} Marks | *{q.source_ref}*)"
                            )
                            lines.append(q.question)
                            lines.append("")
                            lines.append(f"**Model Answer:** {q.model_answer}")
                            lines.append("")
                        md_out = "\n".join(lines).strip()

                st.session_state["study_output"] = md_out
                st.session_state["study_filename"] = (
                    f"{topic.strip().lower().replace(' ', '_') or 'study_pack'}.md"
                )
            except (LLMClientError, ValueError) as exc:
                st.error(f"Generation failed: {exc}")

    if "study_output" in st.session_state:
        st.markdown(st.session_state["study_output"])
        st.download_button(
            "Download Markdown",
            data=st.session_state["study_output"],
            file_name=st.session_state.get("study_filename", "study_pack.md"),
            mime="text/markdown",
        )

with tab_evaluate:
    eval_topic = st.text_input("Evaluation Topic", value="Unit 1")
    question_text = st.text_area("Exam Question", height=90, placeholder="Enter short or 10/15-mark exam question...")
    student_answer = st.text_area("Your Answer", height=150, placeholder="Write your exam answer here...")
    model_answer = st.text_area("Reference / Model Answer (Optional)", height=90)
    col_m, col_rec = st.columns([1, 2])
    with col_m:
        max_marks = st.number_input("Max Marks", min_value=1.0, max_value=25.0, value=10.0, step=1.0)
    with col_rec:
        auto_record = st.checkbox("Record score in Topic Mastery tracker", value=True)

    if st.button("Evaluate Answer", type="primary"):
        try:
            with st.spinner("Evaluating answer against source material..."):
                ev = evaluate_answer(
                    question=question_text,
                    student_answer=student_answer,
                    topic=eval_topic,
                    max_marks=float(max_marks),
                    model_answer=model_answer,
                    document=loaded_doc,
                    model=model_name,
                    temperature=temperature,
                    settings=settings,
                )
            st.metric("Score", f"{ev.score_pct}%", f"{ev.awarded_marks} / {ev.max_marks} marks ({ev.verdict})")
            if ev.missing_points:
                st.write("**Missing / Unverified Points:**")
                for pt in ev.missing_points:
                    st.write(f"- {pt}")
            if ev.corrections:
                st.write(f"**Corrections:** {ev.corrections}")
            if ev.improved_answer:
                st.write("**Improved Exam Answer:**")
                st.markdown(ev.improved_answer)

            if auto_record:
                record_attempt(ev.topic, ev.score_pct, settings=settings)
                st.success(f"Recorded {ev.score_pct}% for **{ev.topic}**.")
        except (LLMClientError, ValueError) as exc:
            st.error(f"Evaluation failed: {exc}")

with tab_mastery:
    records = load_mastery(settings=settings)
    if records:
        rows = [
            {
                "Topic": rec.topic,
                "Attempts": rec.attempts,
                "Last (%)": rec.last_score,
                "Average (%)": rec.average_score,
                "Best (%)": rec.best_score,
            }
            for rec in records.values()
        ]
        df = pd.DataFrame(rows)
        st.dataframe(df, width="stretch", hide_index=True)
        st.bar_chart(df.set_index("Topic")[["Average (%)", "Best (%)"]])
    else:
        st.info("No mastery scores recorded yet. Evaluate a practice answer or run `study-forge score`.")

    st.subheader("Prioritized Revision Plan")
    threshold = st.slider("Weak Topic Threshold (%)", min_value=50.0, max_value=90.0, value=75.0, step=5.0)
    plan = build_revision_plan(threshold=float(threshold), settings=settings)
    if plan:
        for item in plan:
            st.write(
                f"**#{item.priority} {item.topic}** ? Avg `{item.average_score}%`, Last `{item.last_score}%`: "
                f"{item.suggested_action}"
            )
    else:
        st.success(f"All tracked topics are at or above {threshold:g}%.")
