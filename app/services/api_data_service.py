import random

import requests
from flask import current_app

from app.extensions import mysql
from app.services.prediction_service import predict_allergy_risk


REQUIRED_ENVIRONMENT_COLUMNS = {
    "source": "VARCHAR(80) NOT NULL DEFAULT 'demo-fallback'",
    "fetch_reason": "VARCHAR(40) NOT NULL DEFAULT 'manual'",
    "air_quality": "FLOAT NOT NULL DEFAULT 0",
    "dust": "FLOAT NOT NULL DEFAULT 0",
    "humidity": "FLOAT NOT NULL DEFAULT 0",
    "temperature": "FLOAT NOT NULL DEFAULT 0",
    "pollen": "FLOAT NOT NULL DEFAULT 0",
    "mold_spores": "FLOAT NOT NULL DEFAULT 0",
    "risk_score": "FLOAT NOT NULL DEFAULT 0",
    "risk_label": "VARCHAR(20) NOT NULL DEFAULT 'Low'",
    "fetched_at": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
}


def ensure_environment_history_table():
    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS environment_api_history (
            id INT AUTO_INCREMENT PRIMARY KEY,
            source VARCHAR(80) NOT NULL DEFAULT 'demo-fallback',
            fetch_reason VARCHAR(40) NOT NULL DEFAULT 'manual',
            air_quality FLOAT NOT NULL DEFAULT 0,
            dust FLOAT NOT NULL DEFAULT 0,
            humidity FLOAT NOT NULL DEFAULT 0,
            temperature FLOAT NOT NULL DEFAULT 0,
            pollen FLOAT NOT NULL DEFAULT 0,
            mold_spores FLOAT NOT NULL DEFAULT 0,
            risk_score FLOAT NOT NULL DEFAULT 0,
            risk_label VARCHAR(20) NOT NULL DEFAULT 'Low',
            fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    cursor.execute("SHOW COLUMNS FROM environment_api_history")
    existing_columns = {row["Field"] for row in cursor.fetchall()}

    for column_name, column_definition in REQUIRED_ENVIRONMENT_COLUMNS.items():
        if column_name not in existing_columns:
            cursor.execute(
                f"ALTER TABLE environment_api_history ADD COLUMN {column_name} {column_definition}"
            )

    mysql.connection.commit()
    cursor.close()


def _clamp(value, minimum, maximum):
    return max(minimum, min(value, maximum))


def _build_demo_environment_payload():
    activity_wave = random.random()
    air_quality = _clamp(random.gauss(88, 34) + (55 if activity_wave > 0.78 else 0), 24, 260)
    dust = _clamp(random.gauss(82, 30) + (38 if activity_wave > 0.78 else 0), 12, 220)
    humidity = _clamp(random.gauss(61, 11), 28, 88)
    temperature = _clamp(random.gauss(28, 4), 16, 39)
    pollen = _clamp(random.gauss(46, 18), 5, 95)
    mold_spores = _clamp((humidity * 0.9) + random.gauss(8, 16), 4, 150)

    return {
        "source": "demo-fallback",
        "air_quality": round(air_quality, 2),
        "dust": round(dust, 2),
        "humidity": round(humidity, 2),
        "temperature": round(temperature, 2),
        "pollen": round(pollen, 2),
        "mold_spores": round(mold_spores, 2),
    }


def _normalize_external_payload(payload, source):
    return {
        "source": source or "external-api",
        "air_quality": float(payload.get("air_quality", payload.get("aqi", 0))),
        "dust": float(payload.get("dust", payload.get("pm25", 0))),
        "humidity": float(payload.get("humidity", 0)),
        "temperature": float(payload.get("temperature", 0)),
        "pollen": float(payload.get("pollen", 0)),
        "mold_spores": float(payload.get("mold_spores", 0)),
    }


def _get_weather_api_key():
    return current_app.config.get("WEATHER_API_KEY")


def _build_weather_url(latitude=None, longitude=None, city=None, api_key=None):
    if city:
        return (
            "https://api.openweathermap.org/data/2.5/weather"
            f"?q={city}&appid={api_key}&units=metric"
        )
    return (
        "https://api.openweathermap.org/data/2.5/weather"
        f"?lat={latitude}&lon={longitude}&appid={api_key}&units=metric"
    )


def _build_air_url(latitude, longitude, api_key):
    return (
        "https://api.openweathermap.org/data/2.5/air_pollution"
        f"?lat={latitude}&lon={longitude}&appid={api_key}"
    )


def _build_geocode_url(place, api_key):
    return (
        "http://api.openweathermap.org/geo/1.0/direct"
        f"?q={place}&limit=1&appid={api_key}"
    )


def _build_geocode_candidates(place):
    words = [word for word in (place or "").split() if word]
    candidates = []

    for start_index in range(len(words)):
        candidate = " ".join(words[start_index:]).strip()
        if candidate and candidate not in candidates:
            candidates.append(candidate)

    return candidates


def _format_geocode_match(match, fallback_name):
    label_parts = [match.get("name"), match.get("state"), match.get("country")]
    label = ", ".join([part for part in label_parts if part])

    return {
        "lat": round(float(match["lat"]), 6),
        "lon": round(float(match["lon"]), 6),
        "name": label or fallback_name.title(),
    }


def geocode_place(place):
    api_key = _get_weather_api_key()
    normalized_place = (place or "").strip()

    if not normalized_place:
        raise ValueError("Area name is required.")

    if not api_key:
        return {
            "lat": 18.5204,
            "lon": 73.8567,
            "name": normalized_place.title(),
        }

    try:
        for candidate in _build_geocode_candidates(normalized_place):
            response = requests.get(_build_geocode_url(candidate, api_key), timeout=10)
            response.raise_for_status()
            payload = response.json()

            if payload:
                return _format_geocode_match(payload[0], candidate)

        raise ValueError("Location not found")
    except requests.HTTPError as error:
        current_app.logger.warning("Geocoding request failed for place=%s status=%s", normalized_place, error.response.status_code if error.response else None)
        raise ValueError("Location not found") from error
    except ValueError:
        raise
    except Exception as error:
        current_app.logger.warning("Geocoding failed for place=%s: %s", normalized_place, error)
        raise ValueError("API failed.") from error


def fetch_environment_data(city=None, latitude=None, longitude=None):
    api_key = _get_weather_api_key()

    if not api_key:
        payload = _build_demo_environment_payload()
        if city:
            payload["city"] = city.title()
            payload["source"] = f"demo-fallback:{city.lower()}"
        if latitude is not None and longitude is not None:
            payload["city"] = f"Lat {float(latitude):.2f}, Lon {float(longitude):.2f}"
            payload["source"] = "demo-fallback:coordinates"
        return payload

    default_latitude = 18.5204
    default_longitude = 73.8567
    request_latitude = latitude if latitude is not None else default_latitude
    request_longitude = longitude if longitude is not None else default_longitude

    try:
        weather_response = requests.get(
            _build_weather_url(
                latitude=request_latitude,
                longitude=request_longitude,
                city=city,
                api_key=api_key,
            ),
            timeout=10,
        )
        weather_response.raise_for_status()
        weather_data = weather_response.json()

        coordinates = weather_data.get("coord") or {}
        latitude = coordinates.get("lat", default_latitude)
        longitude = coordinates.get("lon", default_longitude)

        air_response = requests.get(_build_air_url(latitude, longitude, api_key), timeout=10)
        air_response.raise_for_status()
        air_data = air_response.json()

        air_entry = (air_data.get("list") or [{}])[0]
        humidity_value = weather_data.get("main", {}).get("humidity", 0)

        return {
            "source": "openweather-api",
            "city": (
                f"Lat {float(request_latitude):.2f}, Lon {float(request_longitude):.2f}"
                if latitude is not None and longitude is not None
                else weather_data.get("name") or (city.title() if city else "Pune")
            ),
            "air_quality": round(float((air_entry.get("main") or {}).get("aqi", 0)), 2),
            "dust": round(float((air_entry.get("components") or {}).get("pm2_5", 0)), 2),
            "humidity": round(float(humidity_value), 2),
            "temperature": round(float(weather_data.get("main", {}).get("temp", 0)), 2),
            "pollen": 0,
            "mold_spores": round(float(humidity_value), 2),
        }
    except requests.HTTPError as error:
        status_code = error.response.status_code if error.response else None
        current_app.logger.warning(
            "OpenWeather request failed for city=%s lat=%s lon=%s status=%s",
            city,
            latitude,
            longitude,
            status_code,
        )
        if city and status_code == 404:
            raise ValueError(f"City '{city}' was not found.") from error
        if latitude is not None and longitude is not None:
            raise ValueError("Unable to fetch environment data for the selected coordinates.") from error
        raise
    except Exception as error:
        current_app.logger.warning(
            "Environment API failed for city=%s lat=%s lon=%s: %s",
            city,
            latitude,
            longitude,
            error,
        )
        if city:
            raise ValueError(f"Unable to fetch environment data for '{city}'.") from error
        if latitude is not None and longitude is not None:
            raise ValueError("Unable to fetch environment data for the selected coordinates.") from error
        return _build_demo_environment_payload()


def store_environment_snapshot(payload, fetch_reason="manual"):
    prediction = predict_allergy_risk(payload)
    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        INSERT INTO environment_api_history (
            source,
            fetch_reason,
            air_quality,
            dust,
            humidity,
            temperature,
            pollen,
            mold_spores,
            risk_score,
            risk_label
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            payload.get("source", "demo-fallback"),
            fetch_reason,
            payload["air_quality"],
            payload["dust"],
            payload["humidity"],
            payload["temperature"],
            payload.get("pollen", 0),
            payload.get("mold_spores", 0),
            prediction["risk_score"],
            prediction["risk_label"],
        ),
    )
    mysql.connection.commit()
    snapshot_id = cursor.lastrowid
    cursor.close()
    return snapshot_id


