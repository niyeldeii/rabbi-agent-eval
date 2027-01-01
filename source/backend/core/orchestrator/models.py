"""
Orchestrator models: Enums and Pydantic models for the event-based orchestrator.
"""

from typing import Dict, Any, Optional
from enum import Enum

from pydantic import BaseModel, Field


class SessionPhase(str, Enum):
    """Phase states for the tutoring session state machine."""
    BOOTSTRAP = "bootstrap"
    TEACHING = "teaching"
    AWAITING_ANSWER = "awaiting_answer"
    EVALUATING = "evaluating"
    REMEDIATING = "remediating"
    REVIEWING = "reviewing"
    AWAITING_CLARIFICATION = "awaiting_clarification"
    COMPLETED = "completed"


class EventType(str, Enum):
    """Input event types that trigger state transitions."""
    START = "start"
    ADVANCE = "advance"
    ANSWER_SUBMITTED = "answer_submitted"
    CHAT_MESSAGE = "chat_message"
    REVIEW_RECORDED = "review_recorded"
    SKIP_SECTION = "skip_section"
    SKIP_ASSESSMENT = "skip_assessment"
    CLARIFICATION_RESPONSE = "clarification_response"
    PAUSE = "pause"
    RESUME = "resume"


class InputEvent(BaseModel):
    """Incoming event from the learner/frontend."""
    type: EventType
    data: Dict[str, Any] = Field(default_factory=dict)


class OutputEvent(BaseModel):
    """Outgoing event to the frontend (SSE)."""
    type: str
    data: Dict[str, Any] = Field(default_factory=dict)
    progress: Optional[float] = None


class StepPlan(BaseModel):
    """Plan for the next step to execute."""
    phase: SessionPhase
    action: str
    context: Dict[str, Any] = Field(default_factory=dict)


SECTION_TYPE_ALIASES = {
    "quiz": "micro_quiz",
    "test": "assessment",
    "exam": "final_assessment",
    "checkpoint": "checkpoint_assessment",
    "check": "checkpoint_assessment",
    "review": "spaced_review",
    "lesson": "lesson",
    "intro": "activation",
    "introduction": "activation",
    "summary": "synthesis",
    "wrap_up": "synthesis",
    "wrapup": "synthesis",
    "practice": "guided_practice",
    "exercise": "guided_practice",
    "exercises": "guided_practice",
}

ASSESSMENT_TYPES = {"assessment", "checkpoint_assessment", "micro_quiz", "final_assessment"}


def normalize_section_type(section_type: str) -> str:
    """Normalize section type strings to canonical values."""
    if not section_type:
        return "lesson"
    normalized = section_type.lower().strip().replace("-", "_").replace(" ", "_")
    return SECTION_TYPE_ALIASES.get(normalized, normalized)


__all__ = [
    "SessionPhase",
    "EventType",
    "InputEvent",
    "OutputEvent",
    "StepPlan",
    "SECTION_TYPE_ALIASES",
    "ASSESSMENT_TYPES",
    "normalize_section_type",
]
