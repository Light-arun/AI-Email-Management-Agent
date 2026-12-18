"""LangChain workflow for generating context-aware email reply drafts."""

from typing import Any

from src.ai.llm import LocalLLMError, get_local_llm, parse_structured_json
from src.ai.prompts import REPLY_GENERATION_PROMPT
from src.ai.schemas import ReplyDraftResult


def generate_reply_draft(
    email: dict[str, Any],
    *,
    tone: str = "Professional",
    user_instructions: str = "",
) -> ReplyDraftResult:
    """Generate an editable reply draft for an email using the local LLM."""
    llm = get_local_llm(json_mode=True)
    chain = REPLY_GENERATION_PROMPT | llm

    body_snippet = (email.get("body_text") or email.get("snippet") or "")[:4000]
    subject = email.get("subject", "(No Subject)")

    try:
        response = chain.invoke(
            {
                "tone": tone,
                "user_instructions": user_instructions.strip() or "None",
                "sender": email.get("sender", "Unknown"),
                "sender_email": email.get("sender_email", ""),
                "subject": subject,
                "body_text": body_snippet,
            }
        )
        raw_content = getattr(response, "content", str(response))
        result = parse_structured_json(raw_content, ReplyDraftResult)
    except LocalLLMError:
        raise
    except Exception as exc:
        raise LocalLLMError(f"Failed to generate reply draft: {exc}") from exc

    if not result.draft_subject.strip():
        result.draft_subject = (
            subject if subject.lower().startswith("re:") else f"Re: {subject}"
        )
    if not result.draft_body.strip():
        raise LocalLLMError("AI returned an empty reply draft.")

    return result
