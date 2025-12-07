from __future__ import annotations

from app.core.enums import SenderType
from app.models.sender_profile import SenderProfile


def get_or_create_default_sender(db, tenant):
    """
    Pata SenderProfile default kwa tenant husika.
    Kama haipo, tengeneza moja ya dev (WHATSAPP_CLOUD-like) on the fly.

    Hii inarahisisha dev/testing bila ku-run seed scripts mara kwa mara.
    """
    sender = (
        db.query(SenderProfile)
        .filter(
            SenderProfile.tenant_id == tenant.id,
            SenderProfile.is_default_for_tenant.is_(True),
            SenderProfile.is_active.is_(True),
        )
        .first()
    )

    if sender:
        return sender

    # Chukua member ya kwanza ya SenderType kama default (dev mode)
    sender_type = list(SenderType)[0]

    # Create dev auto-sender
    sender = SenderProfile(
        tenant_id=tenant.id,
        type=sender_type,
        waba_id="dev_waba",
        phone_number_id="dev_phone",
        display_phone_number="+255710000000",
        display_name="Dev Sender",
        access_token="dev_token",
        is_active=True,
        is_default_for_tenant=True,
    )

    db.add(sender)
    db.commit()
    db.refresh(sender)

    tenant.default_sender_profile_id = sender.id
    db.commit()

    return sender
