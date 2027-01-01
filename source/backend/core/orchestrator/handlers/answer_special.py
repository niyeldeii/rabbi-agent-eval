"""
Special answer handlers for reviews and assessments.
"""

from typing import Dict, Any, Optional, List, TYPE_CHECKING
import json
import logging

from core.orchestrator.models import SessionPhase
from agents import LearnerStateUpdate
from core.orchestrator.handlers.progress import evaluate_with_memory_agent

if TYPE_CHECKING:
    from core.orchestrator.service import OrchestratorService

logger = logging.getLogger(__name__)


async def handle_review_answer(
    orchestrator: "OrchestratorService",
    session_id: str, session: Any, pending_quiz: Dict,
    answers: List, uid: str, topic: Optional[str]
) -> Dict[str, Any]:
    """Handle answer submission for spaced repetition review quizzes."""
    review_concept = pending_quiz.get("review_concept", "")
    remaining_reviews = pending_quiz.get("remaining_reviews", [])
    correct_answer = pending_quiz.get("correct_answer")
    quiz_options = pending_quiz.get("options", [])

    is_correct = _check_review_answer(answers, correct_answer, quiz_options)

    quality = 4 if is_correct else 2
    if isinstance(answers, list) and len(answers) > 0 and isinstance(answers[0], dict):
        quality = answers[0].get("self_rating", quality)

    sr_result = orchestrator.spaced_rep_service.record_review(uid, review_concept, quality)

    orchestrator.session_manager.update_mastery(
        session_id, review_concept, sr_result.get("new_mastery", 0.5),
        evidence=f"Review {'correct' if is_correct else 'incorrect'}, quality={quality}",
        topic=topic
    )

    orchestrator.session_manager.update_session(session_id, {"pending_quiz_json": None})

    if remaining_reviews:
        orchestrator._set_phase(session_id, SessionPhase.REVIEWING)
        return {
            "status": "review_evaluated",
            "phase": SessionPhase.REVIEWING.value,
            "concept": review_concept,
            "is_correct": is_correct,
            "quality": quality,
            "sr_result": sr_result,
            "remaining_reviews": len(remaining_reviews),
            "next": "step",
        }

    orchestrator._set_phase(session_id, SessionPhase.TEACHING)
    return {
        "status": "review_complete",
        "phase": SessionPhase.TEACHING.value,
        "concept": review_concept,
        "is_correct": is_correct,
        "quality": quality,
        "sr_result": sr_result,
        "next": "step",
    }


def _check_review_answer(answers: List, correct_answer: Any, quiz_options: list) -> bool:
    """Check if the review answer is correct."""
    if not answers or correct_answer is None:
        return False

    user_answer = answers[0] if isinstance(answers, list) else answers
    if isinstance(user_answer, dict):
        user_answer = user_answer.get("answer", user_answer.get("response", ""))

    if isinstance(correct_answer, int):
        try:
            user_idx = int(user_answer)
            return user_idx == correct_answer
        except (ValueError, TypeError):
            user_str = str(user_answer).strip().lower()
            if quiz_options and 0 <= correct_answer < len(quiz_options):
                correct_str = str(quiz_options[correct_answer]).strip().lower()
                return user_str == correct_str
            return False

    return str(user_answer).strip().lower() == str(correct_answer).strip().lower()


async def handle_assessment_answer(
    orchestrator: "OrchestratorService",
    session_id: str, session: Any, pending_quiz: Dict,
    answers: List, uid: str, topic: Optional[str]
) -> Dict[str, Any]:
    """Handle answer submission for standalone assessment sections with auto-advance."""
    concepts = pending_quiz.get("concept_tags", [])
    assessment_type = pending_quiz.get("assessment_type", "assessment")
    section_idx = pending_quiz.get("section_idx", 0)
    questions = pending_quiz.get("questions", [])

    prompt = f"""Evaluate this assessment submission:
Assessment type: {assessment_type}
Questions: {json.dumps(questions)}
Learner answers: {answers}
Concepts tested: {concepts}

Generate LearnerStateUpdate with:
1. mastery_updates for each concept tested
2. strengths observed
3. weaknesses/gaps detected
4. recommended_pace based on performance"""

    state_update = await evaluate_with_memory_agent(orchestrator, prompt)

    if state_update:
        for mu in state_update.mastery_updates:
            orchestrator.session_manager.update_mastery(
                session_id, mu.concept_tag, mu.new_score, mu.evidence, topic=topic
            )

    orchestrator.session_manager.update_session(session_id, {"pending_quiz_json": None})

    curriculum_json = getattr(session, 'curriculum_json', None) or {}
    sections = curriculum_json.get("sections", [])
    if section_idx < len(sections):
        section = sections[section_idx]
        section_id = section.get("id", f"assessment_{section_idx}")
        orchestrator.session_manager.update_section_progress(session_id, section_id, "completed", concepts)
        summary = f"Assessment completed: {section.get('title', 'Assessment')}. Concepts tested: {', '.join(concepts)}"
        orchestrator.session_manager.update_session(session_id, {"last_step_summary": summary})

    needs_remediation = _check_needs_remediation(state_update)

    if needs_remediation:
        orchestrator._set_phase(session_id, SessionPhase.REMEDIATING)
        orchestrator.prefetch_service.invalidate_cache(session_id, from_idx=section_idx, reason="remediation_triggered")
        return {
            "status": "assessment_needs_remediation",
            "phase": SessionPhase.REMEDIATING.value,
            "assessment_type": assessment_type,
            "mastery_updates": [mu.model_dump() for mu in state_update.mastery_updates] if state_update else [],
            "weaknesses": state_update.weaknesses if state_update else [],
            "next": "step",
        }

    next_state = orchestrator.session_manager.advance_to_next_section(session_id)

    if next_state.get("status") == "completed":
        orchestrator._set_phase(session_id, SessionPhase.COMPLETED)
        orchestrator.prefetch_service.clear_session_cache(session_id)
        return {
            "status": "assessment_complete_session_done",
            "phase": SessionPhase.COMPLETED.value,
            "assessment_type": assessment_type,
            "mastery_updates": [mu.model_dump() for mu in state_update.mastery_updates] if state_update else [],
            "celebration": "Congratulations! You've completed the learning session!",
        }

    orchestrator._set_phase(session_id, SessionPhase.TEACHING)
    return {
        "status": "assessment_passed",
        "phase": SessionPhase.TEACHING.value,
        "assessment_type": assessment_type,
        "mastery_updates": [mu.model_dump() for mu in state_update.mastery_updates] if state_update else [],
        "auto_advanced": True,
        "next": "step",
    }


def _check_needs_remediation(state_update: Optional[LearnerStateUpdate]) -> bool:
    """Check if remediation is needed based on assessment results."""
    if not state_update or not state_update.weaknesses:
        return False

    avg_score = 0.5
    if state_update.mastery_updates:
        avg_score = sum(mu.new_score for mu in state_update.mastery_updates) / len(state_update.mastery_updates)

    return avg_score < 0.6 or len(state_update.weaknesses) >= 2
