from datetime import datetime

from app.services.prediction_service import predict_allergy_risk


DEFAULT_INTERVAL_MINUTES = 5


def _safe_average(values):
    if not values:
        return 0
    return round(sum(values) / len(values), 2)


def _prepare_readings(readings, profile=None, limit=24):
    selected = list(reversed(readings[:limit]))
    prepared = []

    for reading in selected:
        prediction = predict_allergy_risk(reading, profile)
        prepared.append(
            {
                **reading,
                "risk_label": prediction["risk_label"],
                "risk_score": prediction["risk_score"],
            }
        )

    return prepared


def build_historical_chart_payload(readings, profile=None, limit=24):
    prepared = _prepare_readings(readings, profile=profile, limit=limit)
    labels = [
        reading["created_at"].strftime("%d %b %H:%M") if reading.get("created_at") else "--"
        for reading in prepared
    ]

    metrics = {
        "dust": [float(reading.get("dust", 0)) for reading in prepared],
        "air_quality": [float(reading.get("air_quality", 0)) for reading in prepared],
        "temperature": [float(reading.get("temperature", 0)) for reading in prepared],
    }

    stats = {}
    for metric_name, values in metrics.items():
        stats[metric_name] = {
            "min": round(min(values), 2) if values else 0,
            "max": round(max(values), 2) if values else 0,
            "average": _safe_average(values),
        }

    return {
        "labels": labels,
        "metrics": metrics,
        "stats": stats,
        "entries": prepared,
    }


def _least_squares_prediction(values, steps=2):
    if not values:
        return [0 for _ in range(steps)]

    if len(values) == 1:
        return [round(values[0], 2) for _ in range(steps)]

    x_values = list(range(len(values)))
    x_mean = sum(x_values) / len(x_values)
    y_mean = sum(values) / len(values)

    numerator = sum((x - x_mean) * (y - y_mean) for x, y in zip(x_values, values))
    denominator = sum((x - x_mean) ** 2 for x in x_values) or 1
    slope = numerator / denominator
    intercept = y_mean - (slope * x_mean)

    predictions = []
    start_x = len(values)
    for step in range(steps):
        predicted_value = intercept + (slope * (start_x + step))
        predictions.append(round(max(predicted_value, 0), 2))

    return predictions


def detect_trend(values):
    if len(values) < 4:
        return "Stable"

    recent = values[-3:]
    earlier = values[:-3]
    recent_avg = sum(recent) / len(recent)
    earlier_avg = sum(earlier) / len(earlier) if earlier else recent_avg
    difference = recent_avg - earlier_avg

    if difference >= 5:
        return "Increasing"
    if difference <= -5:
        return "Decreasing"
    return "Stable"


def classify_future_risk(predicted_dust, predicted_aqi):
    score = (predicted_dust * 0.45) + (predicted_aqi * 0.35)

    if score >= 180:
        return "High"
    if score >= 110:
        return "Moderate"
    return "Low"


def build_prediction_payload(readings, profile=None, limit=12):
    prepared = _prepare_readings(readings, profile=profile, limit=limit)
    dust_values = [float(item.get("dust", 0)) for item in prepared]
    aqi_values = [float(item.get("air_quality", 0)) for item in prepared]
    risk_scores = [float(item.get("risk_score", 0)) for item in prepared]

    predicted_dust = _least_squares_prediction(dust_values, steps=2)
    predicted_aqi = _least_squares_prediction(aqi_values, steps=2)

    future_risk = classify_future_risk(
        predicted_dust[-1] if predicted_dust else 0,
        predicted_aqi[-1] if predicted_aqi else 0,
    )

    score_trend = detect_trend(risk_scores)
    trend_message = {
        "Increasing": "Risk likely to increase in next hours.",
        "Decreasing": "Risk likely to decrease in next hours.",
        "Stable": "Risk likely to remain fairly stable in next hours.",
    }[score_trend]

    return {
        "future_risk": future_risk,
        "dust_trend": detect_trend(dust_values),
        "aqi_trend": detect_trend(aqi_values),
        "risk_trend": score_trend,
        "trend_message": trend_message,
        "predicted_dust_next_2h": predicted_dust,
        "predicted_aqi_next_2h": predicted_aqi,
        "historical_risk_scores": risk_scores,
        "labels": [
            item["created_at"].strftime("%H:%M") if item.get("created_at") else "--"
            for item in prepared
        ],
    }


def build_health_insights(readings, profile=None, limit=48):
    prepared = _prepare_readings(readings, profile=profile, limit=limit)
    if not prepared:
        return {
            "daily_exposure_summary": "No reading data has been recorded yet.",
            "high_risk_duration_minutes": 0,
            "main_allergen": "Environment",
            "recommendations": ["Add readings throughout the day to unlock health insights."],
        }

    high_risk_count = sum(1 for item in prepared if item["risk_label"] == "High")
    moderate_risk_count = sum(1 for item in prepared if item["risk_label"] == "Moderate")
    high_risk_duration_minutes = high_risk_count * DEFAULT_INTERVAL_MINUTES

    dust_average = _safe_average([float(item.get("dust", 0)) for item in prepared])
    aqi_average = _safe_average([float(item.get("air_quality", 0)) for item in prepared])
    main_allergen = "Dust" if dust_average >= aqi_average else "Smoke / Air Pollution"

    if high_risk_count:
        summary = (
            f"You spent about {high_risk_duration_minutes} minutes in high-risk conditions today, "
            f"with {main_allergen.lower()} as the main trigger."
        )
    elif moderate_risk_count:
        summary = f"Today's exposure stayed mostly moderate, with {main_allergen.lower()} leading the risk profile."
    else:
        summary = "Today's exposure stayed mostly low and manageable."

    recommendations = []
    if main_allergen == "Dust":
        recommendations.append("Keep surfaces, curtains, and bedding cleaner to lower dust buildup.")
    else:
        recommendations.append("Reduce outdoor exposure when AQI rises and improve indoor air circulation.")

    if high_risk_duration_minutes >= 30:
        recommendations.append("Plan more frequent breaks from the trigger environment during high-risk periods.")
    else:
        recommendations.append("Continue tracking conditions through the day to catch spikes early.")

    if profile and profile.get("air_quality_sensitive"):
        recommendations.append("Your profile marks AQI sensitivity, so review air quality before outdoor plans.")

    return {
        "daily_exposure_summary": summary,
        "high_risk_duration_minutes": high_risk_duration_minutes,
        "main_allergen": main_allergen,
        "recommendations": recommendations,
    }


def serialize_alerts(alerts):
    serialized = []
    for alert in alerts:
        created_at = alert.get("created_at")
        if isinstance(created_at, datetime):
            created_value = created_at.strftime("%d %b %Y %H:%M")
        else:
            created_value = str(created_at) if created_at else "--"

        serialized.append(
            {
                "id": alert["id"],
                "reading_id": alert["reading_id"],
                "alert_level": alert["alert_level"],
                "message": alert["message"],
                "created_at": created_value,
            }
        )

    return serialized
