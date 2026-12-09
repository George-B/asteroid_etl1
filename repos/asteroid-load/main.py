import os
import logging
import sys
import functions_framework
from flask import jsonify
from google.cloud import bigquery

logging.basicConfig(stream=sys.stdout, level=logging.INFO)
logger = logging.getLogger("asteroid_load")

PROJECT_ID = os.getenv("GCP_PROJECT_ID", "neo-gio-517208")
BQ_DATASET = os.getenv("BQ_DATASET", "nasa")
BQ_TABLE = os.getenv("BQ_TABLE", "asteroids")
BQ_TABLE_ID = f"{PROJECT_ID}.{BQ_DATASET}.{BQ_TABLE}"

ASTEROID_SCHEMA = [
    bigquery.SchemaField("id", "STRING", mode="REQUIRED"),
    bigquery.SchemaField("name", "STRING", mode="NULLABLE"),
    bigquery.SchemaField("magnitude", "FLOAT", mode="NULLABLE"),
    bigquery.SchemaField("hazardous", "BOOLEAN", mode="NULLABLE"),
    bigquery.SchemaField("approach_date", "DATE", mode="REQUIRED"),
    bigquery.SchemaField("velocity", "FLOAT", mode="NULLABLE"),
    bigquery.SchemaField("miss_distance", "FLOAT", mode="NULLABLE"),
    bigquery.SchemaField("orbiting_body", "STRING", mode="NULLABLE"),
]


@functions_framework.http
def load_http(request):
    """Loads transformed asteroid rows into BigQuery."""
    request_json = request.get_json(silent=True) or {}
    data = request_json.get("data")
    if data is None:
        return jsonify({"error": "Missing 'data' list in request body"}), 400
    if not data:
        return jsonify({"status": "success", "inserted_count": 0}), 200

    try:
        client = bigquery.Client(project=PROJECT_ID)
        client.create_dataset(bigquery.Dataset(f"{PROJECT_ID}.{BQ_DATASET}"), exists_ok=True)
        table_ref = bigquery.Table(BQ_TABLE_ID, schema=ASTEROID_SCHEMA)
        table_ref.time_partitioning = bigquery.TimePartitioning(
            type_=bigquery.TimePartitioningType.DAY, field="approach_date"
        )
        client.create_table(table_ref, exists_ok=True)

        incoming_ids = [str(r["id"]) for r in data]
        query = f"SELECT id FROM `{BQ_TABLE_ID}` WHERE id IN UNNEST(@ids)"
        cfg = bigquery.QueryJobConfig(
            query_parameters=[bigquery.ArrayQueryParameter("ids", "STRING", incoming_ids)]
        )
        existing_ids = {row.id for row in client.query(query, job_config=cfg).result()}
        rows_to_insert = [r for r in data if str(r["id"]) not in existing_ids]

        if rows_to_insert:
            job = client.load_table_from_json(
                rows_to_insert, BQ_TABLE_ID, job_config=bigquery.LoadJobConfig(schema=ASTEROID_SCHEMA)
            )
            job.result()

        return jsonify({"status": "success", "inserted_count": len(rows_to_insert)}), 200
    except Exception as e:
        logger.error(f"BigQuery load failed: {e}")
        return jsonify({"error": str(e)}), 500
