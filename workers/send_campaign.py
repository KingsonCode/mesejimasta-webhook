# mesejimasta_site/webhook/workers/send_campaign.py
from __future__ import annotations

import os
import time

from sqlalchemy import text

from app.db.session import SessionLocal

from ..providers import ProviderSendError, send_message  # <- tumia relative import

BATCH = 100
SLEEP_BETWEEN = float(os.getenv("SEND_THROTTLE_SECONDS", "0.25"))


def run(campaign_id: str) -> None:
    session = SessionLocal()
    try:
        # mark campaign sending
        session.execute(
            text("UPDATE campaigns SET status='sending' WHERE id=:cid"),
            {"cid": campaign_id},
        )
        session.commit()

        while True:
            # pick a batch
            rows = (
                session.execute(
                    text(
                        """
                        UPDATE campaign_items SET status='sending'
                        WHERE id IN (
                            SELECT id FROM campaign_items
                            WHERE campaign_id=:cid AND status='queued'
                            ORDER BY id ASC
                            LIMIT :lim
                        )
                        RETURNING id, phone, payload
                        """
                    ),
                    {"cid": campaign_id, "lim": BATCH},
                )
                .mappings()
                .all()
            )
            session.commit()

            if not rows:
                break

            for r in rows:
                try:
                    msg = render_message(r["payload"])
                    provider_id = send_message(r["phone"], msg)
                except (ProviderSendError, ValueError, TimeoutError) as e:
                    session.execute(
                        text(
                            """
                            UPDATE campaign_items
                            SET status='failed',
                                error_code='SEND_ERR',
                                error_message=:msg,
                                attempts=attempts+1
                            WHERE id=:id
                            """
                        ),
                        {"id": r["id"], "msg": str(e)[:500]},
                    )
                else:
                    session.execute(
                        text(
                            """
                            UPDATE campaign_items
                            SET status='sent',
                                provider_message_id=:pmid,
                                sent_at=now()
                            WHERE id=:id
                            """
                        ),
                        {"id": r["id"], "pmid": provider_id},
                    )
                finally:
                    session.commit()
                    time.sleep(SLEEP_BETWEEN)

        # finalize status
        left = session.execute(
            text(
                """
                SELECT COUNT(*) FROM campaign_items
                WHERE campaign_id=:cid AND status IN ('queued','sending')
                """
            ),
            {"cid": campaign_id},
        ).scalar_one()
        final = "completed" if left == 0 else "paused"
        session.execute(
            text("UPDATE campaigns SET status=:st WHERE id=:cid"),
            {"st": final, "cid": campaign_id},
        )
        session.commit()
    finally:
        session.close()


def render_message(payload: dict) -> str:
    # very simple: use 'message' field if exists; later add template engine (Jinja2)
    return payload.get("message") or payload.get("Message") or payload.get("msg") or ""