def fetch_and_store_environment_snapshot(fetch_reason="manual"):
    try:
        payload = fetch_environment_data()
        snapshot_id = store_environment_snapshot(payload, fetch_reason=fetch_reason)
        current_app.logger.info(
            "Environment snapshot stored: id=%s source=%s fetch_reason=%s",
            snapshot_id,
            payload.get("source"),
            fetch_reason,
        )
        return {
            "ok": True,
            "snapshot_id": snapshot_id,
            "payload": payload,
        }
    except Exception as error:
        current_app.logger.warning("Environment snapshot fetch failed: %s", error)
        return {
            "ok": False,
            "error": str(error),
        }


def get_latest_environment_snapshot():
    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        SELECT
            id,
            source,
            fetch_reason,
            air_quality,
            dust,
            humidity,
            temperature,
            pollen,
            mold_spores,
            risk_score,
            risk_label,
            fetched_at
        FROM environment_api_history
        ORDER BY fetched_at DESC, id DESC
        LIMIT 1
        """
    )
    snapshot = cursor.fetchone()
    cursor.close()
    return snapshot


def get_environment_snapshot_history(limit=24):
    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        SELECT
            id,
            source,
            fetch_reason,
            air_quality,
            dust,
            humidity,
            temperature,
            pollen,
            mold_spores,
            risk_score,
            risk_label,
            fetched_at
        FROM environment_api_history
        ORDER BY fetched_at DESC, id DESC
        LIMIT %s
        """,
        (limit,),
    )
    snapshots = cursor.fetchall()
    cursor.close()
    return snapshots
