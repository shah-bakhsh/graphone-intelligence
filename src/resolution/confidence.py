"""Confidence thresholds and decision policy for entity resolution."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ResolutionDecision(str, Enum):
    AUTOMATIC = "AUTOMATIC"
    REVIEW = "REVIEW"
    UNRESOLVED = "UNRESOLVED"


@dataclass
class ConfidenceThresholds:
    auto_threshold: float = 0.95
    review_threshold: float = 0.85

    def decide(self, score: float) -> ResolutionDecision:
        if score >= self.auto_threshold:
            return ResolutionDecision.AUTOMATIC
        if score >= self.review_threshold:
            return ResolutionDecision.REVIEW
        return ResolutionDecision.UNRESOLVED
