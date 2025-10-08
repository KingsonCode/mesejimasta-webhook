# config_whatsapp.py
from __future__ import annotations

import os

# ---- Webhook verify token (kwa GET handshake) ----
VERIFY_TOKEN = os.getenv("WA_VERIFY_TOKEN", "mesejimasta-verify")

# ---- WhatsApp Cloud API creds ----
WA_TOKEN = os.getenv("WA_TOKEN") or os.getenv("WHATSAPP_TOKEN")
WA_PHONE_ID = os.getenv("WA_PHONE_ID") or os.getenv("WHATSAPP_PHONE_ID")
WABA_ID = os.getenv("WABA_ID") or os.getenv("WHATSAPP_BUSINESS_ID")

# ---- Guards (fail fast kwenye boot kama hakuna muhimu) ----
if not WA_TOKEN:
    raise RuntimeError("WhatsApp token env missing (WA_TOKEN/WHATSAPP_TOKEN)")
if not WA_PHONE_ID:
    raise RuntimeError("WhatsApp phone id missing (WA_PHONE_ID/WHATSAPP_PHONE_ID)")
# WABA_ID si lazima kwa kutuma ujumbe, hivyo hatusimamishi app kama haipo.
