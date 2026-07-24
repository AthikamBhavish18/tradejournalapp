from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/trade_journal"
    environment: str = "local"

    # PRD §8 — in deployment, credentials come from the RDS-generated
    # Secrets Manager secret. db_user/db_password are populated from it via
    # a CloudFormation dynamic reference (resolved server-side at deploy
    # time, never written to the CDK-synthesized template as plaintext) —
    # infra/stacks/compute_stack.py's `secret_value_from_json(...)`. That
    # avoids the Lambda needing a network path to Secrets Manager's API on
    # every cold start, which this VPC (no NAT Gateway by default) doesn't
    # have. database_secret_arn is kept as a fallback for anyone who *does*
    # give the Lambda that network path and prefers fetching fresh.
    database_secret_arn: str | None = None
    db_host: str | None = None
    db_port: int = 5432
    db_name: str = "trade_journal"
    db_user: str | None = None
    db_password: str | None = None

    # PRD §8 — S3 for screenshots via presigned URLs. Locally this points at
    # the MinIO container in docker-compose.yml; in deployment it points at
    # the real bucket (s3_endpoint_url unset, so boto3 uses AWS's endpoint).
    aws_region: str = "us-east-1"
    s3_bucket_screenshots: str = "trade-journal-screenshots-dev"
    s3_endpoint_url: str | None = "http://localhost:9000"
    s3_access_key_id: str = "minioadmin"
    s3_secret_access_key: str = "minioadmin"

    # PRD §8 — Cognito JWT verification. Off by default so local dev and
    # tests never need real AWS credentials; the deployed Lambda sets
    # auth_enabled=true alongside the pool/client IDs.
    auth_enabled: bool = False
    cognito_user_pool_id: str | None = None
    cognito_app_client_id: str | None = None
    cognito_region: str = "us-east-1"


settings = Settings()
