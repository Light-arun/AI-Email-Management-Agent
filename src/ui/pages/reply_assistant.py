"""AI Reply Assistant page: draft, edit, regenerate, copy, save, and explicitly send replies."""

import streamlit as st

from src.ai.llm import LocalLLMError
from src.ai.reply_generator import generate_reply_draft
from src.config import REPLY_TONES
from src.database.repository import EmailRepository
from src.gmail.auth import GmailAuthError
from src.gmail.client import GmailClient, GmailClientError


def render_reply_assistant(repo: EmailRepository) -> None:
    """Render the AI Reply Assistant page."""
    st.title("AI Reply Assistant")
    st.caption(
        "Generate context-aware reply drafts using your local AI model. "
        "Emails are never sent without your explicit confirmation."
    )

    emails = repo.list_emails(limit=200)
    if not emails:
        st.info("No emails available. Sync your inbox first.")
        return

    email_map = {e["id"]: e for e in emails}
    email_ids = list(email_map.keys())

    default_id = st.session_state.get("selected_reply_email_id")
    default_idx = email_ids.index(default_id) if default_id in email_ids else 0

    selected_id = st.selectbox(
        "Select Email to Reply To",
        email_ids,
        index=default_idx,
        format_func=lambda eid: (
            f"{email_map[eid]['subject']} — {email_map[eid]['sender']} "
            f"({email_map[eid]['received_at']})"
        ),
    )
    st.session_state["selected_reply_email_id"] = selected_id
    email = repo.get_email_by_id(selected_id)
    if not email:
        st.error("Selected email not found.")
        return

    with st.expander("Original Email Content", expanded=True):
        st.markdown(f"**From:** {email['sender']} <{email['sender_email']}>")
        st.markdown(f"**Subject:** {email['subject']}")
        st.text_area(
            "Original Body",
            value=email.get("body_text") or email.get("snippet") or "",
            height=160,
            disabled=True,
            label_visibility="collapsed",
        )

    st.divider()
    c1, c2 = st.columns([1, 2])
    tone = c1.selectbox("Reply Tone", REPLY_TONES)
    guidance = c2.text_input(
        "Optional Instructions for AI",
        placeholder="e.g. Confirm availability for Tuesday at 2 PM",
    )

    existing_draft = repo.get_latest_draft(selected_id)
    draft_state_key = f"draft_editor_{selected_id}"
    subj_state_key = f"draft_subject_{selected_id}"

    if draft_state_key not in st.session_state:
        if existing_draft:
            st.session_state[subj_state_key] = existing_draft["draft_subject"]
            st.session_state[draft_state_key] = existing_draft["draft_body"]
        else:
            default_subj = (
                email["subject"]
                if email["subject"].lower().startswith("re:")
                else f"Re: {email['subject']}"
            )
            st.session_state[subj_state_key] = default_subj
            st.session_state[draft_state_key] = ""

    gen_label = "Regenerate Draft" if st.session_state[draft_state_key] else "Generate AI Reply Draft"
    if st.button(gen_label, type="primary"):
        with st.spinner("Generating reply draft with local AI..."):
            try:
                result = generate_reply_draft(
                    email, tone=tone, user_instructions=guidance
                )
                st.session_state[subj_state_key] = result.draft_subject
                st.session_state[draft_state_key] = result.draft_body
                repo.save_reply_draft(
                    email_id=selected_id,
                    tone=tone,
                    draft_subject=result.draft_subject,
                    draft_body=result.draft_body,
                )
                st.success("Reply draft generated and saved.")
            except LocalLLMError as exc:
                st.error(f"AI generation failed: {exc}")

    st.subheader("Edit & Review Draft")
    edited_subject = st.text_input("Reply Subject", key=subj_state_key)
    edited_body = st.text_area("Reply Body", height=220, key=draft_state_key)

    col_save, col_copy = st.columns([1, 1])
    with col_save:
        if st.button("Save Draft Locally", use_container_width=True):
            if edited_body.strip():
                repo.save_reply_draft(
                    email_id=selected_id,
                    tone=tone,
                    draft_subject=edited_subject,
                    draft_body=edited_body,
                )
                st.success("Draft saved to SQLite.")
            else:
                st.warning("Draft body is empty.")

    with col_copy:
        with st.popover("Copy Draft Text", use_container_width=True):
            st.caption("Use the copy icon in the top-right of the box below:")
            st.code(edited_body or "", language=None)

    st.divider()
    st.subheader("Send via Gmail")
    if existing_draft and existing_draft.get("status") == "sent":
        st.info(
            f"A reply for this email was already sent on {existing_draft.get('sent_at', '')}."
        )

    confirm_send = st.checkbox(
        f"I confirm I have reviewed this reply and want to send it to {email['sender_email']}.",
        value=False,
        key=f"confirm_send_{selected_id}",
    )

    if st.button(
        "Send Reply via Gmail",
        disabled=not (confirm_send and edited_body.strip() and email.get("sender_email")),
    ):
        try:
            draft_id = repo.save_reply_draft(
                email_id=selected_id,
                tone=tone,
                draft_subject=edited_subject,
                draft_body=edited_body,
            )
            client = GmailClient(interactive_auth=False)
            sent_id = client.send_reply(
                to_email=email["sender_email"],
                subject=edited_subject,
                body_text=edited_body,
                thread_id=email["thread_id"],
            )
            repo.mark_draft_sent(draft_id, sent_id)
            st.success(f"Reply sent successfully via Gmail! (Message ID: {sent_id})")
        except (GmailAuthError, GmailClientError) as exc:
            st.error(f"Could not send email: {exc}")
