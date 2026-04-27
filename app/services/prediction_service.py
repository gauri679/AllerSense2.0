import pickle
from pathlib import Path

import joblib
import pandas as pd

import joblib
import numpy as np

# Load model ONCE (important)
model = joblib.load("allersense_ml_model.pkl")

MODEL_PATH = Path(__file__).resolve().parents[2] / "model" / "allergy_risk_model.pkl"
ROOT_DIR = Path(__file__).resolve().parents[2]
FEATURE_NAMES = ["air_quality", "humidity", "temperature", "dust"]
ALLERGEN_MODEL_SPECS = {
    "pollen": {
        "path": ROOT_DIR / "pollen_model.pkl",
        "features": ["dust", "humidity", "temp"],
    },
    "smoke": {
        "path": ROOT_DIR / "smoke_model.pkl",
        "features": ["dust", "humidity", "temp"],
    },
    "chemical": {
        "path": ROOT_DIR / "chemical_model.pkl",
        "features": ["dust", "humidity", "temp"],
    },
}
CLASS_BASE_SCORES = {
    "Low": 25,
    "Moderate": 60,
    "High": 90,
}
SENSITIVITY_OFFSETS = {
    "Low": -10,
    "Medium": 0,
    "High": 10,
}

_MODEL_CACHE = None
_ALLERGEN_MODEL_CACHE = {}

def predict_environmental_allergens(data):

    features = np.array([[
        data["pm25"],
        data["gas"],
        data["humidity"],
        data["temperature"]
    ]])

    result = model.predict(features)[0]

    def label(x):
        if x == 0:
            return "Low"
        elif x == 1:
            return "Moderate"
        else:
            return "High"

    return {
        "pollen": label(result[0]),
        "smoke": label(result[1]),
        "chemical": label(result[2])
    }

def normalize_sensitivity(profile=None):
    if not profile:
        return "Medium"

    value = profile.get("severity", "Medium")
    if value in {"Mild", "Low"}:
        return "Low"
    if value in {"Severe", "High"}:
        return "High"
    return "Medium"


def _clamp_score(value):
    return max(0, min(round(float(value), 2), 100))


def _label_from_score(score):
    if score >= 70:
        return "High"
    if score >= 40:
        return "Moderate"
    return "Low"


def _load_model():
    global _MODEL_CACHE

    if _MODEL_CACHE is not None:
        return _MODEL_CACHE

    if not MODEL_PATH.exists():
        return None

    with MODEL_PATH.open("rb") as model_file:
        _MODEL_CACHE = pickle.load(model_file)

    return _MODEL_CACHE


def _load_allergen_model(model_key):
    if model_key in _ALLERGEN_MODEL_CACHE:
        return _ALLERGEN_MODEL_CACHE[model_key]

    model_spec = ALLERGEN_MODEL_SPECS.get(model_key)
    if not model_spec or not model_spec["path"].exists():
        _ALLERGEN_MODEL_CACHE[model_key] = None
        return None

    try:
        _ALLERGEN_MODEL_CACHE[model_key] = joblib.load(model_spec["path"])
    except Exception:
        _ALLERGEN_MODEL_CACHE[model_key] = None

    return _ALLERGEN_MODEL_CACHE[model_key]


def _base_feature_values(sensor_data):
    return {
        "air_quality": float(sensor_data.get("air_quality", 0)),
        "humidity": float(sensor_data.get("humidity", 0)),
        "temperature": float(sensor_data.get("temperature", 0)),
        "dust": float(sensor_data.get("dust", 0)),
    }


