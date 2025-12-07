from __future__ import annotations

from app.core.enums import SenderType
from app.db.session import SessionLocal
from app.models.sender_profile import SenderProfile
from app.models.tenant import Tenant


def main() -> None:
    db = SessionLocal()

    # 1) Check if a tenant already exists
    tenant = db.query(Tenant).first()
    if tenant:
        print("Tenant already exists:", tenant.id)
        db.close()
        return

    # 2) Create tenant
    tenant = Tenant(name="Default Tenant")
    db.add(tenant)
    db.commit()
    db.refresh(tenant)

    print("Created tenant:", tenant.id)

    # 3) Determine sender type safely
    # - Jaribu kupata SenderType.WHATSAPP_CLOUD kama ipo
    # - Kama haipo, tumia member ya kwanza ya SenderType kama default
    sender_type = getattr(SenderType, "WHATSAPP_CLOUD", list(SenderType)[0])

    # 4) OPTIONAL: Create sender profile if none exists
    sender = SenderProfile(
        tenant_id=tenant.id,
        type=sender_type,
        waba_id="dummy_waba_id",
        phone_number_id="dummy_phone_id",
        display_phone_number="+255000000000",
        display_name="Dev Sender",
        access_token="dummy_token",
        is_active=True,
        is_default_for_tenant=True,
    )
    db.add(sender)
    db.commit()
    db.refresh(sender)

    print("Created sender profile:", sender.id)

    # 5) Bind default sender to tenant
    tenant.default_sender_profile_id = sender.id
    db.commit()

    print("Tenant default sender set.")

    db.close()


if __name__ == "__main__":
    main()
