from flask import Blueprint, jsonify, request, session

from app.services.api_data_service import (
    fetch_environment_data,
    fetch_and_store_environment_snapshot,
    geocode_place,
    get_environment_snapshot_history,
    get_latest_environment_snapshot,
)
from app.services.dashboard_insights_service import (
    build_historical_chart_payload,
    build_prediction_payload,
)
from app.services.prediction_service import predict_environmental_allergens
from app.services.prediction_service import predict_allergy_risk
from app.services.profile_service import get_user_profile
from app.services.sensor_service import get_reading_history
from app.services.sensor_service import insert_sensor_reading


from flask import Blueprint, jsonify, request
from app.services.prediction_service import predict_environmental_allergens

api_bp = Blueprint("api", __name__)


@api_bp.route("/predict", methods=["POST"])
def predict():
    try:
        data = request.get_json()

        result = predict_environmental_allergens(data)

        return jsonify({
            "success": True,
            "data": result
        })

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        })

def _format_snapshot(snapshot):
    return {
        "id": snapshot["id"],
        "source": snapshot["source"],
        "fetch_reason": snapshot["fetch_reason"],
        "air_quality": snapshot["air_quality"],
        "dust": snapshot["dust"],
        "humidity": snapshot["humidity"],
        "temperature": snapshot["temperature"],
        "pollen": snapshot["pollen"],
        "mold_spores": snapshot["mold_spores"],
        "risk_score": snapshot["risk_score"],
        "risk_label": snapshot["risk_label"],
        "fetched_at": snapshot["fetched_at"].isoformat() if snapshot.get("fetched_at") else None,
    }


def _resolve_city_name(latitude, longitude):
    known_locations = [
        {"name": "Bengaluru", "lat": 12.9716, "lon": 77.5946},
        {"name": "Chennai", "lat": 13.0827, "lon": 80.2707},
        {"name": "Hyderabad", "lat": 17.3850, "lon": 78.4867},
        {"name": "Mumbai", "lat": 19.0760, "lon": 72.8777},
        {"name": "Delhi", "lat": 28.6139, "lon": 77.2090},
        {"name": "Kolkata", "lat": 22.5726, "lon": 88.3639},
    ]

    nearest = min(
        known_locations,
        key=lambda item: abs(item["lat"] - latitude) + abs(item["lon"] - longitude),
    )
    distance = abs(nearest["lat"] - latitude) + abs(nearest["lon"] - longitude)
    if distance <= 2.5:
        return nearest["name"]
    return f"Lat {latitude:.2f}, Lon {longitude:.2f}"


