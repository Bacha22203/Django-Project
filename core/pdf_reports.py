"""Styled PDF reports — role-aware exports (Hope Bridge brand colors)."""

from __future__ import annotations

import io
from pathlib import Path

from django.conf import settings
from django.utils import timezone
from reportlab.graphics.charts.barcharts import HorizontalBarChart, VerticalBarChart
from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Flowable, Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from accounts.models import User
from cases.case_detail_helpers import build_case_detail_context
from cases.models import CaseStatus, YouthCase
from core.analytics_service import build_platform_insights
from core.constants import UserRole
from core.privacy import redact_identifier
from recommendations.schemas import RecommendationPayload

# Hope Bridge brand colors for PDF styling
HB_PRIMARY = colors.HexColor("#0d6b5c")
HB_PRIMARY_DARK = colors.HexColor("#094d43")
HB_ACCENT = colors.HexColor("#e8a317")
HB_DANGER = colors.HexColor("#b42318")
HB_MUTED = colors.HexColor("#5c726c")
HB_LIGHT = colors.HexColor("#e8f4f1")
HB_TEAL = colors.HexColor("#2a9d8f")
HB_WHITE = colors.white

LOGO_PATH = Path(settings.BASE_DIR) / "static" / "img" / "logo1.png"


def _logo_image(size: float = 1.55 * cm) -> Image | None:
    if not LOGO_PATH.is_file():
        return None
    return Image(str(LOGO_PATH), width=size, height=size)


# Text styles used across all PDF reports
def _styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "HBTitle",
            parent=base["Heading1"],
            fontSize=20,
            textColor=HB_WHITE,
            spaceAfter=4,
        ),
        "subtitle": ParagraphStyle(
            "HBSubtitle",
            parent=base["Normal"],
            fontSize=10,
            textColor=colors.HexColor("#d4ede8"),
        ),
        "h2": ParagraphStyle(
            "HBH2",
            parent=base["Heading2"],
            fontSize=13,
            textColor=HB_PRIMARY_DARK,
            spaceBefore=14,
            spaceAfter=8,
        ),
        "body": ParagraphStyle(
            "HBBody",
            parent=base["Normal"],
            fontSize=9.5,
            leading=13,
            textColor=colors.HexColor("#1a2e2a"),
        ),
        "muted": ParagraphStyle(
            "HBMuted",
            parent=base["Normal"],
            fontSize=8.5,
            textColor=HB_MUTED,
            leading=11,
        ),
        "disclaimer": ParagraphStyle(
            "HBDisclaimer",
            parent=base["Normal"],
            fontSize=8,
            textColor=HB_MUTED,
            leading=11,
            spaceBefore=12,
        ),
    }


def _header_block(title: str, subtitle: str, role_label: str) -> Table:
    text_rows = [
        [Paragraph(title, _styles()["title"])],
        [Paragraph(subtitle, _styles()["subtitle"])],
        [
            Paragraph(
                f"Generated for {role_label} · {timezone.now():%d %b %Y %H:%M}",
                _styles()["subtitle"],
            )
        ],
    ]
    text_table = Table(text_rows, colWidths=[14.2 * cm])
    text_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), HB_PRIMARY),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, 0), 0),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 0),
            ]
        )
    )

    logo = _logo_image()
    if logo:
        logo_wrap = Table([[logo]], colWidths=[2.1 * cm], rowHeights=[2.1 * cm])
        logo_wrap.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), HB_WHITE),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        header = Table([[logo_wrap, text_table]], colWidths=[2.4 * cm, 14.6 * cm])
    else:
        header = text_table

    header.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), HB_PRIMARY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (0, 0), 14),
                ("RIGHTPADDING", (-1, 0), (-1, -1), 16),
                ("TOPPADDING", (0, 0), (-1, -1), 14),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
            ]
        )
    )
    return header


def _kv_table(rows: list[tuple[str, str]], col_widths=None) -> Table:
    data = [[Paragraph(f"<b>{k}</b>", _styles()["body"]), Paragraph(str(v), _styles()["body"])] for k, v in rows]
    t = Table(data, colWidths=col_widths or [5.5 * cm, 11 * cm])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), HB_LIGHT),
                ("ROWBACKGROUNDS", (0, 0), (-1, -1), [HB_WHITE, HB_LIGHT]),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#d4e0dc")),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d4e0dc")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return t


