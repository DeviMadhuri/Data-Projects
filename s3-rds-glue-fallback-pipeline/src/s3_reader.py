"""
Reads a CSV object from S3 into a pandas DataFrame.
"""
import logging
import io

import boto3
import pandas as pd

logger = logging.getLogger(__name__)


def read_csv_from_s3(bucket: str, key: str, region: str) -> pd.DataFrame:
    """
    Download a CSV object from S3 and load it into a DataFrame.
    """
    logger.info("Reading s3://%s/%s", bucket, key)
    s3 = boto3.client("s3", region_name=region)
    obj = s3.get_object(Bucket=bucket, Key=key)
    body = obj["Body"].read()
    df = pd.read_csv(io.BytesIO(body))
    logger.info("Loaded %d rows, %d columns from %s", len(df), len(df.columns), key)
    return df
