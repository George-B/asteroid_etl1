from transform import transform_data

def test_transform_data_valid_payload():
    sample_nasa_payload = {
        "near_earth_objects": {
            "2026-12-04": [
                {
                    "id": "3542519",
                    "name": "(2010 PK9)",
                    "absolute_magnitude_h": 21.8,
                    "is_potentially_hazardous_asteroid": True,
                    "close_approach_data": [
                        {
                            "relative_velocity": {"kilometers_per_hour": "54321.5"},
                            "miss_distance": {"kilometers": "1234567.8"},
                            "orbiting_body": "Earth",
                        }
                    ],
                }
            ]
        }
    }
    rows = transform_data(sample_nasa_payload)
    assert len(rows) == 1
    assert rows[0]["id"] == "3542519"
    assert rows[0]["hazardous"] is True
