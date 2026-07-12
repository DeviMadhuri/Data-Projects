# S3 → RDS Ingestion with AWS Glue Fallback

A dockerized Python pipeline that ingests CSV files from S3 into a Postgres RDS
instance. If the RDS load fails for any reason (connection timeout, schema
mismatch, RDS unavailable, etc.), the pipeline automatically falls back to
writing the data as Parquet into a fallback S3 prefix and registers/updates a
table for it in the AWS Glue Data Catalog — so the data stays queryable
through Athena even when RDS is down.

## Why this project

Demonstrates end-to-end data engineering skills that come up constantly in
interviews:
- S3 event-driven / batch ingestion
- Relational database loading with SQLAlchemy
- Graceful degradation / fallback design (not just "happy path" pipelines)
- AWS Glue Data Catalog table registration via boto3
- Dockerized, environment-driven configuration
- Structured logging for observability

## Architecture

```
                ┌─────────────┐
                │   S3 Bucket │
                │  (raw CSVs) │
                └──────┬──────┘
                       │
                       ▼
             ┌───────────────────┐
             │  ingest.py (main) │
             │  dockerized app   │
             └─────────┬─────────┘
                        │
             try: load into RDS
                        │
          ┌─────────────┴──────────────┐
          ▼                             ▼
   ┌─────────────┐              ┌──────────────────┐
   │  SUCCESS     │              │     FAILURE       │
   │  Postgres    │              │  (any exception)  │
   │  RDS table   │              └─────────┬─────────┘
   └─────────────┘                         ▼
                                ┌────────────────────────┐
                                │ Write Parquet to S3     │
                                │ s3://bucket/fallback/   │
                                └───────────┬─────────────┘
                                            ▼
                                ┌────────────────────────┐
                                │ Register/update table   │
                                │ in Glue Data Catalog    │
                                │ (queryable via Athena)  │
                                └────────────────────────┘
```

## Project structure

```
s3-rds-glue-fallback-pipeline/
├── src/
│   ├── config.py          # env-driven configuration
│   ├── s3_reader.py        # reads CSV from S3 into a DataFrame
│   ├── db_loader.py        # loads DataFrame into RDS via SQLAlchemy
│   ├── glue_fallback.py    # Parquet write + Glue Data Catalog registration
│   └── ingest.py            # orchestrator / entrypoint
├── tests/
│   └── test_ingest.py
├── docker/
│   └── docker-compose.yml  # local Postgres for testing
├── Dockerfile
├── requirements.txt
├── .env.example
└── .github/workflows/ci.yml
```

## Dependencies

- `boto3` — AWS SDK (S3, Glue)
- `pandas` — CSV/Parquet handling
- `pyarrow` — Parquet engine for pandas
- `SQLAlchemy` — RDS connection/ORM-free loading
- `psycopg2-binary` — Postgres driver
- `python-dotenv` — local env var loading
- `tenacity` — retry logic before falling back
- `pytest`, `moto` — testing (moto mocks AWS services)

Install locally with:
```bash
pip install -r requirements.txt
```

## AWS resources you need to create first

1. **S3 bucket** — e.g. `my-ingestion-bucket`, with two prefixes:
   - `raw/` for incoming CSVs
   - `fallback/` for Parquet fallback output
2. **RDS Postgres instance** — smallest free-tier size is fine for a demo
   (`db.t3.micro`). Note the endpoint, port, db name, user, password.
3. **Glue Data Catalog database** — e.g. `ingestion_fallback_db`
   ```bash
   aws glue create-database --database-input '{"Name":"ingestion_fallback_db"}'
   ```
4. **IAM role/user** with permissions for `s3:GetObject`, `s3:PutObject`,
   `glue:CreateTable`, `glue:UpdateTable`, `glue:GetTable`.

## Configuration

Copy `.env.example` to `.env` and fill in your values:
```
AWS_REGION=us-east-1
S3_BUCKET=my-ingestion-bucket
S3_RAW_PREFIX=raw/
S3_FALLBACK_PREFIX=fallback/
GLUE_DATABASE=ingestion_fallback_db
GLUE_TABLE=orders_fallback

RDS_HOST=my-db.xxxxxxxx.us-east-1.rds.amazonaws.com
RDS_PORT=5432
RDS_DB=ingestion
RDS_USER=postgres
RDS_PASSWORD=changeme
RDS_TABLE=orders
```

## Running locally with Docker

```bash
# spin up a local Postgres to simulate RDS
docker compose -f docker/docker-compose.yml up -d

# build the ingestion image
docker build -t s3-rds-glue-ingest .

# run it (pass your AWS creds through env or a mounted credentials file)
docker run --rm --env-file .env \
  -v ~/.aws:/root/.aws:ro \
  s3-rds-glue-ingest --file raw/sample_orders.csv
```

## Simulating the fallback for a demo

To show the fallback path working (useful in an interview), you can
intentionally break the RDS connection — stop the local container, use a
wrong password, or point `RDS_HOST` at a nonexistent endpoint — then run the
pipeline again. It will log the RDS failure, write the Parquet file to
`fallback/`, and register the Glue table automatically.

## Testing

```bash
pytest tests/ -v
```

Tests use `moto` to mock S3 and Glue, and a temporary SQLite/local Postgres
for the DB path, so no real AWS resources are needed to run the test suite.
