import os
import logging
import sys
import requests
import functions_framework
from flask import jsonify

logging.basicConfig(stream=sys.stdout, level=logging.INFO)
logger = logging.getLogger("asteroid_extract")

API_KEY = os.getenv("API_KEY", "DEMO_KEY")
NASA_API_URL = "https://api.nasa.gov/neo/rest/v1/feed"


@functions_framework.http
def extract_http(request):
    """Fetches raw asteroid data from NASA NeoWs API for a missing date."""
    request_json = request.get_json(silent=True) or {}
    target_date = request_json.get("date") or request_json.get("start_date")
    end_date = request_json.get("end_date", target_date)

    if not target_date:
        return jsonify({"error": "Missing 'date' in request body"}), 400

    try:
        response = requests.get(
            NASA_API_URL,
            params={"start_date": target_date, "end_date": end_date, "api_key": API_KEY},
            timeout=30,
        )
        response.raise_for_status()
        raw_data = response.json()
        return jsonify({
            "date": target_date,
            "element_count": raw_data.get("element_count", 0),
            "near_earth_objects": raw_data.get("near_earth_objects", {}),
        }), 200
    except Exception as e:
        logger.error(f"Extract failed for {target_date}: {e}")
        return jsonify({"error": str(e)}), 500
