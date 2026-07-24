import json
from collections.abc import Generator
from urllib.parse import quote_plus

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    pass


def resolve_database_url() -> str:
    """PRD §8: the deployed Lambda gets RDS's auto-generated Secrets Manager
    credentials resolved into `db_user`/`db_password` at CloudFormation
    deploy time (a dynamic reference, never a plaintext value in the
    synthesized template) — see compute_stack.py. That's preferred over
    fetching the secret over the network at cold start, which would need a
    NAT Gateway or a Secrets Manager VPC endpoint this VPC doesn't have by
    default. `database_secret_arn` is a fallback for a deployment that does
    have that network path and prefers a fresh runtime fetch instead."""
    if settings.db_user and settings.db_password:
        user = quote_plus(settings.db_user)
        password = quote_plus(settings.db_password)
        return f"postgresql+psycopg://{user}:{password}@{settings.db_host}:{settings.db_port}/{settings.db_name}"

    if not settings.database_secret_arn:
        return settings.database_url

    import boto3  # imported lazily: only needed in the deployed fallback path

    client = boto3.client("secretsmanager", region_name=settings.aws_region)
    secret = json.loads(client.get_secret_value(SecretId=settings.database_secret_arn)["SecretString"])
    user = quote_plus(secret["username"])
    password = quote_plus(secret["password"])
    return f"postgresql+psycopg://{user}:{password}@{settings.db_host}:{settings.db_port}/{settings.db_name}"


engine = create_engine(resolve_database_url(), pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
