import functions_framework
from flask import jsonify
from google.cloud import bigquery
from config import PROJECT_ID, BQ_DATASET, BQ_TABLE, BQ_TABLE_ID
from logger import logger

# Define the exact BigQuery schema matching your existing columns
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


def ensure_table_exists(client: bigquery.Client):
    """Creates the BigQuery dataset and partitioned table if they do not exist."""
    dataset_ref = bigquery.Dataset(f"{PROJECT_ID}.{BQ_DATASET}")
    client.create_dataset(dataset_ref, exists_ok=True)

    table_ref = bigquery.Table(BQ_TABLE_ID, schema=ASTEROID_SCHEMA)
    # Partition by approach_date so the Launch Function's 7-day gap check is fast & cheap
    table_ref.time_partitioning = bigquery.TimePartitioning(
        type_=bigquery.TimePartitioningType.DAY,
        field="approach_date",
    )
    client.create_table(table_ref, exists_ok=True)


def load_data(data: list) -> int:
    """
    Loads transformed asteroid records into BigQuery, skipping existing IDs
    (equivalent to PostgreSQL's ON CONFLICT (id) DO NOTHING).
    """
    if not data:
        logger.info("No rows provided to load_data.")
        return 0

    try:
        client = bigquery.Client(project=PROJECT_ID)
        ensure_table_exists(client)

        print("TOTAL ROWS RECEIVED:", len(data))

        # Check which asteroid IDs already exist in BigQuery to avoid duplicates
        incoming_ids = [str(row["id"]) for row in data if "id" in row]
        query = f"""
            SELECT id
            FROM `{BQ_TABLE_ID}`
            WHERE id IN UNNEST(@incoming_ids)
        """
        job_config = bigquery.QueryJobConfig(
            query_parameters=[
                bigquery.ArrayQueryParameter("incoming_ids", "STRING", incoming_ids)
            ]
        )
        existing_rows = client.query(query, job_config=job_config).result()
        existing_ids = {row.id for row in existing_rows}

        # Filter to only new rows (ON CONFLICT DO NOTHING behavior)
        rows_to_insert = []
        for row in data:
            row_id = str(row["id"])
            if row_id in existing_ids:
                print("SKIPPED (duplicate):", row_id)
            else:
                rows_to_insert.append({
                    "id": row_id,
                    "name": str(row["name"]),
                    "magnitude": float(row["magnitude"]) if row.get("magnitude") is not None else None,
                    "hazardous": bool(row["hazardous"]),
                    "approach_date": str(row["approach_date"]),
                    "velocity": float(row["velocity"]) if row.get("velocity") is not None else None,
                    "miss_distance": float(row["miss_distance"]) if row.get("miss_distance") is not None else None,
                    "orbiting_body": str(row["orbiting_body"]),
                })

        if not rows_to_insert:
            logger.info("All rows already exist in BigQuery. 0 inserted.")
            return 0

        # Bulk load new rows into BigQuery
        load_job = client.load_table_from_json(
            rows_to_insert,
            BQ_TABLE_ID,
            job_config=bigquery.LoadJobConfig(schema=ASTEROID_SCHEMA),
        )
        load_job.result()  # Wait for the load job to complete

        inserted_count = len(rows_to_insert)
        print(f"TOTAL INSERTED: {inserted_count}")
        logger.info(f"Data loaded successfully into {BQ_TABLE_ID}: {inserted_count} rows")
        return inserted_count

    except Exception as e:
        print("BIGQUERY LOAD ERROR:", e)
        logger.error(f"BigQuery load failed: {e}")
        raise


@functions_framework.http
def load_http(request):
    """
    Cloud Function HTTP Entrypoint invoked by Google Cloud Workflows.
    Expects JSON payload: {"data": [ ...list of transformed asteroid dicts... ]}
    """
    request_json = request.get_json(silent=True) or {}
    data = request_json.get("data") if isinstance(request_json, dict) else request_json

    if data is None:
        return jsonify({"error": "Missing 'data' list in request body"}), 400

    try:
        inserted_count = load_data(data)
        return jsonify({
            "status": "success",
            "total_received": len(data),
            "inserted_count": inserted_count,
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
