"""
Shared utilities for event handlers.
"""

from typing import Dict, Any
from core.orchestrator.models import SessionPhase


def error_response(message: str, phase: SessionPhase) -> Dict[str, Any]:
    """Create error response dict."""
    return {"error": message, "status": "error", "phase": phase.value}
