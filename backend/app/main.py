from pathlib import Path
from typing import Any

from fastapi import FastAPI
from mangum import Mangum

from app.api.v1 import router as v1_router

app = FastAPI(title="Trade Journal API", version="0.1.0")
app.include_router(v1_router)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


def _run_migrations() -> dict[str, str]:
    """PRD §8: RDS sits in a private-isolated subnet with no NAT/bastion —
    the Lambda itself is the only thing with a network path to it. Runs
    `alembic upgrade head` in-process against that same connection."""
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(cfg, "head")
    return {"status": "migrated"}


_asgi_handler = Mangum(app)


def handler(event: dict[str, Any], context: Any) -> Any:
    """PRD §8 — Lambda container image via Mangum; unused locally (uvicorn
    runs `app` directly). A direct `aws lambda invoke` with
    `{"_admin": "migrate"}` runs migrations instead of routing through
    Mangum — IAM-gated (needs lambda:InvokeFunction), never reachable via
    the public Function URL, which only ever delivers API-Gateway/
    Function-URL-shaped event dicts and will never match this marker."""
    if isinstance(event, dict) and event.get("_admin") == "migrate":
        return _run_migrations()
    return _asgi_handler(event, context)
