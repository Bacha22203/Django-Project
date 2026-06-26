"""Pydantic schemas for structured LLM outputs (Track F)."""

from pydantic import BaseModel, Field, field_validator, model_validator


# One source document reference (file name, page, quote)
class SourceCitation(BaseModel):
    document_name: str
    page: int = Field(ge=1)
    source_file: str = ""
    excerpt: str = ""


# One suggested action with priority and citations
class RecommendedAction(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1)
    priority: str
    citations: list[SourceCitation] = Field(default_factory=list)

    @field_validator("priority")
    @classmethod
    def normalize_priority(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"low", "medium", "high"}:
            raise ValueError("priority must be low, medium, or high")
        return normalized


# Full LLM response shape — summary, actions, and evidence flag
class RecommendationPayload(BaseModel):
    risk_assessment_summary: str = Field(min_length=1)
    recommended_actions: list[RecommendedAction] = Field(default_factory=list)
    justification: str = Field(min_length=1)
    overall_citations: list[SourceCitation] = Field(default_factory=list)
    insufficient_evidence: bool = False

    @model_validator(mode="after")
    def check_actions_or_insufficient(self):
        if not self.insufficient_evidence and not self.recommended_actions:
            raise ValueError(
                "recommended_actions required unless insufficient_evidence is true"
            )
        return self

    def has_citations(self) -> bool:
        if self.insufficient_evidence:
            return True
        if self.overall_citations:
            return True
        return all(action.citations for action in self.recommended_actions)
