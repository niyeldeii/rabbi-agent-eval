"""
Answer submission handlers for regular quizzes.
"""

from typing import Dict, Any, Optional, TYPE_CHECKING
import json
import logging

from core.orchestrator.models import SessionPhase
from core.orchestrator.handlers.utils import error_response
from core.orchestrator.handlers.progress import (
    evaluate_with_memory_agent,
    determine_next_action,
)

if TYPE_CHECKING:
    from core.orchestrator.service import OrchestratorService

logger = logging.getLogger(__name__)


async def handle_answer(
    orchestrator: "OrchestratorService",
    session_id: str,
    session: Any,
    current_phase: SessionPhase,
    data: Dict,
) -> Dict[str, Any]:
    """Handle answer submission for quizzes."""
    if current_phase != SessionPhase.AWAITING_ANSWER:
        return error_response("Not awaiting answer", current_phase)

    orchestrator._set_phase(session_id, SessionPhase.EVALUATING)

    pending_quiz = getattr(session, 'pending_quiz_json', None)
    answers = data.get("answers", [])
    uid = session.learner.user_id if session.learner else "unknown"
    mastery = orchestrator.session_manager.get_learner_mastery_scores(uid)
    topic = getattr(session, 'topic', None)

    # Handle review quiz
    is_review_quiz = pending_quiz.get("is_review", False) if pending_quiz else False
    if is_review_quiz and pending_quiz:
        from core.orchestrator.handlers.answer_special import handle_review_answer
        topic_str: Optional[str] = str(topic) if topic else None
        return await handle_review_answer(orchestrator, session_id, session, dict(pending_quiz), answers, uid, topic_str)

    # Handle assessment quiz
    is_assessment = pending_quiz.get("is_assessment", False) if pending_quiz else False
    if is_assessment and pending_quiz:
        from core.orchestrator.handlers.answer_special import handle_assessment_answer
        topic_str = str(topic) if topic else None
        return await handle_assessment_answer(orchestrator, session_id, session, dict(pending_quiz), answers, uid, topic_str)

    # Handle regular quiz
    return await _handle_regular_answer(orchestrator, session_id, session, pending_quiz, answers, uid, mastery, topic)


async def _handle_regular_answer(
    orchestrator: "OrchestratorService",
    session_id: str, session: Any, pending_quiz: Dict,
    answers: list, uid: str, mastery: Dict, topic: Any
) -> Dict[str, Any]:
    """Handle regular quiz answer evaluation."""
    concepts = pending_quiz.get("concept_tags", []) if pending_quiz and isinstance(pending_quiz, dict) else []

    prompt = f"""Evaluate this learner's response:
Quiz context: {json.dumps(pending_quiz) if pending_quiz else 'Open response'}
Learner answers: {answers}
Current mastery: {mastery}
Concepts tested: {concepts}

Generate LearnerStateUpdate with mastery changes, strengths, weaknesses."""

    state_update = await evaluate_with_memory_agent(orchestrator, prompt)

    if state_update:
        for mu in state_update.mastery_updates:
            orchestrator.session_manager.update_mastery(
                session_id, mu.concept_tag, mu.new_score, mu.evidence, topic=topic
            )

    orchestrator.session_manager.update_session(session_id, {"pending_quiz_json": None})

    return await determine_next_action(orchestrator, session_id, uid, topic, state_update)
