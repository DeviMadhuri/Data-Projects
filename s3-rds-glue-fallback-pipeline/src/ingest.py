"""
Entrypoint: reads a CSV from S3, tries to load it into RDS, and falls back
to Parquet + Glue Data Catalog registration if the RDS load fails.

Usage:
    python -m src.ingest --file raw/sample_orders.csv
"""
import argparse
import logging
import sys

from src.config import get_settings
from src.s3_reader import read_csv_from_s3
from src.db_loader import load_to_rds
from src.glue_fallback import run_fallback

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("ingest")


def parse_args():
    parser = argparse.ArgumentParser(description="S3 -> RDS ingestion with Glue fallback")
    parser.add_argument("--file", required=True, help="S3 key of the CSV file to ingest, e.g. raw/orders.csv")
    return parser.parse_args()


def main():
    args = parse_args()
    settings = get_settings()

    df = read_csv_from_s3(bucket=settings.s3_bucket, key=args.file, region=settings.aws_region)

    try:
        load_to_rds(
            df,
            host=settings.rds_host,
            port=settings.rds_port,
            db=settings.rds_db,
            user=settings.rds_user,
            password=settings.rds_password,
            table=settings.rds_table,
            max_retries=settings.db_max_retries,
            retry_wait_seconds=settings.db_retry_wait_seconds,
        )
        logger.info("Ingestion complete via RDS.")
    except Exception as exc:
        logger.error("RDS load failed after retries (%s). Falling back to Glue Data Catalog.", exc)
        filename = args.file.split("/")[-1].replace(".csv", ".parquet")
        run_fallback(
            df,
            bucket=settings.s3_bucket,
            fallback_prefix=settings.s3_fallback_prefix,
            database=settings.glue_database,
            table=settings.glue_table,
            filename=filename,
            region=settings.aws_region,
        )
        logger.info("Ingestion complete via Glue fallback path.")


if __name__ == "__main__":
    sys.exit(main())
