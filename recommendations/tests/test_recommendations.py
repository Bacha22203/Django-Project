import json
from decimal import Decimal
from unittest.mock import patch

import pytest
from django.test import Client
from django.urls import reverse

from cases.services import CaseService
from core.constants import Governorate, UserRole
from recommendations.fallback_service import build_fallback_payload
from recommendations.llm_service import LLMServiceError
from recommendations.models import InterventionRecommendation
from recommendations.recommendation_service import (
    RecommendationPermissionError,
    approve_recommendation,
    generate_for_case,
)
from recommendations.schemas import RecommendationPayload, RecommendedAction, SourceCitation


SAMPLE_LLM_JSON = {
    "risk_assessment_summary": "Student shows attendance and engagement concerns.",
    "recommended_actions": [
        {
            "title": "Family engagement meeting",
            "description": "Schedule a supportive meeting with guardians within two weeks.",
            "priority": "high",
            "citations": [
                {
                    "document_name": "Family Intervention Guidelines",
                    "page": 2,
                    "source_file": "03_Family_Intervention_Guidelines.pdf",
                    "excerpt": "Collaborative family meetings reduce stigma.",
                }
            ],
        }
    ],
    "justification": "Retrieved guidance supports early family engagement.",
    "overall_citations": [],
    "insufficient_evidence": False,
}


@pytest.mark.django_db
class TestSchemas:
    def test_payload_requires_citations_or_insufficient(self):
        with pytest.raises(ValueError):
            RecommendationPayload(
                risk_assessment_summary="x",
                recommended_actions=[],
                justification="y",
                insufficient_evidence=False,
            )

    def test_valid_payload(self):
        payload = RecommendationPayload.model_validate(SAMPLE_LLM_JSON)
        assert payload.has_citations()


@pytest.mark.django_db
class TestRetrieval:
    def test_retrieve_returns_chunks(self, monkeypatch):
        from recommendations import rag_service

        monkeypatch.setattr(
            rag_service.embeddings,
            "embed_query",
            lambda _q: [0.1] * 8,
        )
        monkeypatch.setattr(
            rag_service.qdrant_service,
            "search_chunks",
            lambda **kwargs: [
                {
                    "document_name": "Absenteeism Response Protocol",
                    "source_file": "08_Absenteeism_Response_Protocol.pdf",
                    "page": 1,
                    "text": "Use supportive attendance follow-up steps.",
                    "score": 0.9,
                }
            ],
        )
        chunks = rag_service.retrieve_relevant_chunks("absenteeism support")
        assert chunks[0]["document_name"] == "Absenteeism Response Protocol"


@pytest.mark.django_db
class TestGeneration:
    def _case(self, teacher):
        return CaseService.create_case_from_intake(
            actor=teacher,
            pseudonym="STU-AI-001",
            age=15,
            governorate=Governorate.KASSERINE,
            school_name="School",
            attendance_rate=Decimal("58"),
            grade_trend="declining",
            missed_days_last_term=18,
            behavior_notes="withdrawn and often absent",
        )

    @patch("recommendations.recommendation_service.generate_recommendation")
    @patch("recommendations.recommendation_service.retrieve_relevant_chunks")
    def test_generate_creates_draft(self, mock_retrieve, mock_llm, teacher, counselor):
        case = self._case(teacher)
        mock_retrieve.return_value = [{"document_name": "Protocol", "page": 1, "text": "x", "source_file": "01.pdf"}]
        mock_llm.return_value = RecommendationPayload.model_validate(SAMPLE_LLM_JSON)

        record = generate_for_case(case=case, actor=counselor)
        assert record.status == InterventionRecommendation.Status.DRAFT
        assert record.source == InterventionRecommendation.Source.LLM
        assert record.payload["recommended_actions"][0]["title"] == "Family engagement meeting"

    @patch("recommendations.recommendation_service.generate_recommendation", side_effect=LLMServiceError("timeout"))
    @patch("recommendations.recommendation_service.retrieve_relevant_chunks")
    def test_fallback_when_llm_fails(self, mock_retrieve, _mock_llm, teacher, counselor):
        case = self._case(teacher)
        mock_retrieve.return_value = [
            {
                "document_name": "Absenteeism Response Protocol",
                "source_file": "08_Absenteeism_Response_Protocol.pdf",
                "page": 1,
                "text": "Supportive attendance follow-up.",
            }
        ]

        record = generate_for_case(case=case, actor=counselor)
        assert record.source == InterventionRecommendation.Source.FALLBACK
        assert record.payload["recommended_actions"]

    def test_teacher_cannot_generate(self, teacher):
        case = self._case(teacher)
        with pytest.raises(RecommendationPermissionError):
            generate_for_case(case=case, actor=teacher)

    def test_counselor_can_approve(self, teacher, counselor):
        case = self._case(teacher)
        payload = build_fallback_payload(case, [])
        record = InterventionRecommendation.objects.create(
            case=case,
            status=InterventionRecommendation.Status.DRAFT,
            source=InterventionRecommendation.Source.FALLBACK,
            payload=payload.model_dump(),
            generated_by=counselor,
        )
        approve_recommendation(recommendation=record, actor=counselor)
        record.refresh_from_db()
        assert record.status == InterventionRecommendation.Status.APPROVED
        assert case.interventions.exists()

    def test_teacher_cannot_approve(self, teacher, counselor):
        case = self._case(teacher)
        payload = build_fallback_payload(case, [])
        record = InterventionRecommendation.objects.create(
            case=case,
            status=InterventionRecommendation.Status.DRAFT,
            source=InterventionRecommendation.Source.FALLBACK,
            payload=payload.model_dump(),
            generated_by=counselor,
        )
        with pytest.raises(RecommendationPermissionError):
            approve_recommendation(recommendation=record, actor=teacher)


@pytest.mark.django_db
class TestViews:
    def test_generate_endpoint_counselor(self, teacher, counselor):
        case = CaseService.create_case_from_intake(
            actor=teacher,
            pseudonym="STU-AI-002",
            age=14,
            governorate=Governorate.KASSERINE,
            school_name="School",
            attendance_rate=Decimal("55"),
            grade_trend="declining",
            missed_days_last_term=20,
            behavior_notes="withdrawn",
        )
        client = Client()
        client.force_login(counselor)
        with patch("recommendations.views.generate_for_case") as mock_gen:
            mock_gen.return_value = InterventionRecommendation.objects.create(
                case=case,
                status=InterventionRecommendation.Status.DRAFT,
                source=InterventionRecommendation.Source.FALLBACK,
                payload=SAMPLE_LLM_JSON,
                generated_by=counselor,
            )
            response = client.post(
                reverse("recommendations:generate", args=[case.case_code]),
                HTTP_HX_REQUEST="true",
            )
        assert response.status_code == 200
        assert "panel-ai-recommendation" in response.content.decode()
