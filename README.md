# NASA Asteroid NeoWs Serverless ETL Pipeline (GCP)

An automated, self-healing serverless ETL data pipeline built on **Google Cloud Platform (GCP)** that extracts Near-Earth Object (Asteroid) data from the **NASA NeoWs API**, validates and transforms records using **Pydantic**, and loads them into a date-partitioned **BigQuery** data warehouse.

## Architecture & Workflow

1. **Launch & Validation Layer (`Cloud Scheduler` -> `launch_http` -> `BigQuery` -> `Pub/Sub`)**
   - Triggered daily at `06:00 UTC` by **Cloud Scheduler**.
   - Queries the partitioned **BigQuery** table (`nasa.asteroids`) for the previous 7 days.
   - Detects any missing dates (gaps) and publishes each missing date (`{"date": "YYYY-MM-DD"}`) to **Cloud Pub/Sub** (`asteroid-missing-dates`).

2. **Orchestration Layer (`Pub/Sub` -> `Eventarc` -> `Google Cloud Workflows`)**
   - Each Pub/Sub message triggers an execution of `asteroid-etl-workflow` (`workflows/asteroid_etl.yaml`).
   - Orchestrates the 3 ETL Cloud Functions sequentially using OIDC authentication.

3. **ETL Processing Layer (`Cloud Functions Gen 2` -> `BigQuery`)**
   - **`extract_http` (`src/extract.py`):** Fetches raw Near-Earth Object JSON for the missing date from `https://api.nasa.gov/neo/rest/v1/feed`.
   - **`transform_http` (`src/transform.py` & `src/models.py`):** Flattens nested JSON and validates types using Pydantic (`AsteroidModel`).
   - **`load_http` (`src/load.py`):** Deduplicates asteroid IDs and loads new records into BigQuery (`nasa.asteroids`, partitioned by `approach_date`).

4. **CI/CD Strategy (`Cloud Build` + Semantic Version Git Tags)**
   - Controlled releases triggered via Git semantic version tags (`0.0.1`, `0.0.2`, `0.1.0`).
   - Executes unit tests (`pytest tests/`) before deploying all 4 Cloud Functions and the Cloud Workflow via `cloudbuild.yaml`.
