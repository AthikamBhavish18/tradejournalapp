from fastapi import APIRouter, Depends

from app.api.v1 import (
    account_health,
    accounts,
    analytics,
    attachments,
    executions,
    imports,
    instruments,
    playbooks,
    stats,
    tags,
    trades,
)
from app.core.auth import get_current_user_id

# PRD §8 — a no-op when settings.auth_enabled is False (local dev, tests);
# requires a verified Cognito bearer token on every /api/v1/* route once
# deployed. See app/core/auth.py.
router = APIRouter(prefix="/api/v1", dependencies=[Depends(get_current_user_id)])
router.include_router(accounts.router)
router.include_router(instruments.router)
router.include_router(tags.router)
router.include_router(executions.router)
router.include_router(trades.router)
router.include_router(stats.router)
router.include_router(imports.router)
router.include_router(analytics.router)
router.include_router(playbooks.router)
router.include_router(account_health.router)
router.include_router(attachments.router)
