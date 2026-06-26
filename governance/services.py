"""Audit logging service (Track B — auditability)."""

from governance.models import AuditLog


# Write audit log rows from anywhere in the app
class AuditService:
    @staticmethod
    def log(
        *,
        actor=None,
        action: str,
        target_type: str = "",
        target_id: str = "",
        result: str,
        reason: str = "",
        detail: dict | None = None,
        correlation_id: str | None = None,
        ip_address: str | None = None,
    ) -> AuditLog:
        return AuditLog.objects.create(
            actor=actor,
            actor_role=getattr(actor, "role", "") if actor else "",
            actor_email=getattr(actor, "email", "") if actor else "",
            action=action,
            target_type=target_type,
            target_id=target_id,
            result=result,
            reason=reason,
            detail=detail or {},
            correlation_id=correlation_id or "",
            ip_address=ip_address,
        )
