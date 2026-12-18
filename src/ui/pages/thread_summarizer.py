"""Thread Summarizer page: structured AI summaries of email conversations."""

import streamlit as st

from src.ai.llm import LocalLLMError
from src.database.repository import EmailRepository
from src.services.sync_service import get_or_create_thread_summary


def render_thread_summarizer(repo: EmailRepository) -> None:
    """Render the Thread Summarizer page."""
    st.title("Thread Summarizer")
    st.caption("Summarize email conversations into decisions, pending tasks, deadlines, and action items.")

    threads = repo.list_threads(min_messages=1)
    if not threads:
        st.info("No email threads available. Sync your inbox first.")
        return

    thread_map = {t["thread_id"]: t for t in threads}
    thread_ids = list(thread_map.keys())

    default_tid = st.session_state.get("selected_thread_id")
    default_idx = thread_ids.index(default_tid) if default_tid in thread_ids else 0

    selected_tid = st.selectbox(
        "Select Email Thread",
        thread_ids,
        index=default_idx,
        format_func=lambda tid: (
            f"{thread_map[tid]['subject']} "
            f"({thread_map[tid]['message_count']} msg{'s' if thread_map[tid]['message_count'] != 1 else ''}) "
            f"• {thread_map[tid]['latest_received_at']}"
        ),
    )
    st.session_state["selected_thread_id"] = selected_tid

    messages = repo.get_thread_messages(selected_tid)
    cached_summary = repo.get_thread_summary(selected_tid)

    b1, b2 = st.columns([1, 3])
    generate_clicked = b1.button(
        "Summarize Thread" if not cached_summary else "Regenerate Summary",
        type="primary",
    )

    summary_data = cached_summary
    if generate_clicked:
        with st.spinner("Summarizing thread with local AI..."):
            try:
                summary_data = get_or_create_thread_summary(
                    repo, selected_tid, force_refresh=True
                )
                st.success("Thread summary updated.")
            except LocalLLMError as exc:
                st.error(f"Thread summarization failed: {exc}")

    if summary_data:
        st.subheader("Conversation Summary")
        st.info(summary_data.get("short_summary") or "No summary text generated.")

        col_a, col_b = st.columns(2)
        with col_a:
            _render_bullet_section("Main Discussion Points", summary_data.get("discussion_points", []))
            _render_bullet_section("Important Decisions", summary_data.get("decisions", []))
            _render_bullet_section("People Involved", summary_data.get("people_involved", []))
        with col_b:
            _render_bullet_section("Pending Tasks", summary_data.get("pending_tasks", []))
            _render_bullet_section("Deadlines", summary_data.get("deadlines", []))
            _render_bullet_section("Action Items", summary_data.get("action_items", []))

        st.caption(
            f"Model: `{summary_data.get('model_used', 'local')}` • "
            f"Summarized at: {summary_data.get('summarized_at', 'just now')}"
        )
    else:
        st.info("Click **Summarize Thread** to generate a structured summary for this conversation.")

    st.divider()
    st.subheader(f"Messages in Thread ({len(messages)})")
    for idx, msg in enumerate(messages, start=1):
        with st.expander(
            f"#{idx} • {msg['sender']} ({msg['received_at']}) — {msg['subject']}",
            expanded=(idx == len(messages)),
        ):
            st.write(msg.get("body_text") or msg.get("snippet") or "(Empty)")


def _render_bullet_section(title: str, items: list[str]) -> None:
    """Render a structured list section cleanly."""
    st.markdown(f"**{title}**")
    if not items:
        st.caption("None identified.")
    else:
        for item in items:
            st.markdown(f"- {item}")
