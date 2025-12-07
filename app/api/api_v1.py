# mesejimasta_site/webhook/app/api/api_v1.py
from fastapi import APIRouter

from app.api.routes import campaigns, messages

api_router = APIRouter()

api_router.include_router(messages.router)
api_router.include_router(campaigns.router)
