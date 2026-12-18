from portal.models import AuditEvent


def record_event(action, entity, actor=None, detail=None):
    return AuditEvent.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action,
        entity_type=entity.__class__.__name__,
        entity_id=str(entity.pk),
        detail=detail or {},
    )

