"""Memory Agent: Dynamically updates learner state through sophisticated inference."""

from typing import Dict, Any, List, Optional
from agno.agent import Agent
from agno.models.openai import OpenAIChat
from agno.db.postgres import PostgresDb
from agno.memory.manager import MemoryManager
from agno.knowledge.knowledge import Knowledge
from pydantic import BaseModel, Field

from utils.config import ModelConfig
from prompts.memory_prompts import MEMORY_INSTRUCTIONS


class MasteryUpdate(BaseModel):
    """Mastery update with rich evidence."""
    concept_tag: str
    old_score: float
    new_score: float
    delta: float
    confidence: float = Field(description="How confident are we in this inference: 0-1")
    evidence: str = Field(description="What observations support this update")
    evidence_type: str = Field(default="direct", description="direct/inferred/transferred")


class PreferenceInsight(BaseModel):
    """Discovered learning preference."""
    preference_type: str = Field(description="modality/pace/tone/complexity/timing")
    value: str = Field(description="The preferred value")
    confidence: float = Field(description="Confidence in this preference: 0-1")
    supporting_evidence: str = Field(description="What observations led to this")


class LearnerStateUpdate(BaseModel):
    """Complete learner state update with reasoning."""
    mastery_updates: Optional[List[MasteryUpdate]] = Field(default=None)
    preferences_learned: Optional[List[PreferenceInsight]] = Field(default=None)
    strengths: Optional[List[str]] = Field(default=None)
    weaknesses: Optional[List[str]] = Field(default=None)
    learning_patterns: Optional[List[str]] = Field(default=None, description="Observed learning behavior patterns")
    learning_velocity: float = Field(description="How fast is learner progressing: 0.5=slow, 1=normal, 1.5=fast")
    engagement_level: float = Field(description="How engaged is learner: 0-1")
    fatigue_indicators: Optional[List[str]] = Field(default=None, description="Signs of cognitive fatigue")
    recommended_pace: str
    recommended_difficulty: str
    recommended_modality: Optional[str] = Field(default=None, description="Best modality for this learner")
    session_summary: str = Field(default="", description="Brief summary of learning progress")


def create_memory_agent(
    model_id: str = "gpt-4.1-nano",
    db: Optional[PostgresDb] = None,
    memory_manager: Optional[MemoryManager] = None,
    knowledge: Optional[Knowledge] = None,
    search_knowledge: bool = False,
) -> Agent:
    """
    Create Memory Agent for sophisticated learner state inference.
    
    Uses multi-signal analysis to update learner model with appropriate confidence.
    """
    return Agent(
        name="MemoryAgent",
        model=OpenAIChat(id=model_id, temperature=ModelConfig.get_temperature("memory")),
        db=db,
        memory_manager=memory_manager,
        knowledge=knowledge,
        search_knowledge=search_knowledge,
        description="Dynamically updates learner state through sophisticated inference.",
        add_history_to_context=True,
        add_datetime_to_context=True,
        instructions=MEMORY_INSTRUCTIONS,
        output_schema=LearnerStateUpdate,
        markdown=False,
    )
