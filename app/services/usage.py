def check_and_decrement_quota(lic, messages_to_send: int) -> bool:
    # Unlimited if None
    if getattr(lic, "quota_remaining", None) is None:
        return True
    remain = int(lic.quota_remaining or 0)
    if messages_to_send > remain:
        return False
    lic.quota_remaining = remain - messages_to_send
    return True