def _build_feature_impacts(sensor_data):
    values = _base_feature_values(sensor_data)
    impacts = []

    if values["air_quality"] >= 180:
        impacts.append({"feature": "AQI", "severity": "high", "points": 34, "value": values["air_quality"]})
    elif values["air_quality"] >= 110:
        impacts.append({"feature": "AQI", "severity": "moderate", "points": 22, "value": values["air_quality"]})
    elif values["air_quality"] >= 70:
        impacts.append({"feature": "AQI", "severity": "watch", "points": 10, "value": values["air_quality"]})

    if values["dust"] >= 180:
        impacts.append({"feature": "Dust", "severity": "high", "points": 30, "value": values["dust"]})
    elif values["dust"] >= 110:
        impacts.append({"feature": "Dust", "severity": "moderate", "points": 18, "value": values["dust"]})
    elif values["dust"] >= 60:
        impacts.append({"feature": "Dust", "severity": "watch", "points": 9, "value": values["dust"]})

    if values["humidity"] >= 78:
        impacts.append({"feature": "Humidity", "severity": "high", "points": 18, "value": values["humidity"]})
    elif values["humidity"] >= 68:
        impacts.append({"feature": "Humidity", "severity": "moderate", "points": 10, "value": values["humidity"]})
    elif values["humidity"] <= 30:
        impacts.append({"feature": "Humidity", "severity": "high", "points": 14, "value": values["humidity"]})
    elif values["humidity"] <= 38:
        impacts.append({"feature": "Humidity", "severity": "moderate", "points": 8, "value": values["humidity"]})

    if values["temperature"] >= 35 or values["temperature"] <= 14:
        impacts.append({"feature": "Temperature", "severity": "high", "points": 12, "value": values["temperature"]})
    elif values["temperature"] >= 31 or values["temperature"] <= 18:
        impacts.append({"feature": "Temperature", "severity": "moderate", "points": 7, "value": values["temperature"]})

    impacts.sort(key=lambda item: item["points"], reverse=True)
    return impacts


def _derive_main_allergen(sensor_data, profile=None):
    impacts = _build_feature_impacts(sensor_data)
    if impacts:
        leader = impacts[0]["feature"]
        if leader == "AQI":
            return "Smoke / Air Pollution"
        if leader == "Humidity":
            return "Mold"
        return leader

    if profile and profile.get("allergens"):
        return profile["allergens"][0]
    return "Environment"


def _build_explanation(sensor_data, profile=None):
    impacts = _build_feature_impacts(sensor_data)
    sensitivity = normalize_sensitivity(profile)

    if not impacts:
        return {
            "explanation": "Low risk because AQI, dust, humidity, and temperature look fairly balanced.",
            "top_reasons": ["AQI and dust are stable right now."],
            "main_driver": "Environment",
        }

    top_reasons = []
    for impact in impacts[:2]:
        feature_name = impact["feature"]
        if feature_name == "AQI":
            top_reasons.append(f"high AQI ({impact['value']})")
        elif feature_name == "Dust":
            top_reasons.append(f"elevated dust ({impact['value']})")
        elif feature_name == "Humidity":
            top_reasons.append(f"uncomfortable humidity ({impact['value']}%)")
        else:
            top_reasons.append(f"temperature stress ({impact['value']}°C)")

    explanation = f"{' and '.join(top_reasons[:2]).capitalize()} are pushing the risk upward."
    if sensitivity == "High":
        explanation += " Your high sensitivity setting makes AllerSense more cautious."
    elif sensitivity == "Low":
        explanation += " Your low sensitivity setting softens the final risk slightly."

    return {
        "explanation": explanation,
        "top_reasons": top_reasons,
        "main_driver": _derive_main_allergen(sensor_data, profile),
    }


def _build_future_alert_message(risk_label, main_allergen):
    prefix = "Warning: " if risk_label in {"Moderate", "High"} else ""
    return f"{prefix}{risk_label} allergy risk predicted in the next hours, mainly from {main_allergen.lower()}."


