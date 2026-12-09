import functions_framework
from flask import jsonify
from models import AsteroidModel
from logger import logger


def transform_data(raw_data: dict) -> list:
    """Flattens raw NASA NeoWs JSON into validated asteroid records."""
    result = []

    if not raw_data or "near_earth_objects" not in raw_data:
        return result

    neo_data = raw_data["near_earth_objects"]

    for date, asteroids in neo_data.items():
        for obj in asteroids:
            try:
                approach_info = obj["close_approach_data"][0]

                # Validate and coerce types using Pydantic AsteroidModel
                validated_asteroid = AsteroidModel(
                    id=str(obj["id"]),
                    name=str(obj["name"]),
                    magnitude=obj.get("absolute_magnitude_h"),
                    hazardous=bool(obj["is_potentially_hazardous_asteroid"]),
                    approach_date=str(date),
                    velocity=float(
                        approach_info["relative_velocity"]["kilometers_per_hour"]
                    ),
                    miss_distance=float(
                        approach_info["miss_distance"]["kilometers"]
                    ),
                    orbiting_body=str(approach_info["orbiting_body"]),
                )
                result.append(validated_asteroid.model_dump())

            except Exception as e:
                logger.error(f"Transform error on asteroid {obj.get('id')}: {e}")

    logger.info(f"Transformed {len(result)} asteroid records.")
    return result


@functions_framework.http
def transform_http(request):
    """
    Cloud Function HTTP Entrypoint invoked by Google Cloud Workflows.
    Expects JSON payload from Extract Function: {"near_earth_objects": {...}}
    Returns JSON: {"data": [ ...list of transformed asteroid dicts... ], "count": N}
    """
    request_json = request.get_json(silent=True) or {}

    if "near_earth_objects" not in request_json:
        return jsonify({"error": "Missing 'near_earth_objects' in request body"}), 400

    try:
        transformed_rows = transform_data(request_json)
        return jsonify({
            "count": len(transformed_rows),
            "data": transformed_rows,
        }), 200
    except Exception as e:
        logger.error(f"Transform HTTP failed: {e}")
        return jsonify({"error": str(e)}), 500