@api_bp.route("/sensor-data", methods=["GET"])
def get_sensor_data():
    city = (request.args.get("city") or "").strip()
    latitude = request.args.get("lat", type=float)
    longitude = request.args.get("lon", type=float)

    if latitude is not None and longitude is not None:
        try:
            payload = fetch_environment_data(latitude=latitude, longitude=longitude)
            prediction = predict_allergy_risk(payload)
            env_prediction = predict_environmental_allergens(payload)
            return jsonify(
                {
                    "source": payload["source"],
                    "city": payload.get("city", f"Lat {latitude:.2f}, Lon {longitude:.2f}"),
                    "air_quality": payload["air_quality"],
                    "dust": payload["dust"],
                    "humidity": payload["humidity"],
                    "temperature": payload["temperature"],
                    "pollen": payload.get("pollen", 0),
                    "mold_spores": payload.get("mold_spores", 0),
                    "pollen_prediction": env_prediction["pollen_prediction"],
                    "pollen_percent": env_prediction["pollen_percent"],
                    "pollen_explanation": env_prediction["pollen_explanation"],
                    "smoke_prediction": env_prediction["smoke_prediction"],
                    "smoke_percent": env_prediction["smoke_percent"],
                    "smoke_explanation": env_prediction["smoke_explanation"],
                    "chemical_prediction": env_prediction["chemical_prediction"],
                    "chemical_percent": env_prediction["chemical_percent"],
                    "chemical_explanation": env_prediction["chemical_explanation"],
                    "risk_score": prediction["risk_score"],
                    "risk_label": prediction["risk_label"],
                }
            )
        except ValueError as error:
            return jsonify({"message": str(error)}), 404
        except Exception:
            return jsonify({"message": "Unable to fetch environment data for the requested coordinates."}), 502

    if city:
        try:
            payload = fetch_environment_data(city=city)
            prediction = predict_allergy_risk(payload)
            env_prediction = predict_environmental_allergens(payload)
            return jsonify(
                {
                    "source": payload["source"],
                    "city": payload.get("city", city.title()),
                    "air_quality": payload["air_quality"],
                    "dust": payload["dust"],
                    "humidity": payload["humidity"],
                    "temperature": payload["temperature"],
                    "pollen": payload.get("pollen", 0),
                    "mold_spores": payload.get("mold_spores", 0),
                    "pollen_prediction": env_prediction["pollen_prediction"],
                    "pollen_percent": env_prediction["pollen_percent"],
                    "pollen_explanation": env_prediction["pollen_explanation"],
                    "smoke_prediction": env_prediction["smoke_prediction"],
                    "smoke_percent": env_prediction["smoke_percent"],
                    "smoke_explanation": env_prediction["smoke_explanation"],
                    "chemical_prediction": env_prediction["chemical_prediction"],
                    "chemical_percent": env_prediction["chemical_percent"],
                    "chemical_explanation": env_prediction["chemical_explanation"],
                    "risk_score": prediction["risk_score"],
                    "risk_label": prediction["risk_label"],
                }
            )
        except ValueError as error:
            return jsonify({"message": str(error)}), 404
        except Exception:
            return jsonify({"message": "Unable to fetch environment data for the requested city."}), 502

    latest_snapshot = get_latest_environment_snapshot()
    if latest_snapshot:
        env_prediction = predict_environmental_allergens(latest_snapshot)
        return jsonify(
            {
                "source": latest_snapshot["source"],
                "fetch_reason": latest_snapshot["fetch_reason"],
                "air_quality": latest_snapshot["air_quality"],
                "dust": latest_snapshot["dust"],
                "humidity": latest_snapshot["humidity"],
                "temperature": latest_snapshot["temperature"],
                "pollen": latest_snapshot["pollen"],
                "mold_spores": latest_snapshot["mold_spores"],
                "risk_score": latest_snapshot["risk_score"],
                "risk_label": latest_snapshot["risk_label"],
                "pollen_prediction": env_prediction["pollen_prediction"],
                "pollen_percent": env_prediction["pollen_percent"],
                "pollen_explanation": env_prediction["pollen_explanation"],
                "smoke_prediction": env_prediction["smoke_prediction"],
                "smoke_percent": env_prediction["smoke_percent"],
                "smoke_explanation": env_prediction["smoke_explanation"],
                "chemical_prediction": env_prediction["chemical_prediction"],
                "chemical_percent": env_prediction["chemical_percent"],
                "chemical_explanation": env_prediction["chemical_explanation"],
                "fetched_at": latest_snapshot["fetched_at"],
            }
        )

    result = fetch_and_store_environment_snapshot(fetch_reason="api-prime")
    if result["ok"]:
        payload = result["payload"]
        prediction = predict_allergy_risk(payload)
        env_prediction = predict_environmental_allergens(payload)
        return jsonify(
            {
                "source": payload["source"],
                "air_quality": payload["air_quality"],
                "dust": payload["dust"],
                "humidity": payload["humidity"],
                "temperature": payload["temperature"],
                "pollen": payload["pollen"],
                "mold_spores": payload["mold_spores"],
                "pollen_prediction": env_prediction["pollen_prediction"],
                "pollen_percent": env_prediction["pollen_percent"],
                "pollen_explanation": env_prediction["pollen_explanation"],
                "smoke_prediction": env_prediction["smoke_prediction"],
                "smoke_percent": env_prediction["smoke_percent"],
                "smoke_explanation": env_prediction["smoke_explanation"],
                "chemical_prediction": env_prediction["chemical_prediction"],
                "chemical_percent": env_prediction["chemical_percent"],
                "chemical_explanation": env_prediction["chemical_explanation"],
                "risk_score": prediction["risk_score"],
                "risk_label": prediction["risk_label"],
            }
        )

    return jsonify({"message": "No sensor data available yet."}), 503


