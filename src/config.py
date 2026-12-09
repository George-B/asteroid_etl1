import os
from dotenv import load_dotenv

# Loads local .env file when testing locally; ignored in GCP Cloud Functions
load_dotenv()

# 1. NASA NeoWs API Configuration
API_KEY = os.getenv("API_KEY", "GfKTWknrhqDhzMqRRth7JM8LBRqhLJjKgrRdjMFb")
NASA_API_URL = "https://api.nasa.gov/neo/rest/v1/feed"

# 2. Google Cloud Project Configuration
PROJECT_ID = os.getenv("GCP_PROJECT_ID", "neo-gio-517208")
REGION = os.getenv("GCP_REGION", "europe-west1")

# 3. BigQuery Configuration (Used by Launch & Load Functions)
BQ_DATASET = os.getenv("BQ_DATASET", "nasa")
BQ_TABLE = os.getenv("BQ_TABLE", "asteroids")
# Full table reference: project.dataset.table
BQ_TABLE_ID = f"{PROJECT_ID}.{BQ_DATASET}.{BQ_TABLE}"

# 4. Pub/Sub Configuration (Used by Launch Function to publish missing dates)
PUBSUB_TOPIC_ID = os.getenv("PUBSUB_TOPIC_ID", "asteroid-missing-dates")

# 5. Optional: Cloud Storage Staging Bucket (If storing raw/transformed JSON between steps)
GCS_BUCKET_NAME = os.getenv("GCS_BUCKET_NAME", f"{PROJECT_ID}-asteroid-staging")
