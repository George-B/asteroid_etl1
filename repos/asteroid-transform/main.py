import logging
import sys
import functions_framework
from flask import jsonify
from models import AsteroidModel

logging.basicConfig(stream=sys.stdout, level=logging.INFO)
logger = logging.getLogger("asteroid_transform")


def transform_data(raw_data: dict) -> list:
    result = []
    neo_data = (raw_data or {}).get("near_earth_objects", {})
    for date, asteroids in neo_data.items():
        for obj in asteroids:
            try:
                approach = obj["close_approach_data"][0]
                validated = AsteroidModel(
                    id=str(obj["id"]),
                    name=str(obj["name"]),
                    magnitude=obj.get("absolute_magnitude_h"),
                    hazardous=bool(obj["is_potentially_hazardous_asteroid"]),
                    approach_date=str(date),
                    velocity=float(approach["relative_velocity"]["kilometers_per_hour"]),
                    miss_distance=float(approach["miss_distance"]["kilometers"]),
                    orbiting_body=str(approach["orbiting_body"]),
                )
                result.append(validated.model_dump())
            except Exception as e:
                logger.error(f"Transform error on {obj.get('id')}: {e}")
    return result


@functions_framework.http
def transform_http(request):
    """Transforms raw NASA JSON into validated BigQuery rows."""
    request_json = request.get_json(silent=True) or {}
    if "near_earth_objects" not in request_json:
        return jsonify({"error": "Missing 'near_earth_objects' in request body"}), 400
    try:
        rows = transform_data(request_json)
        return jsonify({"count": len(rows), "data": rows}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