@api_bp.route("/sensor-data/history", methods=["GET"])
def get_sensor_history():
    limit = request.args.get("limit", default=24, type=int) or 24
    limit = max(1, min(limit, 48))
    snapshots = list(reversed(get_environment_snapshot_history(limit=limit)))

    return jsonify(
        {
            "entries": [_format_snapshot(snapshot) for snapshot in snapshots],
        }
    )


@api_bp.route("/geocode", methods=["GET"])
def geocode():
    place = (request.args.get("place") or "").strip()
    if not place:
        return jsonify({"error": "Area name is required."}), 400

    try:
        result = geocode_place(place)
        return jsonify(result)
    except ValueError as error:
        message = str(error)
        status_code = 404 if message == "Location not found" else 502 if message == "API failed." else 400
        return jsonify({"error": message}), status_code


@api_bp.route("/sensor-data", methods=["POST"])
def receive_sensor_data():
    payload = request.get_json(silent=True) or {}
    required_fields = [
        "pollen",
        "dust",
        "air_quality",
        "mold_spores",
        "humidity",
        "temperature",
    ]

    missing_fields = [field for field in required_fields if field not in payload]
    if missing_fields:
        return (
            jsonify(
                {
                    "message": "Missing required sensor fields.",
                    "missing_fields": missing_fields,
                }
            ),
            400,
        )

    cleaned_payload = {
        "user_id": payload.get("user_id"),
    }

    try:
        cleaned_payload.update(
            {
                "pollen": float(payload["pollen"]),
                "dust": float(payload["dust"]),
                "air_quality": float(payload["air_quality"]),
                "mold_spores": float(payload["mold_spores"]),
                "humidity": float(payload["humidity"]),
                "temperature": float(payload["temperature"]),
            }
        )
    except (TypeError, ValueError):
        return jsonify({"message": "Sensor values must be valid numbers."}), 400

    reading_id = insert_sensor_reading(cleaned_payload)
    prediction = predict_allergy_risk(cleaned_payload)
    return jsonify(
        {
            "message": "Sensor data received successfully.",
            "reading_id": reading_id,
            "received": cleaned_payload,
            "prediction": prediction,
        }
    )


@api_bp.route("/background-fetch", methods=["POST"])
def trigger_background_fetch():
    result = fetch_and_store_environment_snapshot(fetch_reason="manual-trigger")
    if not result["ok"]:
        return jsonify(result), 500

    prediction = predict_allergy_risk(result["payload"])
    return jsonify(
        {
            "message": "Background fetch completed successfully.",
            "snapshot_id": result["snapshot_id"],
            "payload": result["payload"],
            "prediction": prediction,
        }
    )


@api_bp.route("/location-context", methods=["POST"])
def location_context():
    payload = request.get_json(silent=True) or {}
    latitude = payload.get("latitude")
    longitude = payload.get("longitude")

    try:
        latitude = float(latitude)
        longitude = float(longitude)
    except (TypeError, ValueError):
        return jsonify({"message": "Valid latitude and longitude are required."}), 400

    latest_snapshot = get_latest_environment_snapshot()
    return jsonify(
        {
            "city": _resolve_city_name(latitude, longitude),
            "latitude": latitude,
            "longitude": longitude,
            "snapshot": _format_snapshot(latest_snapshot) if latest_snapshot else None,
        }
    )


@api_bp.route("/historical-data", methods=["GET"])
def historical_data():
    user_id = request.args.get("user_id", type=int) or session.get("user_id")
    readings = get_reading_history(user_id) if user_id else []
    profile = get_user_profile(user_id) if user_id else None
    payload = build_historical_chart_payload(readings, profile=profile, limit=24)
    return jsonify(payload)


@api_bp.route("/prediction-data", methods=["GET"])
def prediction_data():
    user_id = request.args.get("user_id", type=int) or session.get("user_id")
    readings = get_reading_history(user_id) if user_id else []
    profile = get_user_profile(user_id) if user_id else None
    payload = build_prediction_payload(readings, profile=profile, limit=12)
    return jsonify(payload)