def _data_table(headers: list[str], rows: list[list[str]]) -> Table:
    header_cells = [
        Paragraph(f"<b>{h}</b>", ParagraphStyle("th", fontSize=9, textColor=HB_WHITE))
        for h in headers
    ]
    body_rows = []
    for row in rows:
        body_rows.append([Paragraph(str(c), _styles()["body"]) for c in row])
    t = Table([header_cells] + body_rows, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HB_PRIMARY),
                ("TEXTCOLOR", (0, 0), (-1, 0), HB_WHITE),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [HB_WHITE, HB_LIGHT]),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#d4e0dc")),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d4e0dc")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return t


def _risk_badge(level: str) -> str:
    labels = {"high": "High concern", "medium": "Moderate concern", "low": "Low concern"}
    return labels.get(level, level)


def _disclaimer() -> Paragraph:
    return Paragraph(
        "<b>Decision support only.</b> Synthetic youth data for demonstration. "
        "Concern scores are early-warning indicators — not clinical diagnoses. "
        "A qualified counselor must confirm any intervention.",
        _styles()["disclaimer"],
    )


# Wrap vector charts so they fit in the PDF layout
class _ChartFlowable(Flowable):
    """Embed a ReportLab vector chart in platypus without renderPM."""

    def __init__(self, drawing: Drawing, width: float, height: float):
        self.drawing = drawing
        self.width = width
        self.height = height

    def wrap(self, availWidth, availHeight):
        return self.width, self.height

    def draw(self):
        self.drawing.drawOn(self.canv, 0, 0)


def _drawing_flowable(drawing: Drawing, width_cm: float = 16.5, height_cm: float = 7.5) -> _ChartFlowable:
    return _ChartFlowable(drawing, width_cm * cm, height_cm * cm)


def _chart_title(drawing: Drawing, title: str, x: float = 10, y: float = 200) -> None:
    drawing.add(
        String(
            x,
            y,
            title,
            fontSize=11,
            fillColor=HB_PRIMARY_DARK,
            fontName="Helvetica-Bold",
        )
    )


def _risk_pie_chart(risk_distribution: list[dict]) -> _ChartFlowable | None:
    counts = [item["count"] for item in risk_distribution]
    if not any(counts):
        return None

    drawing = Drawing(480, 230)
    _chart_title(drawing, "Concern level distribution")
    pie = Pie()
    pie.x = 155
    pie.y = 25
    pie.width = 150
    pie.height = 150
    pie.data = counts
    pie.labels = [f"{item['label']}\n{item['count']}" for item in risk_distribution]
    pie.slices.strokeWidth = 0.5
    pie.slices.strokeColor = colors.white
    for idx, item in enumerate(risk_distribution):
        pie.slices[idx].fillColor = colors.HexColor(item["color"])
    drawing.add(pie)
    return _drawing_flowable(drawing, 16.5, 7.5)


def _workflow_bar_chart(workflow_funnel: list[dict]) -> _ChartFlowable | None:
    counts = [item["count"] for item in workflow_funnel]
    if not any(counts):
        return None

    labels = [item["label"][:14] for item in workflow_funnel]
    drawing = Drawing(480, 250)
    _chart_title(drawing, "Case workflow funnel")
    chart = VerticalBarChart()
    chart.x = 55
    chart.y = 35
    chart.width = 380
    chart.height = 155
    chart.data = [counts]
    chart.categoryAxis.categoryNames = labels
    chart.categoryAxis.labels.angle = 25
    chart.categoryAxis.labels.fontSize = 8
    chart.valueAxis.valueMin = 0
    chart.bars[0].fillColor = HB_PRIMARY
    chart.bars[0].strokeColor = HB_PRIMARY_DARK
    chart.bars[0].strokeWidth = 0.5
    drawing.add(chart)
    return _drawing_flowable(drawing, 16.5, 8.2)


def _intake_timeline_chart(intake_timeline: list[dict]) -> _ChartFlowable | None:
    if not intake_timeline:
        return None

    labels = [item["month"] for item in intake_timeline[-10:]]
    counts = [item["count"] for item in intake_timeline[-10:]]
    if not any(counts):
        return None

    drawing = Drawing(480, 250)
    _chart_title(drawing, "New cases per month (last 12 months)")
    chart = VerticalBarChart()
    chart.x = 55
    chart.y = 35
    chart.width = 380
    chart.height = 155
    chart.data = [counts]
    chart.categoryAxis.categoryNames = labels
    chart.categoryAxis.labels.angle = 35
    chart.categoryAxis.labels.fontSize = 7
    chart.valueAxis.valueMin = 0
    chart.bars[0].fillColor = HB_ACCENT
    chart.bars[0].strokeColor = colors.HexColor("#c9870d")
    chart.bars[0].strokeWidth = 0.5
    drawing.add(chart)
    return _drawing_flowable(drawing, 16.5, 8.2)