def _build_smart_recommendations(sensor_data, risk_label, profile=None):
    sensitivity = normalize_sensitivity(profile)
    main_allergen = _derive_main_allergen(sensor_data, profile)
    selected_allergens = set(profile.get("allergens", [])) if profile else set()
    recommendations = []

    if main_allergen == "Smoke / Air Pollution":
        recommendations.append("Reduce outdoor time and keep windows closed while AQI stays elevated.")
    elif main_allergen == "Dust":
        recommendations.append("Clean soft surfaces and reduce indoor dust buildup in rooms you use most.")
    elif main_allergen == "Mold":
        recommendations.append("Dry damp areas quickly and improve ventilation where moisture stays trapped.")
    elif main_allergen == "Pollen":
        recommendations.append("Limit outdoor exposure during active pollen hours and change clothes after returning inside.")

    if risk_label == "High":
        recommendations.append("Delay long outdoor activity for the next few hours if possible.")
    elif risk_label == "Moderate":
        recommendations.append("Keep a low-trigger routine today and watch symptoms early.")
    else:
        recommendations.append("Conditions look manageable, so maintain your usual prevention routine.")

    if sensitivity == "High":
        recommendations.append("Because your sensitivity is high, respond early even to moderate changes.")
    elif sensitivity == "Low":
        recommendations.append("Your lower sensitivity setting allows normal caution unless conditions rise further.")

    if "Smoke / Air Pollution" in selected_allergens or (profile and profile.get("air_quality_sensitive")):
        recommendations.append("Check AQI again later today because air quality is part of your saved profile.")

    deduped = []
    for item in recommendations:
        if item not in deduped:
            deduped.append(item)

    return deduped[:4]


def _compute_direction(latest_value, baseline_value, threshold):
    difference = latest_value - baseline_value
    if difference >= threshold:
        return "Increasing"
    if difference <= -threshold:
        return "Decreasing"
    return "Stable"


def _predict_with_model(sensor_data):
    saved_payload = _load_model()
    if not saved_payload:
        return None

    feature_row = pd.DataFrame([_base_feature_values(sensor_data)])[saved_payload.get("feature_names", FEATURE_NAMES)]
    model = saved_payload["model"]
    predicted_label = model.predict(feature_row)[0]

    probabilities = None
    if hasattr(model, "predict_proba"):
        raw_probabilities = model.predict_proba(feature_row)[0]
        probabilities = dict(zip(model.classes_, raw_probabilities))

    return {
        "predicted_label": predicted_label,
        "probabilities": probabilities or {},
    }


def _fallback_prediction(sensor_data):
    impacts = _build_feature_impacts(sensor_data)
    score = sum(item["points"] for item in impacts[:3])
    score = _clamp_score(score + 10)
    label = _label_from_score(score)
    return {
        "predicted_label": label,
        "probabilities": {},
        "fallback_score": score,
    }


def _label_from_numeric_class(raw_value):
    try:
        numeric_value = int(raw_value)
    except (TypeError, ValueError):
        normalized = str(raw_value).strip().lower()
        if normalized in {"high", "moderate", "low"}:
            return normalized.capitalize()
        return "Low"

    if numeric_value >= 2:
        return "High"
    if numeric_value == 1:
        return "Moderate"
    return "Low"


def _build_allergen_feature_frame(data, features):
    base_row = {
        "dust": float(data.get("dust", 0)),
        "humidity": float(data.get("humidity", 0)),
        "temp": float(data.get("temperature", data.get("temp", 0))),
    }
    return pd.DataFrame([{feature: base_row.get(feature, 0) for feature in features}])


