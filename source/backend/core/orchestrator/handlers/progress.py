"""
Progress tracking and next action determination helpers.
"""

from typing import Dict, Any, Optional, List, TYPE_CHECKING
import logging

from core.orchestrator.models import SessionPhase
from agents import LearnerStateUpdate, ProgressReport

if TYPE_CHECKING:
    from core.orchestrator.service import OrchestratorService

logger = logging.getLogger(__name__)


async def evaluate_with_memory_agent(
    orchestrator: "OrchestratorService",
    prompt: str
) -> Optional[LearnerStateUpdate]:
    """Evaluate answer using memory agent."""
    try:
        result = await orchestrator.memory_agent.arun(prompt)
        content = getattr(result, 'content', result)
        if isinstance(content, dict):
            return LearnerStateUpdate.model_validate(content)
        if isinstance(content, LearnerStateUpdate):
            return content
    except Exception as e:
        logger.error(f"Memory agent evaluation failed: {e}")
    return None


async def get_progress_report(
    orchestrator: "OrchestratorService",
    mastery: Dict, sections_completed: int, sections_remaining: int,
    state_update: Optional[LearnerStateUpdate], due_reviews: list, topic: Any
) -> Optional[ProgressReport]:
    """Get progress analysis from progress tracker agent."""
    try:
        progress_prompt = f"""Analyze learner progress and decide next action:

Current mastery scores: {mastery}
Sections completed: {sections_completed}
Sections remaining: {sections_remaining}
Recent evaluation: {state_update.model_dump() if state_update else 'No evaluation data'}
Weaknesses detected: {state_update.weaknesses if state_update else []}
Strengths detected: {state_update.strengths if state_update else []}
Due reviews (spaced rep): {len(due_reviews)} concepts need review
Topic: {topic}

Decide next_action:
- "next_section" if learner is ready to continue
- "remediation" if systematic confusion or gaps detected  
- "review" if spaced repetition reviews are due and should be prioritized
- "skip_ahead" if learner demonstrates mastery beyond current level
- "adjust_difficulty" if pace needs changing
- "complete" if all learning goals achieved"""

        result = await orchestrator.progress_agent.arun(progress_prompt)
        content = getattr(result, 'content', result)
        if isinstance(content, dict):
            return ProgressReport.model_validate(content)
        if isinstance(content, ProgressReport):
            return content
    except Exception as e:
        logger.warning(f"Progress tracker failed, using fallback logic: {e}")
    return None


def determine_next_action_type(
    progress_report: Optional[ProgressReport],
    state_update: Optional[LearnerStateUpdate],
    due_reviews: list
) -> str:
    """Determine next action type from available data."""
    if progress_report:
        return progress_report.next_action

    if state_update and state_update.weaknesses:
        return "remediation"

    if due_reviews and len(due_reviews) >= 2:
        return "review"

    return "next_section"


def build_next_action_response(
    orchestrator: "OrchestratorService",
    session_id: str, current_idx: int, next_action: str,
    state_update: Optional[LearnerStateUpdate],
    progress_report: Optional[ProgressReport],
    due_reviews: list
) -> Dict[str, Any]:
    """Build response dict based on next action."""
    if next_action == "remediation":
        orchestrator._set_phase(session_id, SessionPhase.REMEDIATING)
        return {
            "status": "needs_remediation",
            "phase": SessionPhase.REMEDIATING.value,
            "weaknesses": state_update.weaknesses if state_update else [],
            "progress": progress_report.model_dump() if progress_report else None,
            "next": "step",
        }

    if next_action == "review":
        orchestrator._set_phase(session_id, SessionPhase.REVIEWING)
        return {
            "status": "review_due",
            "phase": SessionPhase.REVIEWING.value,
            "due_reviews": [{"concept_tag": r.concept_tag, "urgency": r.urgency} for r in due_reviews],
            "progress": progress_report.model_dump() if progress_report else None,
            "next": "step",
        }

    if next_action == "complete":
        orchestrator._set_phase(session_id, SessionPhase.COMPLETED)
        orchestrator.prefetch_service.clear_session_cache(session_id)
        return {
            "status": "completed",
            "phase": SessionPhase.COMPLETED.value,
            "celebration": progress_report.celebration_message if progress_report else "Congratulations!",
            "mastery_updates": [mu.model_dump() for mu in state_update.mastery_updates] if state_update else [],
            "next": None,
        }

    if next_action == "skip_ahead":
        sections_to_skip = 1
        orchestrator.session_manager.mark_sections_skipped(session_id, list(range(current_idx, current_idx + sections_to_skip)))
        orchestrator._set_phase(session_id, SessionPhase.TEACHING)
        return {
            "status": "skipping_ahead",
            "phase": SessionPhase.TEACHING.value,
            "sections_skipped": sections_to_skip,
            "progress": progress_report.model_dump() if progress_report else None,
            "next": "step",
        }

    orchestrator._set_phase(session_id, SessionPhase.TEACHING)
    return {
        "status": "evaluated",
        "phase": SessionPhase.TEACHING.value,
        "mastery_updates": [mu.model_dump() for mu in state_update.mastery_updates] if state_update else [],
        "progress": progress_report.model_dump() if progress_report else None,
        "next": "step",
    }


async def determine_next_action(
    orchestrator: "OrchestratorService",
    session_id: str, uid: str, topic: Any, state_update: Optional[LearnerStateUpdate]
) -> Dict[str, Any]:
    """Determine the next action based on evaluation results."""
    session = orchestrator.session_manager.get_session(session_id)
    updated_mastery = orchestrator.session_manager.get_learner_mastery_scores(uid)
    curriculum_json = getattr(session, 'curriculum_json', None) or {}
    sections = curriculum_json.get("sections", [])
    current_idx = orchestrator.session_manager.get_current_section_index(session_id)
    sections_completed = current_idx
    sections_remaining = len(sections) - current_idx

    topic_filter: Optional[str] = str(topic) if topic else None
    due_reviews = orchestrator.spaced_rep_service.get_due_reviews(uid, limit=3, topic=topic_filter)

    progress_report = await get_progress_report(
        orchestrator, updated_mastery, sections_completed, sections_remaining, state_update, due_reviews, topic
    )

    next_action = determine_next_action_type(progress_report, state_update, due_reviews)

    return build_next_action_response(
        orchestrator, session_id, current_idx, next_action, state_update, progress_report, due_reviews
    )
