"""
Centralized configuration, loaded from environment variables (.env locally,
real env vars in Docker/ECS/etc).
"""
import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


def _get(name: str, default: str | None = None, required: bool = False) -> str:
    value = os.getenv(name, default)
    if required and not value:
        raise EnvironmentError(f"Missing required environment variable: {name}")
    return value


@dataclass(frozen=True)
class Settings:
    aws_region: str
    s3_bucket: str
    s3_raw_prefix: str
    s3_fallback_prefix: str

    glue_database: str
    glue_table: str

    rds_host: str
    rds_port: int
    rds_db: str
    rds_user: str
    rds_password: str
    rds_table: str

    db_max_retries: int
    db_retry_wait_seconds: int


def get_settings() -> Settings:
    return Settings(
        aws_region=_get("AWS_REGION", "us-east-1"),
        s3_bucket=_get("S3_BUCKET", required=True),
        s3_raw_prefix=_get("S3_RAW_PREFIX", "raw/"),
        s3_fallback_prefix=_get("S3_FALLBACK_PREFIX", "fallback/"),
        glue_database=_get("GLUE_DATABASE", required=True),
        glue_table=_get("GLUE_TABLE", required=True),
        rds_host=_get("RDS_HOST", required=True),
        rds_port=int(_get("RDS_PORT", "5432")),
        rds_db=_get("RDS_DB", required=True),
        rds_user=_get("RDS_USER", required=True),
        rds_password=_get("RDS_PASSWORD", required=True),
        rds_table=_get("RDS_TABLE", required=True),
        db_max_retries=int(_get("DB_MAX_RETRIES", "3")),
        db_retry_wait_seconds=int(_get("DB_RETRY_WAIT_SECONDS", "2")),
    )
