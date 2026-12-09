import json
from datetime import datetime, timedelta, timezone
import functions_framework
from flask import jsonify
from google.cloud import bigquery, pubsub_v1

from config import PROJECT_ID, BQ_TABLE_ID, PUBSUB_TOPIC_ID
from logger import logger
from extract import fetch_asteroids, extract_http
from transform import transform_data, transform_http
from load import load_data, load_http, ensure_table_exists


def check_and_publish_missing_dates() -> dict:
    """
    Launch & Validation Layer:
    1. Checks BigQuery data for the previous 7 days (yesterday back to 7 days ago).
    2. Detects any missing date(s).
    3. Publishes each missing date to Pub/Sub to trigger the Google Cloud Workflow.
    """
    bq_client = bigquery.Client(project=PROJECT_ID)
    ensure_table_exists(bq_client)

    today = datetime.now(timezone.utc).date()
    # Previous week window: 7 days ago through yesterday
    expected_dates = [
        (today - timedelta(days=i)).strftime("%Y-%m-%d")
        for i in range(1, 8)
    ]
    start_window = expected_dates[-1]  # 7 days ago
    end_window = expected_dates[0]     # yesterday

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

    query_job = bq_client.query(query, job_config=job_config)
    existing_dates = {row.approach_date for row in query_job.result()}

    # Identify missing dates in chronological order
    missing_dates = sorted(list(set(expected_dates) - existing_dates))
    logger.info(f"Checked window {start_window} to {end_window}. Missing dates: {missing_dates}")

    published_dates = []
    if missing_dates:
        publisher = pubsub_v1.PublisherClient()
        topic_path = publisher.topic_path(PROJECT_ID, PUBSUB_TOPIC_ID)

        for missing_date in missing_dates:
            message_payload = json.dumps({"date": missing_date}).encode("utf-8")
            future = publisher.publish(topic_path, data=message_payload)
            message_id = future.result()
            logger.info(f"Published missing date {missing_date} to Pub/Sub (message_id={message_id})")
            published_dates.append(missing_date)

    return {
        "window_start": start_window,
        "window_end": end_window,
        "existing_dates": sorted(list(existing_dates)),
        "missing_dates_published": published_dates,
    }


@functions_framework.http
def launch_http(request):
    """
    1. Launch Cloud Function Entrypoint (Triggered once per day by Cloud Scheduler).
    Checks BigQuery for the previous week and publishes missing dates to Pub/Sub.
    """
    try:
        result = check_and_publish_missing_dates()
        return jsonify({
            "status": "success",
            **result
        }), 200
    except Exception as e:
        logger.error(f"Launch validation failed: {e}")
        return jsonify({"error": str(e)}), 500


def run_pipeline_locally(target_date: str = None):
    """Local testing runner: runs Extract -> Transform -> Load for a single date."""
    if not target_date:
        target_date = (datetime.now(timezone.utc).date() - timedelta(days=1)).strftime("%Y-%m-%d")

    print(f"Running local pipeline for date: {target_date}")
    raw_data = fetch_asteroids(target_date, target_date)

    if raw_data:
        transformed = transform_data(raw_data)
        print("TRANSFORMED COUNT:", len(transformed))
        if transformed:
            print("LOADING DATA INTO BIGQUERY...")
            load_data(transformed)
        else:
            print("No transformed data (check transform.py)")
    else:
        print("No raw data from API")


if __name__ == "__main__":
    run_pipeline_locally()