def _governorate_bar_chart(governorate_breakdown: list[dict], top_n: int = 8) -> _ChartFlowable | None:
    rows = governorate_breakdown[:top_n]
    if not rows:
        return None

    labels = [row["label"][:18] for row in rows]
    totals = [row["total"] for row in rows]
    drawing = Drawing(480, 280)
    _chart_title(drawing, f"Top {len(rows)} regions by active cases")
    chart = HorizontalBarChart()
    chart.x = 120
    chart.y = 30
    chart.width = 320
    chart.height = 190
    chart.data = [totals]
    chart.categoryAxis.categoryNames = labels
    chart.categoryAxis.labels.fontSize = 8
    chart.valueAxis.valueMin = 0
    chart.bars[0].fillColor = HB_TEAL
    chart.bars[0].strokeColor = HB_PRIMARY_DARK
    chart.bars[0].strokeWidth = 0.5
    drawing.add(chart)
    return _drawing_flowable(drawing, 16.5, 9.2)


def _kpi_summary_strip(kpis: dict) -> Table:
    cells = [
        [
            Paragraph(f"<font size='16' color='#ffffff'><b>{kpis['total_cases']}</b></font>", _styles()["body"]),
            Paragraph(f"<font size='16' color='#ffffff'><b>{kpis['open_cases']}</b></font>", _styles()["body"]),
            Paragraph(f"<font size='16' color='#ffffff'><b>{kpis['high_risk_cases']}</b></font>", _styles()["body"]),
            Paragraph(f"<font size='16' color='#ffffff'><b>{kpis['completion_rate']}%</b></font>", _styles()["body"]),
        ],
        [
            Paragraph("<font color='#d4ede8'>Total cases</font>", _styles()["body"]),
            Paragraph("<font color='#d4ede8'>Open</font>", _styles()["body"]),
            Paragraph("<font color='#d4ede8'>High concern</font>", _styles()["body"]),
            Paragraph("<font color='#d4ede8'>Follow-through</font>", _styles()["body"]),
        ],
    ]
    t = Table(cells, colWidths=[4.1 * cm] * 4)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), HB_PRIMARY),
                ("BACKGROUND", (1, 0), (1, -1), colors.HexColor("#12836f")),
                ("BACKGROUND", (2, 0), (2, -1), HB_DANGER),
                ("BACKGROUND", (3, 0), (3, -1), HB_ACCENT),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.white),
            ]
        )
    )
    return t


def _build_doc(buffer: io.BytesIO, story: list) -> bytes:
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.2 * cm,
        bottomMargin=1.2 * cm,
    )
    doc.build(story)
    return buffer.getvalue()


def build_cases_list_pdf(*, user: User, cases: list[YouthCase], filter_note: str = "") -> bytes:
    """Filtered case list — scoped to the user's role."""
    # Header and table of matching cases
    role = user.get_role_display()
    scope = ""
    if user.is_teacher and user.governorate:
        scope = f" · {user.get_governorate_display()}"

    buffer = io.BytesIO()
    story = [
        _header_block(
            f"{settings.PLATFORM_NAME} — Case register",
            f"Matching cases report{scope}",
            role,
        ),
        Spacer(1, 12),
    ]
    if filter_note:
        story.append(Paragraph(filter_note, _styles()["muted"]))
        story.append(Spacer(1, 8))

    headers = ["Case code", "Student code", "Age", "Region", "Status", "Concern", "Score"]
    rows = []
    for case in cases:
        rows.append(
            [
                case.case_code,
                redact_identifier(case.pseudonym, user.role),
                str(case.age),
                case.get_governorate_display(),
                case.get_status_display(),
                _risk_badge(case.risk_level),
                f"{case.risk_score}/100",
            ]
        )
    if not rows:
        story.append(Paragraph("No cases match the current filters.", _styles()["body"]))
    else:
        story.append(_data_table(headers, rows))
        story.append(Spacer(1, 8))
        story.append(Paragraph(f"<b>Total:</b> {len(rows)} case(s)", _styles()["body"]))

    story.append(_disclaimer())
    return _build_doc(buffer, story)


