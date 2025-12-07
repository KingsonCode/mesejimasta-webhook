from fastapi import FastAPI

from app.api.routes import campaigns, messages  # ← Hapa ndio muhimu

app = FastAPI()

app.include_router(messages.router)
app.include_router(campaigns.router)
