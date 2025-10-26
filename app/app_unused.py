# app/app.py
from __future__ import annotations

from fastapi import FastAPI  # ✅ muhimu: ndiyo iliyokosekana

from app.routes.admin import router as admin_router
from app.routes.campaigns import router as campaigns_router
from app.routes.license import router as license_router
from app.routes.public import router as public_router

app = FastAPI(title="MesejiMasta Webhook")

# (ukihitaji middlewares zako, weka hapa)

app.include_router(public_router)
app.include_router(license_router)
app.include_router(campaigns_router)
app.include_router(admin_router)  # ✅ mpya
