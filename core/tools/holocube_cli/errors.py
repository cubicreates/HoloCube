"""Deterministic exit codes and CEO-readable error structures for Holocube CLI."""

from __future__ import annotations

from dataclasses import dataclass

EXIT_OK = 0
EXIT_VALIDATION_FAILED = 10
EXIT_CONFLICT_OR_DIVERGENCE = 20
EXIT_PRECONDITION_BLOCKED = 30
EXIT_SANDBOX_OR_PERMISSION_BLOCKED = 40
EXIT_LOCK_CONTENTION_OR_UNCERTAIN = 50
EXIT_CAPABILITY_UNAVAILABLE_IN_FALLBACK = 78
EXIT_INTERNAL_IO_ERROR = 90


@dataclass(frozen=True)
class CeoBrief:
    """Plain-English explanation for the CEO when an operation stops."""

    what_happened: str
    why_holocube_stopped: str
    risk_if_ignored: str
    action_required: str

    def to_dict(self) -> dict[str, str]:
        return {
            "what_happened": self.what_happened,
            "why_holocube_stopped": self.why_holocube_stopped,
            "risk_if_ignored": self.risk_if_ignored,
            "action_required": self.action_required,
        }


class HolocubeError(Exception):
    """Structured error carrying deterministic exit code and CEO brief."""

    def __init__(
        self,
        error_code: str,
        message: str,
        exit_code: int,
        ceo_brief: CeoBrief,
        *,
        execution_outcome: str = "FAILED",
        verification_level: str = "NOT_TESTED",
        certification_status: str = "NOT_APPLICABLE",
    ) -> None:
        super().__init__(message)
        self.error_code = error_code
        self.message = message
        self.exit_code = exit_code
        self.ceo_brief = ceo_brief
        self.execution_outcome = execution_outcome
        self.verification_level = verification_level
        self.certification_status = certification_status
