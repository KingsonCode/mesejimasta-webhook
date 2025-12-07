# mesejimasta_site/webhook/app/initial_data.py
from __future__ import annotations

import os

from sqlalchemy.orm import Session

from app.core.enums import SenderType
from app.models.sender_profile import SenderProfile


def create_shared_sender_profile(db: Session) -> None:
    phone_number_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID")
    access_token = os.getenv("WHATSAPP_CLOUD_TOKEN")
    display_phone_number = os.getenv("WHATSAPP_DISPLAY_PHONE_NUMBER", "")

    if not phone_number_id or not access_token or not display_phone_number:
        # Log instead of raising – you might seed dev DB without secrets.
        print("Shared SenderProfile not created – missing env vars.")
        return

    existing = (
        db.query(SenderProfile)
        .filter(
            SenderProfile.type == SenderType.SHARED,
            SenderProfile.phone_number_id == phone_number_id,
        )
        .first()
    )
    if existing:
        return

    sp = SenderProfile(
        type=SenderType.SHARED,
        tenant_id=None,
        waba_id=os.getenv("WHATSAPP_WABA_ID"),
        phone_number_id=phone_number_id,
        display_phone_number=display_phone_number,
        display_name=os.getenv("WHATSAPP_BUSINESS_NAME", "MesejiMasta"),
        access_token=access_token,
        is_active=True,
        is_default_for_tenant=False,
    )
    db.add(sp)
    db.commit()
