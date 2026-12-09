import os
import json
import logging
import sys
from datetime import datetime, timedelta, timezone
import functions_framework
from flask import jsonify
from google.cloud import bigquery, pubsub_v1

logging.basicConfig(stream=sys.stdout, level=logging.INFO)
logger = logging.getLogger("asteroid_launch")

PROJECT_ID = os.getenv("GCP_PROJECT_ID", "neo-gio-517208")
BQ_DATASET = os.getenv("BQ_DATASET", "nasa")
BQ_TABLE = os.getenv("BQ_TABLE", "asteroids")
BQ_TABLE_ID = f"{PROJECT_ID}.{BQ_DATASET}.{BQ_TABLE}"
PUBSUB_TOPIC_ID = os.getenv("PUBSUB_TOPIC_ID", "asteroid-missing-dates")


@functions_framework.http
def launch_http(request):
    """Checks BigQuery for the last 7 days and publishes missing dates to Pub/Sub."""
    try:
        bq_client = bigquery.Client(project=PROJECT_ID)
        today = datetime.now(timezone.utc).date()
        expected_dates = [(today - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(1, 8)]
        start_window, end_window = expected_dates[-1], expected_dates[0]

        query = f"""
            SELECT DISTINCT CAST(approach_date AS STRING) AS approach_date
            FROM `{BQ_TABLE_ID}`
            WHERE approach_date BETWEEN @start_date AND @end_date
        """
        job_config = bigquery.QueryJobConfig(
            query_parameters=[
                bigquery.ScalarQueryParameter("start_date", "DATE", start_window),
                bigquery.ScalarQueryParameter("end_date", "DATE", end_window),
            ]
        )
        existing_dates = {row.approach_date for row in bq_client.query(query, job_config=job_config).result()}
        missing_dates = sorted(list(set(expected_dates) - existing_dates))

        published = []
        if missing_dates:
            publisher = pubsub_v1.PublisherClient()
            topic_path = publisher.topic_path(PROJECT_ID, PUBSUB_TOPIC_ID)
            for d in missing_dates:
                publisher.publish(topic_path, data=json.dumps({"date": d}).encode("utf-8")).result()
                published.append(d)

        return jsonify({"status": "success", "missing_dates_published": published}), 200
    except Exception as e:
        logger.error(f"Launch failed: {e}")
        return jsonify({"error": str(e)}), 500
