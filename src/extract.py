import requests
import functions_framework
from flask import jsonify
from logger import logger
from config import API_KEY, NASA_API_URL


def fetch_asteroids(start_date: str, end_date: str = None):
    """Fetches raw asteroid data from NASA NeoWs API for a given date range."""
    if end_date is None:
        end_date = start_date

    try:
        response = requests.get(
            NASA_API_URL,
            params={
                "start_date": start_date,
                "end_date": end_date,
                "api_key": API_KEY,
            },
            timeout=30,
        )
        logger.info(f"NASA API Status Code for {start_date}: {response.status_code}")
        response.raise_for_status()
        return response.json()

    except Exception as e:
        logger.error(f"API request failed for {start_date} -> {end_date}: {e}")
        raise


@functions_framework.http
def extract_http(request):
    """
    Cloud Function HTTP Entrypoint invoked by Google Cloud Workflows.
    Expects JSON payload: {"date": "YYYY-MM-DD"} (or {"start_date": "...", "end_date": "..."})
    """
    request_json = request.get_json(silent=True) or {}

    # Support either {"date": "2026-12-04"} or {"start_date": "2026-12-04", "end_date": "2026-12-04"}
    target_date = request_json.get("date") or request_json.get("start_date")
    end_date = request_json.get("end_date", target_date)

    if not target_date:
        return jsonify({"error": "Missing 'date' or 'start_date' in request body"}), 400

    try:
        raw_data = fetch_asteroids(start_date=target_date, end_date=end_date)
        # Return only the near_earth_objects dictionary to keep the payload compact for Cloud Workflows
        return jsonify({
            "date": target_date,
            "element_count": raw_data.get("element_count", 0),
            "near_earth_objects": raw_data.get("near_earth_objects", {}),
        }), 200
    except Exception as e:
        return jsonify({"error": str(e), "date": target_date}), 500
