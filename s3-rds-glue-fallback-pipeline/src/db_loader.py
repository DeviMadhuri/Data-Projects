"""
Loads a DataFrame into a Postgres RDS table via SQLAlchemy.
Retries a few times (transient network blips) before the caller treats it
as a hard failure and triggers the Glue fallback.
"""
import logging

import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_exception_type

logger = logging.getLogger(__name__)


def _build_engine(host: str, port: int, db: str, user: str, password: str):
    url = f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{db}"
    # connect_timeout keeps a dead/unreachable RDS instance from hanging forever
    return create_engine(url, connect_args={"connect_timeout": 5})


def load_to_rds(
    df: pd.DataFrame,
    host: str,
    port: int,
    db: str,
    user: str,
    password: str,
    table: str,
    max_retries: int = 3,
    retry_wait_seconds: int = 2,
) -> None:
    """
    Attempt to load the DataFrame into RDS. Raises the underlying exception
    on final failure so the caller can trigger the fallback path.
    """
    engine = _build_engine(host, port, db, user, password)

    @retry(
        stop=stop_after_attempt(max_retries),
        wait=wait_fixed(retry_wait_seconds),
        retry=retry_if_exception_type((OperationalError, SQLAlchemyError)),
        reraise=True,
    )
    def _attempt_load():
        logger.info("Attempting RDS load into table '%s' (%d rows)", table, len(df))
        df.to_sql(table, engine, if_exists="append", index=False)
        logger.info("RDS load succeeded for table '%s'", table)

    _attempt_load()
