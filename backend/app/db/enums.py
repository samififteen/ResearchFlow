"""Shared lifecycle/status constants used across models, agents and the API."""

from __future__ import annotations


class SessionStatus:
    PENDING = "pending"
    PLANNING = "planning"
    RESEARCHING = "researching"
    VERIFYING = "verifying"
    ANALYZING = "analyzing"
    WRITING = "writing"
    REVIEWING = "reviewing"
    REVISING = "revising"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    AWAITING_REVIEW = "awaiting_review"

    TERMINAL = {COMPLETED, FAILED, CANCELLED}


class AgentStatus:
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    REQUIRES_REVIEW = "requires_review"


class TaskStatus:
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class ClaimStatus:
    VERIFIED = "verified"
    PARTIAL = "partially_supported"
    UNSUPPORTED = "unsupported"
    CONTRADICTORY = "contradictory"

    ALL = {VERIFIED, PARTIAL, UNSUPPORTED, CONTRADICTORY}


class AgentRole:
    PLANNER = "planner"
    RESEARCHER = "researcher"
    VERIFIER = "verifier"
    CRITIC = "critic"
    WRITER = "writer"
    QA = "qa"


class Depth:
    QUICK = "quick"
    STANDARD = "standard"
    DEEP = "deep"

    PRESETS = {
        QUICK: {"agents": 2, "sources_per_task": 3, "iterations": 1, "revisions": 0},
        STANDARD: {"agents": 3, "sources_per_task": 4, "iterations": 1, "revisions": 1},
        DEEP: {"agents": 4, "sources_per_task": 6, "iterations": 2, "revisions": 2},
    }

    @classmethod
    def preset(cls, depth: str) -> dict[str, int]:
        return cls.PRESETS.get(depth, cls.PRESETS[cls.STANDARD])


# Stage ordering used by the UI progress bar and the SSE contract.
PIPELINE_STAGES: list[dict[str, str]] = [
    {"key": "planning", "label": "Planning", "agent": AgentRole.PLANNER},
    {"key": "researching", "label": "Research", "agent": AgentRole.RESEARCHER},
    {"key": "verifying", "label": "Verification", "agent": AgentRole.VERIFIER},
    {"key": "analyzing", "label": "Critical analysis", "agent": AgentRole.CRITIC},
    {"key": "writing", "label": "Report writing", "agent": AgentRole.WRITER},
    {"key": "reviewing", "label": "Quality assurance", "agent": AgentRole.QA},
]
