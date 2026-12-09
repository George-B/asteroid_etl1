import logging
import sys

# Stream logs to stdout so Google Cloud Functions / Cloud Logging captures them automatically
logging.basicConfig(
    stream=sys.stdout,
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)

logger = logging.getLogger("asteroid_etl")