def _fallback_allergen_predictions(data):
    dust = float(data.get("dust", 0))
    humidity = float(data.get("humidity", 0))
    temperature = float(data.get("temperature", 0))

    pollen_percent = _clamp_score((temperature * 1.4) + ((100 - humidity) * 0.55))
    if pollen_percent > 70:
        pollen = "High"
    elif pollen_percent > 40:
        pollen = "Moderate"
    else:
        pollen = "Low"
    pollen_explanation = "Pollen increases in warm temperatures and moderate humidity"

    smoke_percent = _clamp_score((dust * 0.38) + (float(data.get("air_quality", 0)) * 0.22))
    if dust > 250:
        smoke = "High"
    elif dust > 150:
        smoke = "Moderate"
    else:
        smoke = "Low"
    smoke_explanation = "Smoke is derived from high PM2.5 (dust) concentration"

    chemical_percent = _clamp_score((dust * 0.32) + ((100 - humidity) * 0.48))
    if chemical_percent > 70:
        chemical = "High"
    elif chemical_percent > 40:
        chemical = "Moderate"
    else:
        chemical = "Low"
    chemical_explanation = "Low humidity allows harmful particles to remain suspended in air"

    return {
        "pollen_prediction": pollen,
        "pollen_percent": pollen_percent,
        "pollen_explanation": pollen_explanation,
        "smoke_prediction": smoke,
        "smoke_percent": smoke_percent,
        "smoke_explanation": smoke_explanation,
        "chemical_prediction": chemical,
        "chemical_percent": chemical_percent,
        "chemical_explanation": chemical_explanation,
        "model_source": "rule-fallback",
    }


def predict_environmental_allergens(data):
    model_outputs = {}

    for model_key in ("pollen", "smoke", "chemical"):
        model = _load_allergen_model(model_key)
        if not model:
            return _fallback_allergen_predictions(data)

        model_spec = ALLERGEN_MODEL_SPECS[model_key]
        feature_frame = _build_allergen_feature_frame(data, model_spec["features"])

        try:
            raw_prediction = model.predict(feature_frame)[0]
            predicted_label = _label_from_numeric_class(raw_prediction)

            probability_percent = 0
            if hasattr(model, "predict_proba"):
                probabilities = model.predict_proba(feature_frame)[0]
                probability_map = {
                    _label_from_numeric_class(class_value): probability
                    for class_value, probability in zip(model.classes_, probabilities)
                }
                probability_percent = _clamp_score(probability_map.get(predicted_label, max(probabilities, default=0)) * 100)
            else:
                probability_percent = {
                    "High": 82,
                    "Moderate": 58,
                    "Low": 28,
                }.get(predicted_label, 0)

            model_outputs[f"{model_key}_prediction"] = predicted_label
            model_outputs[f"{model_key}_percent"] = probability_percent
        except Exception:
            return _fallback_allergen_predictions(data)

    model_outputs["pollen_explanation"] = "Pollen increases in warm temperatures and moderate humidity"
    model_outputs["smoke_explanation"] = "Smoke is derived from high PM2.5 (dust) concentration"
    model_outputs["chemical_explanation"] = "Low humidity allows harmful particles to remain suspended in air"
    model_outputs["model_source"] = "ml-model"
    return model_outputs


def predict_future_environment(history_records, profile=None):
    if not history_records:
        return {
            "predicted_aqi": 0,
            "predicted_risk": "Low",
            "risk_score": 0,
            "trend_direction": "Stable",
            "trend_message": "No historical API data is available yet.",
            "explanation": "Future AQI and risk forecasting will appear after snapshots are collected.",
        }

    recent_records = history_records[:6]
    latest_record = recent_records[0]
    older_records = recent_records[1:] or recent_records

    average_air_quality = sum(item["air_quality"] for item in older_records) / len(older_records)
    average_dust = sum(item["dust"] for item in older_records) / len(older_records)
    average_humidity = sum(item["humidity"] for item in older_records) / len(older_records)
    average_temperature = sum(item["temperature"] for item in older_records) / len(older_records)

    forecast_payload = {
        "air_quality": max(0, round(latest_record["air_quality"] + ((latest_record["air_quality"] - average_air_quality) * 0.6), 2)),
        "dust": max(0, round(latest_record["dust"] + ((latest_record["dust"] - average_dust) * 0.45), 2)),
        "humidity": max(0, round(latest_record["humidity"] + ((latest_record["humidity"] - average_humidity) * 0.35), 2)),
        "temperature": max(0, round(latest_record["temperature"] + ((latest_record["temperature"] - average_temperature) * 0.35), 2)),
        "pollen": latest_record.get("pollen", 0),
        "mold_spores": latest_record.get("mold_spores", 0),
    }

    future_prediction = predict_allergy_risk(forecast_payload, profile)
    trend_direction = _compute_direction(latest_record["air_quality"], average_air_quality, threshold=8)

    if trend_direction == "Increasing":
        trend_message = "AQI and related exposure signals are trending upward compared with recent history."
    elif trend_direction == "Decreasing":
        trend_message = "AQI and related exposure signals are easing compared with recent history."
    else:
        trend_message = "AQI looks fairly steady compared with recent history."

    return {
        "predicted_aqi": round(forecast_payload["air_quality"], 2),
        "predicted_risk": future_prediction["risk_label"],
        "risk_score": future_prediction["risk_score"],
        "trend_direction": trend_direction,
        "trend_message": trend_message,
        "explanation": future_prediction["explanation"],
        "future_alert_message": future_prediction["future_alert_message"],
    }


