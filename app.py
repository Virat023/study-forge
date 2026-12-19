from __future__ import annotations

from study_forge.pdf_export import resolve_safe_export_path
from study_forge.doctor import run_doctor
from study_forge.pdf_export import build_merged_pdf_filename, render_merged_session_pdf_bytes

from pathlib import Path
import tempfile
import pandas as pd
import streamlit as st

from study_forge.config import get_settings
from study_forge.evaluation.answer_evaluator import evaluate_answer
from study_forge.generator.flashcards import (
    format_flashcards_anki,
    format_flashcards_csv,
    generate_flashcards,
)
from study_forge.generator.llm import LLMClientError, check_ollama_health, list_local_models
from study_forge.generator.questions import (
    format_answer_key_md,
    format_question_paper_md,
    generate_exam_questions,
)
from study_forge.generator.summaries import (
    extract_formulas,
    format_formula_sheet_md,
    generate_concept_summary,
)
from study_forge.practice import compute_deck_score, advance_flashcard_deck, compute_exam_timer, summarize_exam_scores, SELF_RATINGS, clamp_index, rating_to_score, step_index
from study_forge.sessions import (
    filter_sessions_by_kind,
    format_merged_session_filename,
    merge_sessions,
    StudySession,
    build_session_id,
    delete_session,
    filter_sessions,
    list_sessions,
    load_session,
    save_session,
)
from study_forge.ingestion.document_loader import LoadedDocument, load_documents
from study_forge.tracker import (
    build_mastery_chart_rows,
    compute_study_streak,
    compute_daily_goal_progress,
    export_mastery_csv,
    build_review_queue,
    build_revision_plan,
    get_weak_topics,
    load_mastery,
    record_attempt,
    summarize_mastery,
)


st.set_page_config(
    page_title="StudyForge | Local-First Exam Revision Assistant",
    page_icon="??",
    layout="wide",
)
settings = get_settings()

