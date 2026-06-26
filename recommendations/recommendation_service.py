"""End-to-end AI recommendation generation and supervisor review."""

import logging

from django.db import transaction
from django.utils import timezone

from accounts.models import User
from cases.models import CaseEvent, Intervention, YouthCase
from cases.services import CaseService
from core.constants import UserRole
from governance.models import AuditLog
from governance.services import AuditService
from recommendations.fallback_service import build_fallback_payload
from recommendations.llm_service import LLMServiceError, generate_recommendation, insufficient_evidence_payload
from recommendations.models import InterventionRecommendation
from recommendations.rag_service import build_retrieval_query, retrieve_relevant_chunks
from recommendations.schemas import RecommendationPayload

logger = logging.getLogger("hope_youth")


class RecommendationPermissionError(PermissionError):
    pass


def _assert_supervisor(user: User) -> None:
    if user.role not in (UserRole.COUNSELOR, UserRole.PLATFORM_ADMIN):
        raise RecommendationPermissionError("Only counselors may use AI recommendations.")


def build_student_context(case: YouthCase) -> str:
    education = getattr(case, "education", None)
    lines = [
        f"Case code: {case.case_code}",
        f"Student code (pseudonym): {case.pseudonym}",
        f"Age: {case.age}",
        f"Governorate: {case.get_governorate_display()}",
        f"School: {case.school_name}",
        f"Concern level: {case.get_risk_level_display()}",
        f"Risk score: {case.risk_score}/100",
        f"Risk explanation: {case.risk_explanation}",
        f"Case status: {case.get_status_display()}",
    ]
    if education:
        lines.extend(
            [
                f"Attendance: {education.attendance_rate}%",
                f"Grade trend: {education.get_grade_trend_display()}",
                f"Missed days last term: {education.missed_days_last_term}",
                f"Behavior notes: {education.behavior_notes or '—'}",
                f"Prior support sessions: {education.support_sessions_count}",
            ]
        )
    prior = case.interventions.order_by("-created_at")[:3]
    if prior:
        lines.append("Recent support plans:")
        for item in prior:
            lines.append(f"- {item.title}: {item.explanation[:200]}")
    return "\n".join(lines)


@transaction.atomic
def generate_for_case(
    *,
    case: YouthCase,
    actor: User,
    correlation_id: str | None = None,
) -> InterventionRecommendation:
    _assert_supervisor(actor)
    if not CaseService.cases_for_user(actor).filter(pk=case.pk).exists():
        raise RecommendationPermissionError("You cannot access this case.")

    student_context = build_student_context(case)
    query = build_retrieval_query(
        risk_level=case.risk_level,
        governorate=case.get_governorate_display(),
        summary=case.risk_explanation,
    )
    chunks = retrieve_relevant_chunks(query)

    source = InterventionRecommendation.Source.LLM
    try:
        if not chunks:
            payload = insufficient_evidence_payload()
        else:
            payload = generate_recommendation(
                student_context=student_context,
                retrieved_chunks=chunks,
            )
    except LLMServiceError as exc:
        payload = build_fallback_payload(case, chunks, llm_error=str(exc))
        source = InterventionRecommendation.Source.FALLBACK
        logger.warning(
            "AI draft FALLBACK for %s (%s chunks retrieved). LLM error: %s",
            case.case_code,
            len(chunks),
            str(exc)[:300],
        )
    else:
        action_titles = [a.title for a in payload.recommended_actions]
        logger.info(
            "AI draft LLM for %s (%s chunks): %s — %s",
            case.case_code,
            len(chunks),
            ", ".join(action_titles) or "(insufficient evidence)",
            payload.justification[:180],
        )

    record = InterventionRecommendation.objects.create(
        case=case,
        status=InterventionRecommendation.Status.DRAFT,
        source=source,
        payload=payload.model_dump(),
        retrieval_snapshot=chunks,
        generated_by=actor,
    )

    CaseEvent.objects.create(
        case=case,
        event_type=CaseEvent.EventType.NOTE,
        description=(
            f"Support draft prepared ({record.get_source_display()}). "
            "Awaiting counselor review."
        ),
        actor=actor,
        actor_role=actor.role,
        metadata={"recommendation_id": record.pk, "source": source},
    )
    AuditService.log(
        actor=actor,
        action="ai_recommendation_generated",
        target_type="case",
        target_id=case.case_code,
        result=AuditLog.Result.SUCCESS,
        detail={"recommendation_id": record.pk, "source": source},
        correlation_id=correlation_id,
    )
    return record


@transaction.atomic
def approve_recommendation(
    *,
    recommendation: InterventionRecommendation,
    actor: User,
    edited_payload: dict | None = None,
    reviewer_notes: str = "",
    create_interventions: bool = True,
    correlation_id: str | None = None,
) -> InterventionRecommendation:
    _assert_supervisor(actor)
    if recommendation.status != InterventionRecommendation.Status.DRAFT:
        raise ValueError("Only draft recommendations can be approved.")

    payload_data = edited_payload or recommendation.payload
    payload = RecommendationPayload.model_validate(payload_data)

    recommendation.status = InterventionRecommendation.Status.APPROVED
    recommendation.payload = payload.model_dump()
    recommendation.reviewed_by = actor
    recommendation.reviewed_at = timezone.now()
    recommendation.reviewer_notes = reviewer_notes
    recommendation.save()

    if create_interventions and not payload.insufficient_evidence:
        for index, action in enumerate(payload.recommended_actions, start=1):
            priority_map = {"low": 3, "medium": 2, "high": 1}
            Intervention.objects.create(
                case=recommendation.case,
                title=action.title[:200],
                explanation=action.description,
                priority_order=priority_map.get(action.priority, index),
                created_by=actor,
            )

    CaseEvent.objects.create(
        case=recommendation.case,
        event_type=CaseEvent.EventType.INTERVENTION,
        description="Counselor approved a support draft.",
        actor=actor,
        actor_role=actor.role,
        metadata={"recommendation_id": recommendation.pk},
    )
    AuditService.log(
        actor=actor,
        action="ai_recommendation_approved",
        target_type="case",
        target_id=recommendation.case.case_code,
        result=AuditLog.Result.SUCCESS,
        detail={"recommendation_id": recommendation.pk},
        correlation_id=correlation_id,
    )
    return recommendation


@transaction.atomic
def reject_recommendation(
    *,
    recommendation: InterventionRecommendation,
    actor: User,
    reviewer_notes: str = "",
    correlation_id: str | None = None,
) -> InterventionRecommendation:
    _assert_supervisor(actor)
    if recommendation.status != InterventionRecommendation.Status.DRAFT:
        raise ValueError("Only draft recommendations can be rejected.")

    recommendation.status = InterventionRecommendation.Status.REJECTED
    recommendation.reviewed_by = actor
    recommendation.reviewed_at = timezone.now()
    recommendation.reviewer_notes = reviewer_notes
    recommendation.save()

    AuditService.log(
        actor=actor,
        action="ai_recommendation_rejected",
        target_type="case",
        target_id=recommendation.case.case_code,
        result=AuditLog.Result.SUCCESS,
        detail={"recommendation_id": recommendation.pk},
        correlation_id=correlation_id,
    )
    return recommendation
