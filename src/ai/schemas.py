"""Pydantic schemas for structured AI outputs."""

from typing import Literal
from pydantic import BaseModel, Field


CategoryType = Literal[
    "Work",
    "Personal",
    "Promotions",
    "Social",
    "Finance",
    "Important",
    "Spam / Unwanted",
    "Other",
]

UrgencyType = Literal["Critical", "High", "Medium", "Low"]


class EmailAnalysisResult(BaseModel):
    """Structured output for email categorization, urgency detection, and summary."""

    category: CategoryType = Field(
        default="Other",
        description="Primary category of the email.",
    )
    urgency_level: UrgencyType = Field(
        default="Low",
        description="Urgency level: Critical, High, Medium, or Low.",
    )
    urgency_reason: str = Field(
        default="",
        description="Short 1-sentence explanation for the assigned urgency level.",
    )
    ai_summary: str = Field(
        default="",
        description="Concise 1-2 sentence summary of the email.",
    )


class ReplyDraftResult(BaseModel):
    """Structured output for AI-generated email reply drafts."""

    draft_subject: str = Field(description="Subject line for the reply.")
    draft_body: str = Field(description="Body text of the email reply.")


class ThreadSummaryResult(BaseModel):
    """Structured output for email thread summarization."""

    short_summary: str = Field(
        default="",
        description="Concise overview of the entire conversation.",
    )
    discussion_points: list[str] = Field(
        default_factory=list,
        description="Main discussion points.",
    )
    decisions: list[str] = Field(
        default_factory=list,
        description="Important decisions made in the thread.",
    )
    pending_tasks: list[str] = Field(
        default_factory=list,
        description="Pending tasks mentioned.",
    )
    deadlines: list[str] = Field(
        default_factory=list,
        description="Deadlines or important dates.",
    )
    action_items: list[str] = Field(
        default_factory=list,
        description="Specific action items.",
    )
    people_involved: list[str] = Field(
        default_factory=list,
        description="People or senders involved in the thread.",
    )