def predict_allergy_risk(sensor_data, profile=None):
    if not sensor_data:
        return {
            "risk_score": 0,
            "risk_label": "Low",
            "future_alert_message": "Low allergy risk predicted in the next hours.",
            "model_source": "empty-input",
            "sensitivity": normalize_sensitivity(profile),
            "explanation": "No recent data is available yet.",
            "top_reasons": [],
            "main_allergen": "Environment",
            "smart_recommendations": [],
            "pollen_prediction": "--",
            "pollen_percent": 0,
            "pollen_explanation": "No recent pollen prediction data is available yet.",
            "smoke_prediction": "--",
            "smoke_percent": 0,
            "smoke_explanation": "No recent smoke prediction data is available yet.",
            "chemical_prediction": "--",
            "chemical_percent": 0,
            "chemical_explanation": "No recent chemical prediction data is available yet.",
        }

    model_result = _predict_with_model(sensor_data)
    if not model_result:
        model_result = _fallback_prediction(sensor_data)
        model_source = "fallback"
    else:
        model_source = "ml-model"

    sensitivity = normalize_sensitivity(profile)
    probabilities = model_result.get("probabilities", {})

    if probabilities:
        base_score = sum(
            probabilities.get(label, 0) * CLASS_BASE_SCORES[label]
            for label in CLASS_BASE_SCORES
        )
    else:
        base_score = model_result.get("fallback_score", CLASS_BASE_SCORES[model_result["predicted_label"]])

    adjusted_score = base_score + SENSITIVITY_OFFSETS[sensitivity]
    if profile and profile.get("air_quality_sensitive") and float(sensor_data.get("air_quality", 0)) >= 100:
        adjusted_score += 6

    risk_score = _clamp_score(adjusted_score)
    risk_label = _label_from_score(risk_score)
    explanation_bundle = _build_explanation(sensor_data, profile)
    main_allergen = explanation_bundle["main_driver"]
    environmental_predictions = predict_environmental_allergens(sensor_data)

    return {
        "risk_score": risk_score,
        "risk_label": risk_label,
        "future_alert_message": _build_future_alert_message(risk_label, main_allergen),
        "model_source": model_source,
        "sensitivity": sensitivity,
        "explanation": explanation_bundle["explanation"],
        "top_reasons": explanation_bundle["top_reasons"],
        "main_allergen": main_allergen,
        "smart_recommendations": _build_smart_recommendations(sensor_data, risk_label, profile),
        "pollen_prediction": environmental_predictions["pollen_prediction"],
        "pollen_percent": environmental_predictions["pollen_percent"],
        "pollen_explanation": environmental_predictions["pollen_explanation"],
        "smoke_prediction": environmental_predictions["smoke_prediction"],
        "smoke_percent": environmental_predictions["smoke_percent"],
        "smoke_explanation": environmental_predictions["smoke_explanation"],
        "chemical_prediction": environmental_predictions["chemical_prediction"],
        "chemical_percent": environmental_predictions["chemical_percent"],
        "chemical_explanation": environmental_predictions["chemical_explanation"],
    }
