"""LangChain workflow for summarizing multi-message email threads."""

from typing import Any

from src.ai.llm import LocalLLMError, get_local_llm, parse_structured_json
from src.ai.prompts import THREAD_SUMMARY_PROMPT
from src.ai.schemas import ThreadSummaryResult
from src.config import get_config


def summarize_thread(messages: list[dict[str, Any]]) -> tuple[ThreadSummaryResult, str]:
    """Summarize a chronological list of messages belonging to one email thread."""
    if not messages:
        raise ValueError("Cannot summarize an empty thread.")

    cfg = get_config()
    llm = get_local_llm(json_mode=True)
    chain = THREAD_SUMMARY_PROMPT | llm

    formatted_parts: list[str] = []
    for idx, msg in enumerate(messages, start=1):
        body = (msg.get("body_text") or msg.get("snippet") or "")[:1500]
        formatted_parts.append(
            f"--- Message {idx} ---\n"
            f"From: {msg.get('sender', 'Unknown')} <{msg.get('sender_email', '')}>\n"
            f"Date: {msg.get('received_at', '')}\n"
            f"Subject: {msg.get('subject', '')}\n"
            f"Body:\n{body}\n"
        )

    thread_content = "\n".join(formatted_parts)[:10000]

    try:
        response = chain.invoke(
            {
                "message_count": len(messages),
                "thread_content": thread_content,
            }
        )
        raw_content = getattr(response, "content", str(response))
        result = parse_structured_json(raw_content, ThreadSummaryResult)
    except LocalLLMError:
        raise
    except Exception as exc:
        raise LocalLLMError(f"Failed to summarize thread: {exc}") from exc

    return result, cfg.ollama_model
