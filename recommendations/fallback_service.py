"""Deterministic recommendations when the LLM is unavailable."""

from cases.models import YouthCase
from recommendations.schemas import RecommendationPayload, RecommendedAction, SourceCitation


def _describe_llm_failure(llm_error: str) -> str:
    """Counselor-facing note — technical details stay in server logs only."""
    lowered = llm_error.lower()
    if "429" in llm_error or "rate" in lowered or "too many requests" in lowered:
        return "The assistant was busy and could not finish this draft."
    if "timeout" in lowered or "timed out" in lowered:
        return "The assistant took too long to respond."
    if llm_error:
        return "The assistant could not complete this draft."
    return "The assistant was unavailable."


def build_fallback_payload(
    case: YouthCase,
    chunks: list[dict],
    *,
    llm_error: str = "",
) -> RecommendationPayload:
    education = getattr(case, "education", None)
    actions: list[RecommendedAction] = []

    if case.risk_level == "high":
        actions.append(
            RecommendedAction(
                title="Priority counselor review",
                description=(
                    "Schedule a supportive review with the student and family within one week. "
                    "Focus on attendance barriers and collaborative solutions."
                ),
                priority="high",
                citations=_citations_from_chunks(chunks, fallback_doc="Supervisor Decision Framework"),
            )
        )
    if education and float(education.attendance_rate) < 75:
        actions.append(
            RecommendedAction(
                title="Attendance support plan",
                description=(
                    "Apply the absenteeism response steps: identify barriers, "
                    "engage family, and coordinate with school staff using a non-punitive approach."
                ),
                priority="medium",
                citations=_citations_from_chunks(chunks, fallback_doc="Absenteeism Response Protocol"),
            )
        )
    if not actions:
        actions.append(
            RecommendedAction(
                title="Continue monitoring",
                description=(
                    "Maintain regular check-ins and document observations. "
                    "Escalate if concern level increases."
                ),
                priority="low",
                citations=_citations_from_chunks(chunks),
            )
        )

    if chunks:
        retrieval_note = "Relevant school guidelines were found for this case."
    else:
        retrieval_note = "No matching school guidelines were found for this case."

    return RecommendationPayload(
        risk_assessment_summary=case.risk_explanation,
        recommended_actions=actions,
        justification=(
            f"This is a backup draft prepared from this student's profile and school guidelines. "
            f"{_describe_llm_failure(llm_error)} {retrieval_note} "
            "Please review carefully before approving."
        ),
        overall_citations=_citations_from_chunks(chunks)[:2],
        insufficient_evidence=False,
    )


def _citations_from_chunks(
    chunks: list[dict],
    *,
    fallback_doc: str = "",
) -> list[SourceCitation]:
    if chunks:
        chunk = chunks[0]
        return [
            SourceCitation(
                document_name=chunk.get("document_name", "School guidelines"),
                page=int(chunk.get("page", 1)),
                source_file=chunk.get("source_file", ""),
                excerpt=(chunk.get("text", "")[:180]),
            )
        ]
    if fallback_doc:
        return [
            SourceCitation(
                document_name=fallback_doc,
                page=1,
                source_file="",
                excerpt="Please review the linked guideline.",
            )
        ]
    return [
        SourceCitation(
            document_name="Hope Bridge guidelines",
            page=1,
            source_file="",
            excerpt="Based on standard support guidance.",
        )
    ]
