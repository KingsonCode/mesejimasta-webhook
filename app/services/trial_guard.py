from __future__ import annotations
import os

def ensure_trial_remaining_or_403(
    *,
    user_id: str,
    device_id: str | None,
    plan: str,
) -> None:
    """
    Dev-friendly gate. If MM_TRIAL_BYPASS=1, allow sends unconditionally.
    Otherwise, plug in your real counter logic (trials/send_logs).

    When you implement the real check, you can do a local import:
        from fastapi import HTTPException
        if remaining <= 0:
            raise HTTPException(status_code=402, detail="Trial quota exhausted")
    """
    if os.getenv("MM_TRIAL_BYPASS") == "1":
        return  # dev bypass

    # TODO: Implement real counter check here (DB or logs aggregation).
    # remaining = get_remaining_quota(user_id=user_id, device_id=device_id, plan=plan)
    # if remaining <= 0:
    #     from fastapi import HTTPException
    #     raise HTTPException(status_code=402, detail="Trial quota exhausted")
    return
