def _severity_offset(profile):
    if not profile:
        return 0

    severity = profile.get("severity", "Medium")
    if severity in {"High", "Severe"}:
        return -10
    if severity in {"Low", "Mild"}:
        return 10
    return 0


def get_dust_status(dust_value):
    dust_value = float(dust_value or 0)

    if dust_value >= 250:
        return {"label": "High", "level": "high"}
    if dust_value >= 150:
        return {"label": "Moderate", "level": "moderate"}
    return {"label": "Low", "level": "low"}


def get_pollen_status(reading_value, profile=None):
    offset = _severity_offset(profile)
    pollen_value = float(reading_value or 0)

    if pollen_value >= 80 + offset:
        return {"label": "High", "level": "high"}
    if pollen_value >= 55 + offset:
        return {"label": "Moderate", "level": "moderate"}
    return {"label": "Low", "level": "low"}


def get_mold_spore_status(mold_value):
    mold_value = float(mold_value or 0)

    if mold_value >= 120:
        return {"label": "High", "level": "high"}
    if mold_value >= 60:
        return {"label": "Moderate", "level": "moderate"}
    return {"label": "Low", "level": "low"}


def get_air_quality_alert_status(reading_value, profile):
    offset = _severity_offset(profile)
    air_value = float(reading_value or 0)
    moderate_threshold = 101 + max(offset * 2, -20)
    high_threshold = 175 + max(offset * 2, -20)

    if air_value >= high_threshold:
        return {"label": "High", "level": "high"}
    if air_value >= moderate_threshold:
        return {"label": "Moderate", "level": "moderate"}
    return {"label": "Low", "level": "low"}

def _build_allergen_trigger(label, level, value, metric_name, recommendation):
    return {
        "allergen": label,
        "level": level,
        "value": value,
        "metric_name": metric_name,
        "recommendation": recommendation,
    }


def get_profile_allergen_alerts(reading, profile):
    if not reading or not profile:
        return []

    selected_allergens = set(profile.get("allergens", []))
    allergen_alerts = []

    pollen_status = get_pollen_status(reading.get("pollen", 0), profile)
    dust_status = get_dust_status(reading.get("dust", 0))
    mold_spore_status = get_mold_spore_status(reading.get("mold_spores", 0))
    air_quality_status = get_air_quality_alert_status(reading.get("air_quality", 0), profile)

    if "Pollen" in selected_allergens and pollen_status["label"] in {"Moderate", "High"}:
        allergen_alerts.append(
            _build_allergen_trigger(
                "Pollen",
                pollen_status["label"],
                reading.get("pollen", 0),
                "Pollen",
                "Limit outdoor exposure and rinse off pollen after coming indoors.",
            )
        )

    if "Dust" in selected_allergens and dust_status["label"] in {"Moderate", "High"}:
        allergen_alerts.append(
            _build_allergen_trigger(
                "Dust",
                dust_status["label"],
                reading.get("dust", 0),
                "Dust",
                "Reduce indoor dust exposure and clean high-contact surfaces.",
            )
        )

    if "Mold" in selected_allergens and mold_spore_status["label"] in {"Moderate", "High"}:
        allergen_alerts.append(
            _build_allergen_trigger(
                "Mold",
                mold_spore_status["label"],
                reading.get("mold_spores", 0),
                "Mold Spores",
                "Control indoor moisture and improve air circulation in damp areas.",
            )
        )

    if (
        "Smoke / Air Pollution" in selected_allergens
        or profile.get("air_quality_sensitive")
    ) and air_quality_status["label"] in {"Moderate", "High"}:
        allergen_alerts.append(
            _build_allergen_trigger(
                "Smoke / Air Pollution",
                air_quality_status["label"],
                reading.get("air_quality", 0),
                "Air Quality",
                "Monitor AQI closely and reduce outdoor exposure while pollution stays elevated.",
            )
        )

    return allergen_alerts


def build_alert(reading, prediction, profile=None):
    if not reading or not prediction:
        return {
            "level": "Unknown",
            "message": "No sensor data available yet.",
            "focus_areas": [],
        }

    if profile:
        allergen_alerts = get_profile_allergen_alerts(reading, profile)
        if allergen_alerts:
            highest_level = "High" if any(item["level"] == "High" for item in allergen_alerts) else "Moderate"
            focus_areas = [item["allergen"] for item in allergen_alerts]
            if len(allergen_alerts) == 1:
                trigger = allergen_alerts[0]
                return {
                    "level": trigger["level"],
                    "message": (
                        f"{trigger['allergen']} is in the {trigger['level'].lower()} range for your profile. "
                        f"{trigger['recommendation']}"
                    ),
                    "focus_areas": focus_areas,
                }

            return {
                "level": highest_level,
                "message": (
                    "Multiple selected environmental allergens are elevated for your profile. "
                    "Review the highlighted triggers and reduce exposure where possible."
                ),
                "focus_areas": focus_areas,
            }

        return {
            "level": "Low",
            "message": "Current environmental readings look stable for the allergens you selected.",
            "focus_areas": [],
        }

    return {
        "level": prediction["risk_label"],
        "message": "Current environment risk is based on the latest allergen reading values.",
        "focus_areas": [],
    }