st.markdown(
    """
    <style>
    .sf-main-title {
        font-size: 2rem;
        font-weight: 700;
        line-height: 1.2;
        margin-bottom: 0.25rem;
    }
    .sf-subtitle {
        font-size: 0.95rem;
        opacity: 0.85;
        margin-bottom: 1.25rem;
    }
    .sf-section-title {
        font-size: 1.3rem;
        font-weight: 600;
        line-height: 1.3;
        margin-top: 0.5rem;
        margin-bottom: 0.65rem;
    }
    .sf-field-label {
        font-size: 0.92rem;
        font-weight: 600;
        margin-bottom: 0.25rem;
    }
    .sf-body-text {
        font-size: 1rem;
        line-height: 1.55;
    }
    .sf-caption-note {
        font-size: 0.85rem;
        opacity: 0.82;
    }
    .sf-score-hero {
        font-size: 1.85rem;
        font-weight: 700;
        line-height: 1.2;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    '<div class="sf-main-title">StudyForge | Local-First Exam Revision Assistant</div>',
    unsafe_allow_html=True,
)
st.markdown(
    '<div class="sf-subtitle">Source-grounded summaries, formulas, flashcards, exam questions, practice answer evaluation, and mastery tracking.</div>',
    unsafe_allow_html=True,
)


def _mastery_status(avg_score: float) -> str:
    if avg_score >= 80.0:
        return "Strong"
    if avg_score >= 70.0:
        return "Good"
    if avg_score >= 50.0:
        return "Needs revision"
    return "Weak"


def _load_scoped_uploads(
    uploaded_files: list,
    page_range_text: str,
    syllabus_text: str,
) -> LoadedDocument | None:
    if not uploaded_files:
        return None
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

        return load_documents(
            tmp_paths,
            pages=page_range_text.strip() or None,
            syllabus_topics=syllabus_text.strip() or None,
        )


with st.sidebar:
    st.header("Configuration")
    if "available_models" not in st.session_state:
        try:
            st.session_state["available_models"] = list_local_models(settings)
        except Exception:
            st.session_state["available_models"] = []

    available_models = st.session_state["available_models"]

    if available_models:
        default_idx = (
            available_models.index(settings.model_name)
            if settings.model_name in available_models
            else 0
        )
        model_name = st.selectbox(
            "Ollama Model",
            options=available_models,
            index=default_idx,
            help="Models detected from your local Ollama server.",
        )
    else:
        model_name = st.text_input(
            "Ollama Model",
            value=settings.model_name,
            help="Enter an Ollama model name (no local models detected yet).",
        )

    st.divider()
    st.subheader("Saved Sessions")
    all_sessions = list_sessions(settings=settings)
    if all_sessions:
        search_q = st.text_input("Filter Sessions", value="", placeholder="Topic, tag, or source...", key="session_search_q")
        kind_opts = ["all"] + sorted({s.kind for s in all_sessions if s.kind})
        kind_filter = st.selectbox("Session Type", options=kind_opts, key="session_kind_filter")
        saved_sessions = filter_sessions(all_sessions, query=search_q, kind=kind_filter)
    else:
        saved_sessions = []
    if saved_sessions:
        session_labels = {
            s.session_id: (
                f"{s.topic} ({s.kind})"
                + (f" [{', '.join(s.tags)}]" if s.tags else "")
                + f" ? {s.created_at[:19]}"
            )
            for s in saved_sessions
        }
        selected_sid = st.selectbox(
            "Select Session",
            options=[s.session_id for s in saved_sessions],
            format_func=lambda sid: session_labels.get(sid, sid),
            key="saved_session_select",
        )
        s_cols = st.columns(2)
        with s_cols[0]:
            if st.button("Load", key="load_session_btn", use_container_width=True):
                loaded_sess = load_session(selected_sid, settings=settings)
                st.session_state["study_output"] = loaded_sess.markdown_output
                st.session_state["study_sources"] = ", ".join(loaded_sess.sources)
                st.session_state["study_filename"] = f"{loaded_sess.session_id}.md"
                st.session_state["study_kind"] = loaded_sess.kind
                st.session_state["practice_topic"] = loaded_sess.topic
                st.session_state["practice_cards"] = list(loaded_sess.cards)
                st.session_state["practice_card_idx"] = 0
                st.session_state["practice_show_back"] = False
                st.session_state["practice_questions"] = list(loaded_sess.questions)
                st.session_state["practice_q_idx"] = 0
                st.session_state.pop("practice_q_eval", None)
                st.rerun()
        with s_cols[1]:
            if st.button("Delete", key="delete_session_btn", use_container_width=True):
                delete_session(selected_sid, settings=settings)
                st.rerun()
    else:
        st.caption("No saved sessions yet.")

    if st.button("Refresh Models", key="refresh_ollama_models_btn", use_container_width=True):
        try:
            refreshed = list_local_models(settings)
            st.session_state["available_models"] = refreshed
            if refreshed:
                st.success(f"Found {len(refreshed)} local model(s).")
            else:
                st.info("No local models returned by Ollama.")
        except Exception as exc:
            st.session_state["available_models"] = []
            st.warning(f"Could not reach Ollama: {exc}")
        st.rerun()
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
    st.subheader("Study Material & Scope")
    sidebar_files = st.file_uploader(
        "Upload PDF, Markdown, or TXT",
        type=["pdf", "md", "markdown", "txt"],
        accept_multiple_files=True,
        key="sidebar_uploader",
    )
    page_range_input = st.text_input(
        "PDF Page Range (Optional)",
        placeholder="e.g., 1-4, 7, 10-12",
        help="1-based page numbers or ranges applied to uploaded PDFs.",
        key="sidebar_pages",
    )
    syllabus_input = st.text_input(
        "Syllabus Topics (Optional)",
        placeholder="e.g., Deadlocks, Semaphores",
        help="Comma-separated syllabus keywords to filter relevant sections/pages.",
        key="sidebar_syllabus",
    )


loaded_doc: LoadedDocument | None = None
load_error: str | None = None
if sidebar_files:
    try:
        loaded_doc = _load_scoped_uploads(sidebar_files, page_range_input, syllabus_input)
    except Exception as exc:
        load_error = str(exc)


tab_generate, tab_evaluate, tab_mastery = st.tabs(
    ["Generate Study Pack", "Evaluate Practice Answer", "Mastery & Revision Plan"]
)

with tab_generate:
    st.markdown('<div class="sf-section-title">1. Source Material &amp; Scope</div>', unsafe_allow_html=True)
    with st.container(border=True):
        inline_files = st.file_uploader(
            "Upload Learning Material (PDF, Markdown, or TXT)",
            type=["pdf", "md", "markdown", "txt"],
            accept_multiple_files=True,
            key="main_inline_uploader",
        )
        combined_files = list(sidebar_files or []) + list(inline_files or [])
        active_doc = loaded_doc
        active_err = load_error
        if inline_files:
            try:
                active_doc = _load_scoped_uploads(combined_files, page_range_input, syllabus_input)
                active_err = None
            except Exception as exc:
                active_doc = None
                active_err = str(exc)

        if active_err:
            st.error(f"Could not load scoped study material: {active_err}")
        elif active_doc is not None and combined_files:
            active_names = ", ".join(uf.name for uf in combined_files)
            scope_parts = [f"Selected: **{active_names}**", f"Chunks: **{len(active_doc.chunks)}**"]
            if page_range_input.strip():
                scope_parts.append(f"Pages: **{page_range_input.strip()}**")
            if syllabus_input.strip():
                scope_parts.append(f"Syllabus: **{syllabus_input.strip()}**")
            st.success(" | ".join(scope_parts))
            with st.expander("Preview Grounded Source Chunks"):
                for chunk in active_doc.chunks[:10]:
                    loc = (
                        f"Page {chunk.page_number}"
                        if chunk.page_number is not None
                        else chunk.section_title
                    )
                    st.markdown(f"**[{chunk.chunk_id}] {chunk.source_name} ? {loc}**")
                    st.markdown(
                        f'<div class="sf-caption-note">{chunk.text[:260]}{"..." if len(chunk.text) > 260 else ""}</div>',
                        unsafe_allow_html=True,
                    )
        else:
            st.info(
                "No study material attached yet. Drop PDF, Markdown, or TXT files above (or in the sidebar) "
                "so generated summaries, formulas, flashcards, and exam questions stay grounded in your notes."
            )
        loaded_doc = active_doc

    st.markdown('<div class="sf-section-title">2. Topic &amp; Output Format</div>', unsafe_allow_html=True)
    with st.container(border=True):
        col_t, col_k = st.columns([2, 1])
        with col_t:
            topic = st.text_input("Topic / Unit", value="Unit 1")
        with col_k:
            kind = st.selectbox(
                "Output Type",
                options=["Concept Summary", "Formula Sheet", "Flashcards", "Exam Questions"],
            )

        st.markdown('<div class="sf-field-label">Generation Settings</div>', unsafe_allow_html=True)
        c1, c2, c3 = st.columns(3)
        with c1:
            card_count = st.number_input("Flashcards", min_value=1, max_value=15, value=6)
        with c2:
            short_q = st.number_input("Short Questions", min_value=0, max_value=10, value=3)
        with c3:
            long_q = st.number_input("Long Questions", min_value=0, max_value=8, value=2)

        generate_clicked = st.button("Generate Study Pack", type="primary")

    if generate_clicked:
        if loaded_doc is None:
            st.warning("Upload at least one PDF, Markdown, or TXT file in the sidebar before generating a study pack.")
        else:
            stages = [
                "Reading study material",
                "Extracting relevant concepts",
                "Generating study content",
                "Validating output",
                "Preparing study pack",
            ]
            progress_bar = st.progress(0, text=f"Stage 1/5: {stages[0]}...")
            try:
                progress_bar.progress(20, text=f"Stage 1/5: {stages[0]}...")
                _ = loaded_doc.full_text

                progress_bar.progress(40, text=f"Stage 2/5: {stages[1]}...")

                progress_bar.progress(65, text=f"Stage 3/5: {stages[2]}...")
                st.session_state.pop("formula_sheet_md", None)
                st.session_state.pop("question_paper_md", None)
                st.session_state.pop("answer_key_md", None)
                if kind == "Concept Summary":
                    raw_out = generate_concept_summary(
                        loaded_doc,
                        topic=topic,
                        model=model_name,
                        temperature=temperature,
                        settings=settings,
                    )
                elif kind == "Formula Sheet":
                    raw_out = extract_formulas(
                        loaded_doc,
                        topic=topic,
                        model=model_name,
                        temperature=temperature,
                        settings=settings,
                    )
                    st.session_state["formula_sheet_md"] = format_formula_sheet_md(topic, raw_out)
                elif kind == "Flashcards":
                    deck = generate_flashcards(
                        loaded_doc,
                        topic=topic,
                        count=int(card_count),
                        model=model_name,
                        temperature=temperature,
                        settings=settings,
                    )
                    st.session_state["flashcard_csv"] = format_flashcards_csv(deck)
                    st.session_state["flashcard_anki"] = format_flashcards_anki(deck)
                    st.session_state["practice_cards"] = [c.model_dump() for c in deck.cards]
                    st.session_state["practice_topic"] = deck.topic
                    st.session_state["practice_card_idx"] = 0
                    st.session_state["practice_show_back"] = False
                    lines = [f"# Flashcards: {deck.topic}", ""]
                    for i, card in enumerate(deck.cards, start=1):
                        lines.append(f"### Card {i} ? *{card.source_ref}*")
                        lines.append(f"- **Front:** {card.front}")
                        lines.append(f"- **Back:** {card.back}")
                        lines.append("")
                    raw_out = "\n".join(lines).strip()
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
                    st.session_state["practice_questions"] = [q.model_dump() for q in qset.questions]
                    st.session_state["practice_topic"] = qset.topic
                    st.session_state["practice_q_idx"] = 0
                    st.session_state.pop("practice_q_eval", None)
                    st.session_state["question_paper_md"] = format_question_paper_md(qset)
                    st.session_state["answer_key_md"] = format_answer_key_md(qset)
                    lines = [f"# Exam Questions: {qset.topic}", ""]
                    for i, q in enumerate(qset.questions, start=1):
                        lines.append(
                            f"### Q{i} ({q.question_type.upper()} | {q.marks} Marks | *{q.source_ref}*)"
                        )
                        lines.append(q.question)
                        lines.append("")
                        lines.append(f"**Model Answer:** {q.model_answer}")
                        lines.append("")
                    raw_out = "\n".join(lines).strip()

                progress_bar.progress(85, text=f"Stage 4/5: {stages[3]}...")
                if not raw_out or not raw_out.strip():
                    raise ValueError("Generated study content was empty.")

                progress_bar.progress(100, text=f"Stage 5/5: {stages[4]}...")
                st.session_state["study_output"] = raw_out.strip()
                st.session_state["study_sources"] = (
                    ", ".join(uf.name for uf in sidebar_files) if sidebar_files else loaded_doc.source_name
                )
                st.session_state["study_filename"] = (
                    f"{topic.strip().lower().replace(' ', '_') or 'study_pack'}.md"
                )
                st.session_state["study_kind"] = kind.lower()
            except (LLMClientError, ValueError) as exc:
                progress_bar.empty()
                st.error(f"Generation failed: {exc}")

    if "study_output" in st.session_state:
        st.markdown('<div class="sf-section-title">3. Generated Study Pack</div>', unsafe_allow_html=True)
        with st.container(border=True):
            if st.session_state.get("study_sources"):
                st.markdown(
                    f'<div class="sf-caption-note">Grounded in: <strong>{st.session_state["study_sources"]}</strong></div>',
                    unsafe_allow_html=True,
                )
                st.divider()
            st.markdown(st.session_state["study_output"])
            dl_cols = st.columns([1.2, 1, 1])
            with dl_cols[0]:
                st.download_button(
                    "Download Study Pack (.md)",
                    data=st.session_state["study_output"],
                    file_name=st.session_state.get("study_filename", "study_pack.md"),
                    mime="text/markdown",
                )
            base_stem = Path(st.session_state.get("study_filename", "study_pack.md")).stem
            if st.session_state.get("flashcard_csv"):
                with dl_cols[1]:
                    st.download_button(
                        "Flashcards (.csv)",
                        data=st.session_state["flashcard_csv"],
                        file_name=f"{base_stem}_anki.csv",
                        mime="text/csv",
                    )
            if st.session_state.get("flashcard_anki"):
                with dl_cols[2]:
                    st.download_button(
                        "Anki Import (.txt)",
                        data=st.session_state["flashcard_anki"],
                        file_name=f"{base_stem}_anki.txt",
                        mime="text/plain",
                    )
            if st.session_state.get("formula_sheet_md"):
                st.download_button(
                    "Formula Sheet (.md)",
                    data=st.session_state["formula_sheet_md"],
                    file_name=f"{base_stem}_formulas.md",
                    mime="text/markdown",
                )
            if st.session_state.get("question_paper_md") and st.session_state.get("answer_key_md"):
                q_dl1, q_dl2 = st.columns(2)
                with q_dl1:
                    st.download_button(
                        "Question Paper Only (.md)",
                        data=st.session_state["question_paper_md"],
                        file_name=f"{base_stem}_questions.md",
                        mime="text/markdown",
                    )
                with q_dl2:
                    st.download_button(
                        "Answer Key (.md)",
                        data=st.session_state["answer_key_md"],
                        file_name=f"{base_stem}_answer_key.md",
                        mime="text/markdown",
                    )

            session_tags_raw = st.text_input(
                "Session Tags (comma-separated)",
                value="",
                placeholder="e.g., unit1, midterm, formulas",
                key="study_session_tags_input",
            )
            if st.button("Save Session", key="save_study_session_btn"):
                sources_raw = st.session_state.get("study_sources", "")
                sources_list = [s.strip() for s in sources_raw.split(",") if s.strip()]
                tags_list = [t.strip() for t in session_tags_raw.split(",") if t.strip()]
                sess = StudySession(
                    session_id=build_session_id(st.session_state.get("practice_topic") or topic or "study_pack"),
                    topic=st.session_state.get("practice_topic") or topic or "General Revision",
                    kind=st.session_state.get("study_kind", "study_pack"),
                    sources=sources_list,
                    tags=tags_list,
                    markdown_output=st.session_state["study_output"],
                    cards=list(st.session_state.get("practice_cards") or []),
                    questions=list(st.session_state.get("practice_questions") or []),
                )
                saved_path = save_session(sess, settings=settings)
                st.success(f"Saved session `{sess.session_id}` to `{saved_path.name}`.")

    has_cards = bool(st.session_state.get("practice_cards"))
    has_questions = bool(st.session_state.get("practice_questions"))
    if has_cards or has_questions:
        st.markdown('<div class="sf-section-title">4. Interactive Self-Check</div>', unsafe_allow_html=True)
        with st.container(border=True):
            p_topic = st.session_state.get("practice_topic") or topic or "General Revision"

            if has_cards:
                cards = st.session_state["practice_cards"]
                c_idx = clamp_index(st.session_state.get("practice_card_idx", 0), len(cards))
                st.session_state["practice_card_idx"] = c_idx
                card = cards[c_idx]
                st.markdown(f"**Flashcard {c_idx + 1} of {len(cards)}** ? *{card.get('source_ref', 'Source')}*")
                st.markdown(f"Front:")

                if st.button("Reveal Answer", key="practice_reveal_btn"):
                    st.session_state["practice_show_back"] = not st.session_state.get("practice_show_back", False)

                if st.session_state.get("practice_show_back"):
                    st.info(f"Back:")

                r_cols = st.columns(len(SELF_RATINGS))
                for i, label in enumerate(SELF_RATINGS):
                    with r_cols[i]:
                        if st.button(f"{label} ({SELF_RATINGS[label]:g}%)", key=f"rate_{c_idx}_{label}"):
                            score_val = rating_to_score(label)
                            record_attempt(p_topic, score_val, settings=settings)
                            st.success(f"Logged {score_val:g}% for **{p_topic}**.")

                nav1, nav2 = st.columns(2)
                with nav1:
                    if st.button("Previous Card", key="prev_card_btn", disabled=c_idx <= 0):
                        st.session_state["practice_card_idx"] = step_index(c_idx, -1, len(cards))
                        st.session_state["practice_show_back"] = False
                        st.rerun()
                with nav2:
                    if st.button("Next Card", key="next_card_btn", disabled=c_idx >= len(cards) - 1):
                        st.session_state["practice_card_idx"] = step_index(c_idx, 1, len(cards))
                        st.session_state["practice_show_back"] = False
                        st.rerun()

            if has_questions:
                if has_cards:
                    st.divider()
                questions = st.session_state["practice_questions"]
                q_idx = clamp_index(st.session_state.get("practice_q_idx", 0), len(questions))
                st.session_state["practice_q_idx"] = q_idx
                q_item = questions[q_idx]
                st.markdown(
                    f"**Question {q_idx + 1} of {len(questions)}** "
                    f"({q_item.get('question_type', 'short').upper()} | {q_item.get('marks', 5)} Marks | *{q_item.get('source_ref', 'Source')}*)"
                )
                st.markdown(q_item["question"])

                draft_ans = st.text_area(
                    "Your Practice Answer",
                    height=110,
                    key=f"practice_q_ans_{q_idx}",
                )
                log_q_score = st.checkbox("Record score in mastery tracker", value=True, key=f"practice_q_rec_{q_idx}")

                if st.button("Grade Answer", key=f"practice_q_grade_{q_idx}"):
                    try:
                        with st.spinner("Grading your practice answer..."):
                            ev = evaluate_answer(
                                question=q_item["question"],
                                student_answer=draft_ans,
                                topic=p_topic,
                                max_marks=float(q_item.get("marks", 5.0)),
                                model_answer=q_item.get("model_answer", ""),
                                document=active_doc,
                                model=model_name,
                                temperature=temperature,
                                settings=settings,
                            )
                        st.session_state["practice_q_eval"] = ev.model_dump()
                        if log_q_score:
                            record_attempt(ev.topic, ev.score_pct, settings=settings)
                    except (LLMClientError, ValueError) as exc:
                        st.error(f"Grading failed: {exc}")

                if "practice_q_eval" in st.session_state:
                    ev_q = st.session_state["practice_q_eval"]
                    st.success(
                        f"**{ev_q['verdict']}** ? {ev_q['awarded_marks']:g}/{ev_q['max_marks']:g} ({ev_q['score_pct']}%)"
                    )
                    if ev_q.get("improved_answer"):
                        st.markdown(f"**Suggested Model Answer:** {ev_q['improved_answer']}")

                q_nav1, q_nav2 = st.columns(2)
                with q_nav1:
                    if st.button("Previous Question", key="prev_q_btn", disabled=q_idx <= 0):
                        st.session_state["practice_q_idx"] = step_index(q_idx, -1, len(questions))
                        st.session_state.pop("practice_q_eval", None)
                        st.rerun()
                with q_nav2:
                    if st.button("Next Question", key="next_q_btn", disabled=q_idx >= len(questions) - 1):
                        st.session_state["practice_q_idx"] = step_index(q_idx, 1, len(questions))
                        st.session_state.pop("practice_q_eval", None)
                        st.rerun()

with tab_evaluate:
    st.markdown('<div class="sf-section-title">Answer Evaluation</div>', unsafe_allow_html=True)
    with st.container(border=True):
        if loaded_doc is not None and sidebar_files:
            st.caption(f"Grounding source active: {', '.join(uf.name for uf in sidebar_files)}")
        else:
            st.caption("No source file attached; evaluation uses your question, answer, and optional reference answer.")

        col_topic, col_marks = st.columns([2, 1])
        with col_topic:
            eval_topic = st.text_input(
                "Topic",
                value=st.session_state.get("eval_topic_val", "Unit 1"),
                key="eval_topic_input",
            )
        with col_marks:
            max_marks = st.number_input("Maximum Marks", min_value=1.0, max_value=25.0, value=10.0, step=1.0)

        st.markdown('<div class="sf-field-label">Exam Question</div>', unsafe_allow_html=True)
        question_text = st.text_area(
            "Exam Question",
            height=90,
            placeholder="Enter a short or long exam question...",
            label_visibility="collapsed",
            key="eval_question_area",
        )

        st.markdown('<div class="sf-field-label">Your Answer</div>', unsafe_allow_html=True)
        student_answer = st.text_area(
            "Your Answer",
            height=150,
            placeholder="Write your answer here...",
            label_visibility="collapsed",
            key="eval_answer_area",
        )

        with st.expander("Reference Answer (Optional)"):
            model_answer = st.text_area(
                "Reference / Model Answer",
                height=100,
                placeholder="Paste a marking scheme or reference answer if available...",
                key="eval_ref_area",
            )

        auto_record = st.checkbox("Record score in Topic Mastery tracker", value=True)
        st.caption("Note: AI-generated marks and feedback are practice estimates, not official examination grades.")
        evaluate_clicked = st.button("Evaluate My Answer", type="primary")

    if evaluate_clicked:
        try:
            with st.spinner("Evaluating your answer against available material..."):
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
            st.session_state["last_evaluation"] = ev.model_dump()
            if auto_record:
                record_attempt(ev.topic, ev.score_pct, settings=settings)
                st.session_state["last_recorded_topic"] = ev.topic
        except (LLMClientError, ValueError) as exc:
            st.error(f"Evaluation failed: {exc}")

    if "last_evaluation" in st.session_state:
        ev_data = st.session_state["last_evaluation"]
        st.markdown('<div class="sf-section-title">Evaluation Result (Estimated)</div>', unsafe_allow_html=True)
        with st.container(border=True):
            c_score, c_verdict, c_pct = st.columns([1.2, 1.3, 1])
            with c_score:
                st.markdown(
                    f'<div class="sf-score-hero">{ev_data["awarded_marks"]:g} / {ev_data["max_marks"]:g}</div>',
                    unsafe_allow_html=True,
                )
                st.caption("Estimated Marks")
            with c_verdict:
                st.markdown(f"**{ev_data['verdict']}**")
                st.caption(f"Topic: {ev_data['topic']}")
            with c_pct:
                st.metric("Estimated Score", f"{ev_data['score_pct']}%")

            st.caption("Estimated marks are for self-study feedback only and do not guarantee exam scores.")

            if ev_data.get("missing_points"):
                st.markdown("**Areas to Improve / Missing Key Points**")
                for pt in ev_data["missing_points"]:
                    st.markdown(f"- {pt}")

            if ev_data.get("corrections"):
                st.markdown("**Factual & Conceptual Notes**")
                st.markdown(ev_data["corrections"])

            if st.session_state.get("last_recorded_topic") == ev_data["topic"]:
                st.success(f"Recorded {ev_data['score_pct']}% for **{ev_data['topic']}** in practice history.")

            btn_col1, btn_col2 = st.columns([1, 1])
            with btn_col1:
                show_model = st.checkbox("View Model Answer", value=False, key="toggle_model_ans")
            with btn_col2:
                if st.button("Practice Again", key="practice_again_btn"):
                    st.session_state.pop("last_evaluation", None)
                    st.rerun()

            if show_model and ev_data.get("improved_answer"):
                st.divider()
                st.markdown("**Suggested Model Answer**")
                st.markdown(ev_data["improved_answer"])


        st.divider()
        st.markdown("**Mock Exam Timer**")
        import time as _time

        timer_duration = st.number_input(
            "Exam Duration (minutes)",
            min_value=5,
            max_value=300,
            value=60,
            step=5,
            key="mock_exam_duration_mins",
        )
        t_elapsed_before = float(st.session_state.get("mock_exam_elapsed_sec", 0.0))
        t_running_since = st.session_state.get("mock_exam_running_since")
        snap = compute_exam_timer(
            duration_minutes=int(timer_duration),
            elapsed_before_seconds=t_elapsed_before,
            running_since_epoch=t_running_since,
            now_epoch=_time.time(),
        )

        tc1, tc2, tc3, tc4 = st.columns([1, 1, 1, 1.4])
        with tc1:
            if st.button("Start", key="exam_timer_start_btn", disabled=t_running_since is not None, use_container_width=True):
                st.session_state["mock_exam_running_since"] = _time.time()
                st.rerun()
        with tc2:
            if st.button("Pause", key="exam_timer_pause_btn", disabled=t_running_since is None, use_container_width=True):
                st.session_state["mock_exam_elapsed_sec"] = float(snap.elapsed_seconds)
                st.session_state["mock_exam_running_since"] = None
                st.rerun()
        with tc3:
            if st.button("Reset Timer", key="exam_timer_reset_btn", use_container_width=True):
                st.session_state["mock_exam_elapsed_sec"] = 0.0
                st.session_state["mock_exam_running_since"] = None
                st.rerun()
        with tc4:
            rem_abs = abs(snap.remaining_seconds)
            mm, ss = divmod(rem_abs, 60)
            prefix = "Overtime +" if snap.is_overtime else "Remaining "
            st.metric("Countdown", f"{prefix}{mm:02d}:{ss:02d}")

        if snap.elapsed_minutes > 0 and st.session_state.get("mock_exam_elapsed_mins", 0) == 0:
            st.session_state["mock_exam_elapsed_mins"] = int(snap.elapsed_minutes)

        st.markdown("**Mock Exam Score Rollup**")
        exam_scores = st.session_state.setdefault("mock_exam_scores", [])
        elapsed_mins = st.number_input(
            "Elapsed Time (minutes, optional)",
            min_value=0,
            max_value=300,
            value=0,
            step=5,
            key="mock_exam_elapsed_mins",
        )
        if "ev" in locals() and getattr(ev, "max_marks", 0) > 0:
            if st.button("Add Current Evaluation to Mock Exam", key="add_mock_exam_score_btn"):
                exam_scores.append((float(ev.awarded_marks), float(ev.max_marks)))
                st.session_state["mock_exam_scores"] = exam_scores

        rollup = summarize_exam_scores(exam_scores)
        r_c1, r_c2, r_c3 = st.columns(3)
        r_c1.metric("Questions Logged", rollup.question_count)
        r_c2.metric("Total Marks", f"{rollup.awarded_marks} / {rollup.max_marks}")
        r_c3.metric("Mock Score (%)", f"{rollup.percentage}%")
        if elapsed_mins > 0:
            st.caption(f"Recorded pace: {elapsed_mins} min")

        log_cols = st.columns([1.2, 1])
        with log_cols[0]:
            if st.button("Log Mock Exam to Mastery", key="log_mock_exam_mastery_btn", disabled=rollup.question_count == 0):
                target_eval_topic = eval_topic.strip() if "eval_topic" in locals() and eval_topic.strip() else "General Revision"
                record_attempt(topic=target_eval_topic, score=rollup.percentage, settings=settings)
                st.success(f"Logged {rollup.percentage}% for '{target_eval_topic}' to mastery.")
        with log_cols[1]:
            if st.button("Reset Rollup", key="reset_mock_exam_btn", disabled=rollup.question_count == 0):
                st.session_state["mock_exam_scores"] = []
                st.rerun()

with tab_mastery:
    records = load_mastery(settings=settings)
    st.markdown('<div class="sf-section-title">A. Overall Progress</div>', unsafe_allow_html=True)
    with st.container(border=True):
        if records:
            vals = list(records.values())
            overall_avg = round(sum(r.average_score for r in vals) / len(vals), 1)
            mastered_count = sum(1 for r in vals if r.average_score >= 75.0)
            needing_rev_count = len(vals) - mastered_count

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Overall Mastery", f"{overall_avg}%")
            m2.metric("Topics Practiced", len(vals))
            m3.metric("Mastered (>=75%)", mastered_count)
            m4.metric("Needs Revision", needing_rev_count)
            st.caption("Mastery metrics are computed from recorded practice attempts, not study pack generation alone.")
        else:
            st.info(
                "No practice attempts recorded yet. Evaluate a practice answer or run `study-forge score` "
                "to build your mastery dashboard."
            )

    st.markdown('<div class="sf-section-title">B. Topic-Wise Mastery</div>', unsafe_allow_html=True)
    with st.container(border=True):
        if records:
            rows = [
                {
                    "Topic": rec.topic,
                    "Attempts": rec.attempts,
                    "Last (%)": rec.last_score,
                    "Average (%)": rec.average_score,
                    "Best (%)": rec.best_score,
                    "Status": _mastery_status(rec.average_score),
                }
                for rec in records.values()
            ]
            df = pd.DataFrame(rows)
            st.dataframe(df, width="stretch", hide_index=True)
            st.bar_chart(df.set_index("Topic")[["Average (%)", "Best (%)"]])
        else:
            st.caption("Topic-wise scores and status labels will appear here after your first practice attempt.")

    st.markdown('<div class="sf-section-title">C. Weak-Topic Identification &amp; D. Revision Recommendations</div>', unsafe_allow_html=True)
    with st.container(border=True):
        threshold = st.slider(
            "Revision Threshold (%)",
            min_value=50.0,
            max_value=90.0,
            value=75.0,
            step=5.0,
        )
        plan = build_revision_plan(threshold=float(threshold), settings=settings)
        st.divider()
        st.download_button(
            "Download Mastery (.csv)",
            data=export_mastery_csv(settings=settings),
            file_name="study_forge_mastery.csv",
            mime="text/csv",
            key="download_mastery_csv_btn",
        )

        _streak = compute_study_streak(settings=settings)
        _sc1, _sc2 = st.columns(2)
        _sc1.metric("Current Streak (days)", _streak["current_streak"])
        _sc2.metric("Today's Attempts", _streak["attempts_today"])
        _daily_target = st.number_input("Daily Attempt Goal", min_value=1, max_value=50, value=5, step=1, key="daily_goal_target")
        _goal = compute_daily_goal_progress(_streak["attempts_today"], target=int(_daily_target))
        st.progress(float(_goal["ratio"]), text=f"Daily Goal: {_goal['attempts_today']} / {_goal['target']} attempts" + (" (Goal Met!)" if _goal["goal_met"] else f" ({_goal['remaining']} left)"))
        _chart_rows = build_mastery_chart_rows(settings=settings)
        if _chart_rows:
            st.markdown("**Topic Mastery Chart (Weakest First)**")
            st.bar_chart(
                {r["topic"]: r["average_score"] for r in _chart_rows},
                y_label="Average Score (%)",
            )
            st.dataframe(_chart_rows, use_container_width=True, hide_index=True)
        st.markdown("**Spaced-Repetition Review Queue**")
        _due_only = st.checkbox("Due now only", value=False, key="queue_due_only_toggle")
        queue_items = build_review_queue(threshold=float(threshold), max_items=10, settings=settings)
        if _due_only:
            queue_items = [item for item in queue_items if getattr(item, "due_now", False)]
        if queue_items:
            for q_item in queue_items:
                badge = "DUE" if q_item.due_now else "UPCOMING"
                st.markdown(
                    f"{q_item.rank}. **[{badge}] {q_item.topic}** ? "
                    f"Urgency `{q_item.urgency_score}` | Avg `{q_item.average_score}%` | "
                    f"Last `{q_item.last_score}%` | Interval `{q_item.recommended_interval_days}d`"
                )
                st.caption(q_item.suggested_action)
        else:
            st.caption("No topics in review queue yet. Record a practice attempt to populate it.")

        if plan:
            st.markdown("**Weak Topics Identified**")
            for item in plan:
                st.markdown(f"- **{item.topic}** ? Avg `{item.average_score}%`, Last `{item.last_score}%`")

            st.divider()
            st.markdown("**Recommended Revision Actions**")
            for item in plan:
                st.markdown(f"{item.priority}. **{item.topic}:** {item.suggested_action}")
        else:
            st.success(f"All practiced topics are at or above the {threshold:g}% threshold.")

st.divider()
st.subheader("Flashcard Study Mode")
_raw_cards = st.text_area(
    "Paste Q/A pairs (one per line, separated by `::`)",
    placeholder="Deadlock condition::Mutual exclusion, hold and wait, no preemption, circular wait",
    key="flashcard_deck_raw",
    height=90,
)
_cards = [
    tuple(part.strip() for part in line.split("::", 1))
    for line in _raw_cards.splitlines()
    if "::" in line
]
if _cards:
    _d_idx = int(st.session_state.get("fc_idx", 0)) % len(_cards)
    _d_rev = bool(st.session_state.get("fc_rev", False))
    _d_again = int(st.session_state.get("fc_again", 0))
    _d_good = int(st.session_state.get("fc_good", 0))
    _d_easy = int(st.session_state.get("fc_easy", 0))

    _q, _a = _cards[_d_idx]
    st.markdown(f"**Card {_d_idx + 1} / {len(_cards)}:** {_q}")
    if _d_rev:
        st.info(_a)

    fc1, fc2, fc3, fc4, fc5 = st.columns(5)
    with fc1:
        if st.button("Reveal Answer", key="fc_reveal_btn", use_container_width=True):
            ns = advance_flashcard_deck(
                total=len(_cards), index=_d_idx, revealed=_d_rev,
                again_count=_d_again, good_count=_d_good, easy_count=_d_easy,
                action="reveal",
            )
            st.session_state.update(fc_idx=ns.index, fc_rev=ns.revealed)
            st.rerun()
    with fc2:
        if st.button("Again", key="fc_again_btn", use_container_width=True):
            ns = advance_flashcard_deck(
                total=len(_cards), index=_d_idx, revealed=_d_rev,
                again_count=_d_again, good_count=_d_good, easy_count=_d_easy,
                action="again",
            )
            st.session_state.update(fc_idx=ns.index, fc_rev=ns.revealed, fc_again=ns.again_count)
            st.rerun()
    with fc3:
        if st.button("Good", key="fc_good_btn", use_container_width=True):
            ns = advance_flashcard_deck(
                total=len(_cards), index=_d_idx, revealed=_d_rev,
                again_count=_d_again, good_count=_d_good, easy_count=_d_easy,
                action="good",
            )
            st.session_state.update(fc_idx=ns.index, fc_rev=ns.revealed, fc_good=ns.good_count)
            st.rerun()
    with fc4:
        if st.button("Easy", key="fc_easy_btn", use_container_width=True):
            ns = advance_flashcard_deck(
                total=len(_cards), index=_d_idx, revealed=_d_rev,
                again_count=_d_again, good_count=_d_good, easy_count=_d_easy,
                action="easy",
            )
            st.session_state.update(fc_idx=ns.index, fc_rev=ns.revealed, fc_easy=ns.easy_count)
            st.rerun()
    with fc5:
        if st.button("Reset Deck", key="fc_reset_btn", use_container_width=True):
            ns = advance_flashcard_deck(total=len(_cards), action="reset")
            st.session_state.update(
                fc_idx=ns.index, fc_rev=ns.revealed,
                fc_again=ns.again_count, fc_good=ns.good_count, fc_easy=ns.easy_count,
            )
            st.rerun()
    st.caption(f"Again: {_d_again} | Good: {_d_good} | Easy: {_d_easy}")
    _deck_score = compute_deck_score(again_count=_d_again, good_count=_d_good, easy_count=_d_easy)
    _deck_topic = st.text_input("Deck Topic for Mastery Sync", value="General", key="fc_mastery_topic")
    if st.button("Log Deck Score to Mastery", key="fc_log_mastery_btn"):
        record_attempt(topic=_deck_topic.strip() or "General", score=_deck_score, settings=settings)
        st.success(f"Logged {_deck_score}% for {_deck_topic.strip() or 'General'}")

st.divider()
st.subheader("Merge Selected Sessions")
_saved_sessions = list_sessions(settings=settings) if "list_sessions" in globals() else []
_merge_kind = st.selectbox("Filter by kind", options=["all", "merged", "summary", "flashcards", "questions"], key="merge_kind_filter")
_filtered_sessions = filter_sessions_by_kind(_saved_sessions, _merge_kind)
_session_ids = [s.session_id for s in _filtered_sessions]
_selected_ids = st.multiselect("Select 2+ sessions to merge", options=_session_ids, key="merge_session_ids")
_merge_title = st.text_input("Merged Pack Title", value="Combined Revision Pack", key="merge_session_title")
if st.button("Merge Selected Sessions", key="merge_sessions_btn"):
    if len(_selected_ids) < 2:
        st.warning("Select at least two saved sessions to merge.")
    else:
        _merged = merge_sessions(_selected_ids, title=_merge_title, settings=settings)
        st.success(f"Merged {len(_selected_ids)} sessions into `{_merged.session_id}`")
        st.download_button(
            "Download Merged Markdown",
            data=_merged.markdown_output,
            file_name=format_merged_session_filename(_merged.topic),
            mime="text/markdown",
            key="download_merged_md_btn",
        )
        st.download_button(
            "Download Merged PDF",
            data=render_merged_session_pdf_bytes(_merged.topic, _merged.markdown_output),
            file_name=format_merged_session_filename(_merged.topic).replace(".md", ".pdf"),
            mime="application/pdf",
            key="download_merged_pdf_btn",
        )

def render_workspace_health_badge(data_dir):
    """Return a compact status summary for the Streamlit sidebar/header."""
    report = run_doctor(data_dir)
    if report.healthy:
        return f"Workspace OK ({report.tracker_records_count} records)"
    return f"Workspace Degraded ({report.tracker_error or 'check tracker'})"
