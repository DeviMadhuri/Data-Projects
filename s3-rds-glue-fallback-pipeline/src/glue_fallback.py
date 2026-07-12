"""
Fallback path used when the RDS load fails: write the data as Parquet to a
fallback S3 prefix, then register (or update) a table for it in the AWS Glue
Data Catalog so it stays queryable through Athena.
"""
import logging
import io

import boto3
import pandas as pd

logger = logging.getLogger(__name__)

# Minimal pandas dtype -> Glue/Athena type mapping
_TYPE_MAP = {
    "int64": "bigint",
    "float64": "double",
    "bool": "boolean",
    "datetime64[ns]": "timestamp",
    "object": "string",
}


def _glue_columns(df: pd.DataFrame):
    return [
        {"Name": col, "Type": _TYPE_MAP.get(str(dtype), "string")}
        for col, dtype in df.dtypes.items()
    ]


def write_parquet_to_s3(df: pd.DataFrame, bucket: str, fallback_prefix: str, filename: str, region: str) -> str:
    buffer = io.BytesIO()
    df.to_parquet(buffer, index=False, engine="pyarrow")
    buffer.seek(0)

    key = f"{fallback_prefix.rstrip('/')}/{filename}"
    s3 = boto3.client("s3", region_name=region)
    s3.put_object(Bucket=bucket, Key=key, Body=buffer.getvalue())
    logger.warning("Fallback: wrote %d rows to s3://%s/%s", len(df), bucket, key)
    return key


def register_glue_table(
    df: pd.DataFrame,
    bucket: str,
    fallback_prefix: str,
    database: str,
    table: str,
    region: str,
) -> None:
    """
    Create the Glue table if it doesn't exist, otherwise update its schema/
    location. This keeps the fallback data queryable via Athena even though
    it never made it into RDS.
    """
    glue = boto3.client("glue", region_name=region)
    location = f"s3://{bucket}/{fallback_prefix.rstrip('/')}/"

    table_input = {
        "Name": table,
        "StorageDescriptor": {
            "Columns": _glue_columns(df),
            "Location": location,
            "InputFormat": "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat",
            "OutputFormat": "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat",
            "SerdeInfo": {
                "SerializationLibrary": "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe"
            },
        },
        "TableType": "EXTERNAL_TABLE",
    }

    try:
        glue.get_table(DatabaseName=database, Name=table)
        glue.update_table(DatabaseName=database, TableInput=table_input)
        logger.info("Updated existing Glue table '%s.%s'", database, table)
    except glue.exceptions.EntityNotFoundException:
        glue.create_table(DatabaseName=database, TableInput=table_input)
        logger.info("Created new Glue table '%s.%s'", database, table)


def run_fallback(
    df: pd.DataFrame,
    bucket: str,
    fallback_prefix: str,
    database: str,
    table: str,
    filename: str,
    region: str,
) -> None:
    write_parquet_to_s3(df, bucket, fallback_prefix, filename, region)
    register_glue_table(df, bucket, fallback_prefix, database, table, region)