def build_case_detail_pdf(*, user: User, case: YouthCase) -> bytes:
    """Single-case report — counselor sees full detail + AI draft; teacher sees school signals only."""
    # Role decides how much detail to include
    ctx = build_case_detail_context(case, user)
    is_full_detail = user.role in (UserRole.COUNSELOR, UserRole.PLATFORM_ADMIN)
    pseudonym = case.pseudonym if is_full_detail else redact_identifier(case.pseudonym, user.role)

    buffer = io.BytesIO()
    story = [
        _header_block(
            f"Case report — {case.case_code}",
            f"{case.get_governorate_display()} · {case.get_status_display()}",
            user.get_role_display(),
        ),
        Spacer(1, 12),
        _kv_table(
            [
                ("Student code", pseudonym),
                ("Age", str(case.age)),
                ("Governorate", case.get_governorate_display()),
                ("School", case.school_name or "—"),
                ("Concern level", f"{_risk_badge(case.risk_level)} ({case.risk_score}/100)"),
                ("Workflow status", case.get_status_display()),
            ]
        ),
    ]

    edu = ctx.get("education")
    if edu:
        story.append(Paragraph("School signals", _styles()["h2"]))
        story.append(
            _kv_table(
                [
                    ("Attendance", f"{edu.attendance_rate}%"),
                    ("Grade trend", edu.get_grade_trend_display()),
                    ("Days missed (last term)", str(edu.missed_days_last_term)),
                    ("Support visits", str(edu.support_sessions_count)),
                    ("Behavior notes", edu.behavior_notes or "—"),
                ]
            )
        )

    story.append(Paragraph("Risk assessment explanation", _styles()["h2"]))
    story.append(Paragraph(case.risk_explanation or "—", _styles()["body"]))

    # Counselors and admins get interventions, referrals, and AI drafts
    if is_full_detail:
        interventions = list(ctx.get("interventions") or [])
        if interventions:
            story.append(Paragraph("Planned support", _styles()["h2"]))
            for item in interventions:
                story.append(
                    Paragraph(
                        f"<b>#{item.priority_order} — {item.title}</b><br/>{item.explanation}",
                        _styles()["body"],
                    )
                )
                story.append(Spacer(1, 6))

        referrals = list(ctx.get("referrals") or [])
        if referrals:
            story.append(Paragraph("Cross-sector referrals", _styles()["h2"]))
            ref_rows = [
                [r.get_to_sector_display(), r.get_status_display(), r.reason[:80]]
                for r in referrals
            ]
            story.append(_data_table(["Sector", "Status", "Reason"], ref_rows))

        appointments = list(ctx.get("appointments") or [])
        if appointments:
            story.append(Paragraph("Follow-up sessions", _styles()["h2"]))
            appt_rows = [
                [
                    appt.scheduled_at.strftime("%d %b %Y %H:%M"),
                    appt.get_status_display(),
                    "Reminder sent" if appt.reminder_sent else "—",
                ]
                for appt in appointments
            ]
            story.append(_data_table(["Scheduled", "Status", "Reminder"], appt_rows))

        ai_rec = ctx.get("ai_recommendation")
        ai_payload = ctx.get("ai_payload")
        if ai_rec and ai_payload:
            story.append(Paragraph("Support plan assistant (draft)", _styles()["h2"]))
            story.append(
                _kv_table(
                    [
                        ("Source", ai_rec.counselor_source_label()),
                        ("Status", ai_rec.get_status_display()),
                        ("Generated", ai_rec.created_at.strftime("%d %b %Y %H:%M")),
                    ]
                )
            )
            if isinstance(ai_payload, RecommendationPayload):
                if ai_payload.insufficient_evidence:
                    story.append(Paragraph(ai_payload.risk_assessment_summary, _styles()["body"]))
                else:
                    story.append(Paragraph("<b>Risk summary</b>", _styles()["body"]))
                    story.append(Paragraph(ai_payload.risk_assessment_summary, _styles()["body"]))
                    story.append(Spacer(1, 6))
                    story.append(Paragraph("<b>Recommended actions</b>", _styles()["body"]))
                    for action in ai_payload.recommended_actions:
                        story.append(
                            Paragraph(
                                f"• <b>{action.title}</b> ({action.priority} priority)<br/>{action.description}",
                                _styles()["body"],
                            )
                        )
                        story.append(Spacer(1, 4))
                    story.append(Paragraph("<b>Justification</b>", _styles()["body"]))
                    story.append(Paragraph(ai_payload.justification, _styles()["body"]))

        events = list(case.events.select_related("actor").order_by("-created_at")[:15])
        if events:
            story.append(Paragraph("Recent activity", _styles()["h2"]))
            ev_rows = [
                [
                    ev.created_at.strftime("%d %b %Y"),
                    ev.get_event_type_display(),
                    (ev.actor.email if ev.actor else "System")[:28],
                ]
                for ev in events
            ]
            story.append(_data_table(["Date", "Event", "By"], ev_rows))

    story.append(_disclaimer())
    return _build_doc(buffer, story)


