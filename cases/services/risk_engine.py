"""Explainable rule-based risk scoring (Track E foundation — no black box)."""



from dataclasses import dataclass

from decimal import Decimal



from cases.models import RiskLevel, RiskPolicy





# Output of a risk check: score, level, and plain-English reasons

@dataclass

class RiskResult:

    score: int

    level: str

    explanation: str

    factors: list[str]





def assess_education_risk(

    *,

    attendance_rate: Decimal,

    grade_trend: str,

    missed_days_last_term: int,

    behavior_notes: str,

    policy: RiskPolicy | None = None,

) -> RiskResult:

    """

    Compute disengagement risk score from education indicators.

    Each factor is documented for counselor review.

    """

    policy = policy or RiskPolicy(medium_threshold=50, high_threshold=70)

    score = 0

    factors: list[str] = []



    # Points for low attendance

    attendance = float(attendance_rate)

    if attendance < 70:

        score += 30

        factors.append(f"Attendance rate ({attendance:.1f}%) is below 70% threshold.")

    elif attendance < 85:

        score += 15

        factors.append(f"Attendance rate ({attendance:.1f}%) shows mild concern (below 85%).")



    # Points for falling grades

    if grade_trend == "declining":

        score += 25

        factors.append("Grade trend is declining over recent terms.")

    elif grade_trend == "stable" and attendance < 80:

        score += 10

        factors.append("Grades stable but attendance suggests disengagement risk.")



    # Points for many missed days

    if missed_days_last_term > 15:

        score += 25

        factors.append(f"Missed {missed_days_last_term} days last term (>15 day threshold).")

    elif missed_days_last_term > 8:

        score += 15

        factors.append(f"Missed {missed_days_last_term} days last term (above 8 days).")



    # Points for worrying words in behavior notes

    stress_keywords = ("withdrawn", "conflict", "absent", "disengaged", "truant")

    notes_lower = (behavior_notes or "").lower()

    if any(kw in notes_lower for kw in stress_keywords):

        score += 15

        factors.append("Behavior notes mention engagement concern indicators.")



    score = min(score, 100)



    # Map total score to low, medium, or high using policy thresholds

    if score >= policy.high_threshold:

        level = RiskLevel.HIGH

    elif score >= policy.medium_threshold:

        level = RiskLevel.MEDIUM

    else:

        level = RiskLevel.LOW



    if not factors:

        factors.append("No elevated indicators detected at current thresholds.")



    explanation = (

        f"Disengagement risk score: {score}/100 ({level.label}). "

        + " ".join(factors)

    )



    return RiskResult(score=score, level=level, explanation=explanation, factors=factors)

