from fastapi import APIRouter

from app.core.config import PLAN_META, VALID_PLANS

router = APIRouter()


@router.get("/public/plans")
def public_plans():
    return {"plans": [{"name": p, **PLAN_META[p]} for p in sorted(VALID_PLANS)]}