def build_platform_report_pdf(*, user: User) -> bytes:
    """National operations summary — platform admin only."""
    # Pull live stats and build charts plus tables
    insights = build_platform_insights()
    kpis = insights["kpis"]
    staff = insights["staff"]
    health = insights["health_stats"]
    ai_stats = insights["ai_stats"]

    buffer = io.BytesIO()
    story = [
        _header_block(
            f"{settings.PLATFORM_NAME} — Platform operations report",
            "National youth support overview (live database)",
            user.get_role_display(),
        ),
        Spacer(1, 14),
        _kpi_summary_strip(kpis),
        Spacer(1, 16),
        Paragraph("Key indicators", _styles()["h2"]),
        _kv_table(
            [
                ("Total cases", str(kpis["total_cases"])),
                ("Open cases", str(kpis["open_cases"])),
                ("High concern", f"{kpis['high_risk_cases']} ({kpis['high_risk_pct']}%)"),
                ("Follow-through rate", f"{kpis['completion_rate']}%"),
                ("New (30 days)", str(kpis["new_last_30_days"])),
                ("Avg attendance", f"{kpis['avg_attendance']}%"),
                ("Declining grades", f"{kpis['declining_grades_pct']}%"),
            ]
        ),
    ]

    risk_chart = _risk_pie_chart(insights["risk_distribution"])
    if risk_chart:
        story.append(Spacer(1, 10))
        story.append(risk_chart)

    funnel_chart = _workflow_bar_chart(insights["workflow_funnel"])
    if funnel_chart:
        story.append(Spacer(1, 10))
        story.append(funnel_chart)

    intake_chart = _intake_timeline_chart(insights["intake_timeline"])
    if intake_chart:
        story.append(Spacer(1, 10))
        story.append(intake_chart)

    gov_chart = _governorate_bar_chart(insights["governorate_breakdown"])
    if gov_chart:
        story.append(Spacer(1, 10))
        story.append(gov_chart)

    story.extend(
        [
            Paragraph("Staff on platform", _styles()["h2"]),
            _data_table(
                ["Role", "Active accounts"],
                [
                    ["Teachers", str(staff["teachers"])],
                    ["Counselors", str(staff["counselors"])],
                    ["Platform admins", str(staff["admins"])],
                ],
            ),
            Paragraph("Health & referrals", _styles()["h2"]),
            _kv_table(
                [
                    ("Missed follow-ups", str(health["missed_sessions"])),
                    ("Upcoming sessions", str(health["upcoming"])),
                    ("Pending referrals", str(health["pending_referrals"])),
                ]
            ),
            Paragraph("AI support plans", _styles()["h2"]),
            _kv_table(
                [
                    ("Total drafts", str(ai_stats["total"])),
                    ("Approved", str(ai_stats["approved"])),
                    ("Rejected", str(ai_stats["rejected"])),
                    ("Pending review", str(ai_stats["draft"])),
                    ("Approval rate", f"{ai_stats['approval_rate']}%"),
                ]
            ),
            Paragraph("Regions with active cases", _styles()["h2"]),
        ]
    )
    gov_rows = [
        [
            g["label"],
            str(g["total"]),
            str(g["high_risk"]),
            f"{g['share_pct']}%",
        ]
        for g in insights["governorate_breakdown"][:12]
    ]
    if gov_rows:
        story.append(_data_table(["Governorate", "Cases", "High concern", "Share"], gov_rows))

    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            f"Report generated from database at {insights['generated_at'][:19].replace('T', ' ')} UTC.",
            _styles()["muted"],
        )
    )
    story.append(_disclaimer())
    return _build_doc(buffer, story)
