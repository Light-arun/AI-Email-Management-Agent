"""LangChain workflow for email categorization, urgency detection, and summarization."""

from typing import Any

from src.ai.llm import LocalLLMError, get_local_llm, parse_structured_json
from src.ai.prompts import EMAIL_ANALYSIS_PROMPT
from src.ai.schemas import EmailAnalysisResult
from src.config import CATEGORIES, URGENCY_LEVELS, get_config


def analyze_email(email: dict[str, Any]) -> tuple[EmailAnalysisResult, str]:
    """Run the LangChain analysis chain on a single email.

    Returns (EmailAnalysisResult, model_used).
    """
    cfg = get_config()
    llm = get_local_llm(json_mode=True)
    chain = EMAIL_ANALYSIS_PROMPT | llm

    body_snippet = (email.get("body_text") or email.get("snippet") or "")[:4000]
    try:
        response = chain.invoke(
            {
                "sender": email.get("sender", "Unknown"),
                "sender_email": email.get("sender_email", ""),
                "received_at": email.get("received_at", ""),
                "subject": email.get("subject", "(No Subject)"),
                "body_text": body_snippet,
            }
        )
        raw_content = getattr(response, "content", str(response))
        result = parse_structured_json(raw_content, EmailAnalysisResult)
    except LocalLLMError:
        raise
    except Exception as exc:
        raise LocalLLMError(f"Failed to analyze email with Ollama: {exc}") from exc

    # Defensive normalization
    if result.category not in CATEGORIES:
        result.category = "Other"
    if result.urgency_level not in URGENCY_LEVELS:
        result.urgency_level = "Low"
    if not result.ai_summary.strip():
        result.ai_summary = (email.get("snippet") or email.get("subject") or "")[:200]
    if not result.urgency_reason.strip():
        result.urgency_reason = f"Classified as {result.urgency_level} priority based on content."

    return result, cfg.ollama_model
