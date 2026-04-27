from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for

from app.services.api_data_service import (
    get_environment_snapshot_history,
    get_latest_environment_snapshot,
)
from app.services.alert_service import (
    build_alert,
    get_dust_status,
    get_mold_spore_status,
    get_pollen_status,
    get_profile_allergen_alerts,
)
from app.services.dashboard_insights_service import (
    build_health_insights,
    build_historical_chart_payload,
    build_prediction_payload,
    serialize_alerts,
)
from app.services.email_service import send_test_email
from app.services.prediction_service import predict_allergy_risk, predict_future_environment
from app.services.profile_service import get_user_profile, is_profile_complete
from app.services.report_service import create_csv_response
from app.services.sensor_service import (
    delete_sensor_reading,
    get_latest_reading,
    get_reading_by_id,
    get_reading_history,
    get_user_alert_history,
    get_user_contact,
    insert_sensor_reading,
    update_sensor_reading,
)


dashboard_bp = Blueprint("dashboard", __name__)

PROFILE_IMAGE_MAP = {
    "Pollen": "pollen-allergy.svg",
    "Dust": "dust-allergy.svg",
    "Mold": "mold-allergy.svg",
    "Smoke / Air Pollution": "air-quality-allergy.svg",
}


def require_authenticated_user():
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))

    return None


def require_completed_profile():
    auth_redirect = require_authenticated_user()
    if auth_redirect:
        return auth_redirect

    if not is_profile_complete(session["user_id"]):
        session["profile_completed"] = False
        flash("Please complete your allergy profile before using the dashboard.", "error")
        return redirect(url_for("profile.setup"))

    session["profile_completed"] = True
    return None


def parse_sensor_form(form_data):
    try:
        return {
            "pollen": float(form_data.get("pollen", 0)),
            "dust": float(form_data.get("dust", 0)),
            "air_quality": float(form_data.get("air_quality", 0)),
            "mold_spores": float(form_data.get("mold_spores", 0)),
            "humidity": float(form_data.get("humidity", 0)),
            "temperature": float(form_data.get("temperature", 0)),
        }, None
    except (TypeError, ValueError):
        return None, "Please enter valid numbers for all environmental fields."


def enrich_readings_with_risk(readings, profile=None):
    enriched_readings = []

    for reading in readings:
        prediction = predict_allergy_risk(reading, profile)
        reading["risk"] = prediction["risk_label"]
        reading["risk_score"] = prediction["risk_score"]
        enriched_readings.append(reading)

    return enriched_readings


def build_risk_summary(readings):
    if not readings:
        return {
            "total_readings": 0,
            "latest_risk_level": "No Data",
            "high_risk_count": 0,
            "moderate_risk_count": 0,
            "environment_status": "No Data",
        }

    return {
        "total_readings": len(readings),
        "latest_risk_level": readings[0]["risk"],
        "high_risk_count": sum(1 for reading in readings if reading["risk"] == "High"),
        "moderate_risk_count": sum(1 for reading in readings if reading["risk"] == "Moderate"),
        "environment_status": get_air_quality_status(readings[0]["air_quality"])["label"],
    }


def build_trend_data(readings):
    ordered_readings = list(reversed(readings[-12:]))

    return {
        "labels": [reading["created_at"].strftime("%d %b %H:%M") for reading in ordered_readings],
        "pollen": [reading["pollen"] for reading in ordered_readings],
        "dust": [reading["dust"] for reading in ordered_readings],
        "air_quality": [reading["air_quality"] for reading in ordered_readings],
        "mold_spores": [reading["mold_spores"] for reading in ordered_readings],
        "humidity": [reading["humidity"] for reading in ordered_readings],
        "temperature": [reading["temperature"] for reading in ordered_readings],
    }


def build_trend_insight(readings):
    if len(readings) < 2:
        return {
            "direction": "Stable",
            "message": "More readings are needed before AllerSense can detect a clear trend.",
        }

    recent_scores = [reading["risk_score"] for reading in readings[:3]]
    previous_scores = [reading["risk_score"] for reading in readings[3:6]]

    recent_average = sum(recent_scores) / len(recent_scores)
    previous_average = sum(previous_scores) / len(previous_scores) if previous_scores else recent_average
    difference = recent_average - previous_average

    if difference >= 6:
        return {
            "direction": "Increasing",
            "message": "Recent readings show allergy risk is increasing compared with earlier readings.",
        }
    if difference <= -6:
        return {
            "direction": "Decreasing",
            "message": "Recent readings show allergy risk is decreasing compared with earlier readings.",
        }
    return {
        "direction": "Stable",
        "message": "Recent readings look fairly steady right now.",
    }


def build_daily_summary(reading, prediction, profile=None):
    if not reading or not prediction:
        return {
            "overall_risk": "No Data",
            "main_allergen": "Environment",
            "advice": "Add a reading to generate a daily summary.",
        }

    main_allergen = prediction.get("main_allergen") or (profile.get("allergens", ["Environment"])[0] if profile else "Environment")
    advice = prediction.get("smart_recommendations", ["Keep your normal prevention routine."])[0]

    return {
        "overall_risk": prediction["risk_label"],
        "main_allergen": main_allergen,
        "advice": advice,
    }


def build_automation_summary(snapshot, forecast):
    if not snapshot:
        return {
            "status": "Waiting",
            "message": "Automatic API collection has not stored any snapshots yet.",
        }

    return {
        "status": "Active",
        "message": (
            f"Latest API snapshot came from {snapshot['source']} at {snapshot['fetched_at']}. "
            f"Future AQI is projected around {forecast['predicted_aqi']} with {forecast['predicted_risk'].lower()} risk."
        ),
    }


def get_air_quality_status(value):
    if value >= 301:
        return {"label": "Hazardous", "level": "hazardous"}
    if value >= 201:
        return {"label": "Very Unhealthy", "level": "very-unhealthy"}
    if value >= 151:
        return {"label": "Unhealthy", "level": "unhealthy"}
    if value >= 101:
        return {"label": "Unhealthy for Sensitive Groups", "level": "sensitive"}
    if value >= 51:
        return {"label": "Moderate", "level": "moderate"}
    return {"label": "Good", "level": "good"}


def build_environment_overview(reading, prediction, profile=None, alert=None):
    if not reading or not prediction:
        return {
            "headline": "No live environment data yet",
            "description": "Add a reading to view environment health overview and recommendations.",
            "recommendation": "Start by entering the latest environmental allergen readings.",
        }

    air_quality_status = get_air_quality_status(reading["air_quality"])
    monitored_allergens = set(profile.get("allergens", [])) if profile else set()
    focus_areas = alert.get("focus_areas", []) if alert else []
    focus_label = ", ".join(focus_areas[:2]).lower() if focus_areas else None
    effective_level = alert["level"] if profile and alert else prediction["risk_label"]

    if focus_label:
        headline_prefix = f"{focus_label.title()} needs attention"
        description_prefix = (
            f"Current readings are affecting the environmental triggers most relevant to your profile: {focus_label}."
        )
    elif monitored_allergens:
        headline_prefix = "Profile-aware environment summary"
        description_prefix = "The latest insight is filtered to match your saved environmental sensitivities."
    else:
        headline_prefix = None
        description_prefix = None

    if effective_level == "High" or (
        not profile and air_quality_status["level"] in {"unhealthy", "very-unhealthy", "hazardous"}
    ):
        return {
            "headline": headline_prefix or "Environment needs attention",
            "description": description_prefix or "Current conditions may strongly affect allergy-sensitive users.",
            "recommendation": (
                "Reduce outdoor exposure, improve indoor air quality, and avoid your strongest triggers."
                if not focus_label
                else f"Reduce exposure to {focus_label} and strengthen indoor protection where possible."
            ),
        }

    if effective_level == "Moderate" or (
        not profile and air_quality_status["level"] in {"moderate", "sensitive"}
    ):
        return {
            "headline": headline_prefix or "Environment is watchful",
            "description": description_prefix or "Conditions are manageable but may affect sensitive groups.",
            "recommendation": (
                "Keep rooms clean, ventilate carefully, and limit avoidable trigger exposure."
                if not focus_label
                else f"Keep the space clean and reduce contact with {focus_label} triggers where possible."
            ),
        }

    return {
        "headline": headline_prefix or "Environment looks stable",
        "description": description_prefix or "Current conditions appear comfortable for most users.",
        "recommendation": (
            "Maintain your clean-air and low-trigger routines to keep things steady."
            if not monitored_allergens
            else "Maintain the routines that help you avoid your selected environmental triggers."
        ),
    }


def get_profile_priority_tags(profile):
    if not profile:
        return ["general"]

    priorities = []
    allergens = set(profile.get("allergens", []))

    if allergens.intersection({"Dust", "Mold"}):
        priorities.append("dust")
    if "Pollen" in allergens:
        priorities.append("pollen")
    if allergens.intersection({"Smoke / Air Pollution", "Mold"}) or profile.get("air_quality_sensitive"):
        priorities.append("air_quality")
    if "Mold" in allergens:
        priorities.append("humidity")
    if not priorities:
        priorities.append("general")

    ordered = []
    for item in priorities:
        if item not in ordered:
            ordered.append(item)
    return ordered


def build_personalized_dashboard_context(profile, reading, prediction, alert, air_quality):
    priorities = get_profile_priority_tags(profile)
    allergens = profile.get("allergens", []) if profile else []
    top_allergen = allergens[0] if allergens else "Environment"
    top_priority = priorities[0] if priorities else "general"
    dust_status = get_dust_status(reading["dust"]) if reading else {"label": "Low", "level": "low"}
    mold_spore_status = get_mold_spore_status(reading["mold_spores"]) if reading else {"label": "Low", "level": "low"}

    metric_definitions = {
        "pollen": {
            "label": "Pollen",
            "value": reading["pollen"] if reading else "--",
            "note": "Outdoor allergen pressure",
            "icon": "PL",
            "highlight": bool(reading and get_pollen_status(reading["pollen"], profile)["label"] in {"Moderate", "High"}),
        },
        "dust": {
            "label": "Dust",
            "value": reading["dust"] if reading else "--",
            "note": f"{dust_status['label']} dust level" if reading else "Indoor particle activity",
            "icon": "DU",
            "highlight": bool(reading and dust_status["label"] in {"Moderate", "High"}),
        },
        "air_quality": {
            "label": "Air Quality",
            "value": reading["air_quality"] if reading else "--",
            "note": air_quality["label"] if air_quality else "AQI status",
            "icon": "AQ",
            "highlight": bool(reading and reading["air_quality"] >= 101),
        },
        "mold_spores": {
            "label": "Mold Spores",
            "value": reading["mold_spores"] if reading else "--",
            "note": f"{mold_spore_status['label']} mold spore level" if reading else "Indoor spore activity",
            "icon": "MO",
            "highlight": bool(reading and mold_spore_status["label"] in {"Moderate", "High"}),
        },
        "humidity": {
            "label": "Humidity",
            "value": reading["humidity"] if reading else "--",
            "note": "Moisture and mold conditions",
            "icon": "HU",
            "highlight": bool(reading and reading["humidity"] >= 70),
        },
        "temperature": {
            "label": "Temperature",
            "value": reading["temperature"] if reading else "--",
            "note": "Climate comfort level",
            "icon": "TP",
            "highlight": bool(reading and reading["temperature"] >= 32),
        },
    }

    priority_metric_order = {
        "dust": ["dust", "mold_spores", "air_quality", "humidity"],
        "pollen": ["pollen", "air_quality", "temperature", "humidity"],
        "air_quality": ["air_quality", "dust", "mold_spores", "humidity"],
        "humidity": ["mold_spores", "humidity", "air_quality", "temperature"],
        "general": ["air_quality", "pollen", "dust", "mold_spores"],
    }
    ordered_metric_keys = []
    for priority in priorities:
        for metric_key in priority_metric_order.get(priority, []):
            if metric_key not in ordered_metric_keys:
                ordered_metric_keys.append(metric_key)
    if not ordered_metric_keys:
        ordered_metric_keys = priority_metric_order["general"]

    primary_metrics = [metric_definitions[key] for key in ordered_metric_keys]

    headline_map = {
        "dust": "Your Dust and Indoor Trigger Dashboard",
        "pollen": "Your Personalized Pollen Monitoring Center",
        "air_quality": "Your Air Quality Safety Dashboard",
        "humidity": "Your Indoor Environment Monitoring Dashboard",
        "general": "Your Personalized AllerSense Dashboard",
    }

    summary_map = {
        "dust": f"Dust-related indoor triggers are prioritized today, and the current dust level is {dust_status['label'].lower()}, so dust, mold, and air conditions appear first.",
        "pollen": "Pollen-related signals are leading your dashboard today so you can respond earlier to outdoor trigger changes.",
        "air_quality": "Air quality is prioritized for your profile, so AQI and smoke-related guidance appear first.",
        "humidity": "Humidity and air quality are emphasized for your profile because moisture and indoor conditions can affect allergen buildup.",
        "general": "Your dashboard is organized around the environmental triggers saved in your allergy profile.",
    }

    primary_concern_map = {
        "dust": f"Indoor particle triggers are your primary concern today, and dust is currently {dust_status['label'].lower()}.",
        "pollen": "Pollen is your primary concern today.",
        "air_quality": "Air quality is your primary concern today.",
        "humidity": "Indoor moisture conditions are your primary concern today.",
        "general": "Your saved environmental profile is guiding this dashboard today.",
    }

    insight_map = {
        "dust": "Dust and mold spores should stay on your radar because your saved profile prioritizes indoor environmental triggers.",
        "pollen": "Your current environment may trigger pollen-related discomfort if outdoor pollen levels continue to rise.",
        "air_quality": "Air quality should be monitored closely based on your profile and smoke sensitivity.",
        "humidity": "Humidity, mold spores, and indoor air conditions should be watched together to reduce allergen buildup.",
        "general": "Your current environment is being filtered through the allergens you selected during onboarding.",
    }

    recommendation_sets = {
        "dust": [
            "Reduce dust accumulation in bedrooms, curtains, and soft surfaces.",
            "Watch mold-prone areas when indoor air feels damp or stale.",
            "Use clean-air routines when indoor particles or stale air begin to build.",
        ],
        "pollen": [
            "Limit exposure during high pollen periods and change clothes after outdoor visits.",
            "Keep windows controlled when outdoor pollen is active.",
        ],
        "air_quality": [
            "Monitor AQI closely and reduce outdoor exposure during poor air conditions.",
            "Use a cleaner indoor air routine when pollution or smoke values rise.",
            "Postpone prolonged exposure during moderate or high AQI conditions.",
        ],
        "humidity": [
            "Keep humidity in a comfortable range to reduce damp indoor trigger buildup.",
            "Dry damp areas quickly and improve airflow where moisture stays trapped.",
            "Watch mold spore readings closely when humidity remains elevated.",
        ],
        "general": [
            "Keep your usual low-trigger routines steady and review alerts early.",
            "Use the latest environmental values to plan safer exposure and activity.",
            "Review the profile-matched alerts section for the most relevant trigger changes.",
        ],
    }

    summary_cards = []
    for key in ordered_metric_keys[:3]:
        metric = metric_definitions[key]
        summary_cards.append(
            {
                "label": metric["label"],
                "value": metric["value"],
                "note": metric["note"],
                "icon": metric["icon"],
                "is_priority": True,
            }
        )

    summary_cards.append(
        {
            "label": "Predicted Risk",
            "value": f"{prediction['risk_score']}/100" if prediction else "No Data",
            "note": prediction["future_alert_message"] if prediction else "Awaiting prediction",
            "icon": "RS",
            "is_priority": False,
        }
    )

    focus_insights = []
    if prediction:
        focus_insights.append(
            {
                "title": "Explainable AI",
                "message": prediction.get("explanation", "Prediction details will appear here."),
            }
        )
    if alert and alert.get("focus_areas"):
        for focus_area in alert["focus_areas"][:3]:
            focus_insights.append(
                {
                    "title": f"{focus_area} Focus",
                    "message": f"Current readings suggest {focus_area.lower()} deserves closer attention for your profile.",
                }
            )

    if not focus_insights:
        focus_insights.append(
            {
                "title": "Profile Match",
                "message": "Current readings are filtered through your environmental sensitivities so you see the most relevant warnings first.",
            }
        )

    chart_definitions = {
        "pollen": {"title": "Pollen Trend", "tag": "Environment", "id": "pollenTrendChart"},
        "dust": {"title": "Dust Trend", "tag": "Environment", "id": "dustTrendChart"},
        "air_quality": {"title": "Air Quality Trend", "tag": "AQI", "id": "airQualityTrendChart"},
        "mold_spores": {"title": "Mold Spores Trend", "tag": "Indoor", "id": "moldSporesTrendChart"},
        "humidity": {"title": "Humidity Trend", "tag": "Indoor", "id": "humidityTrendChart"},
        "temperature": {"title": "Temperature Trend", "tag": "Climate", "id": "temperatureTrendChart"},
    }

    chart_priority_order = {
        "dust": ["dust", "mold_spores", "air_quality", "humidity"],
        "pollen": ["pollen", "air_quality", "temperature", "humidity"],
        "air_quality": ["air_quality", "dust", "mold_spores", "humidity"],
        "humidity": ["mold_spores", "humidity", "air_quality", "temperature"],
        "general": ["air_quality", "pollen", "dust", "mold_spores"],
    }
    visible_chart_keys = []
    for priority in priorities:
        for chart_key in chart_priority_order.get(priority, []):
            if chart_key not in visible_chart_keys:
                visible_chart_keys.append(chart_key)
    if not visible_chart_keys:
        visible_chart_keys = chart_priority_order["general"]

    chart_panels = []
    for index, key in enumerate(visible_chart_keys):
        panel = chart_definitions[key].copy()
        panel["is_priority"] = index < 2
        chart_panels.append(panel)

    return {
        "hero_title": headline_map[top_priority],
        "headline": primary_concern_map[top_priority],
        "summary": summary_map[top_priority],
        "symptom_message": insight_map[top_priority],
        "top_priority": top_priority,
        "top_allergen": top_allergen,
        "primary_metrics": primary_metrics,
        "summary_cards": summary_cards,
        "recommendations": prediction.get("smart_recommendations", recommendation_sets[top_priority]) if prediction else recommendation_sets[top_priority],
        "focus_insights": focus_insights,
        "hero_image": PROFILE_IMAGE_MAP.get(top_allergen, "air-quality-allergy.svg"),
        "chart_panels": chart_panels,
        "show_air_quality_section": "air_quality" in ordered_metric_keys,
        "show_background_metrics": False,
    }


@dashboard_bp.route("/dashboard")
def dashboard():
    profile_redirect = require_completed_profile()
    if profile_redirect:
        return profile_redirect

    profile = get_user_profile(session["user_id"])
    readings = enrich_readings_with_risk(get_reading_history(session["user_id"]), profile)
    reading = get_latest_reading(session["user_id"])
    prediction = predict_allergy_risk(reading, profile) if reading else None
    alert = build_alert(reading, prediction, profile) if reading else None
    active_notifications = get_profile_allergen_alerts(reading, profile) if reading and profile else []
    summary = build_risk_summary(readings)
    trend_data = build_trend_data(readings)
    trend_insight = build_trend_insight(readings)
    daily_summary = build_daily_summary(reading, prediction, profile)
    environment_snapshot = get_latest_environment_snapshot()
    environment_history = get_environment_snapshot_history(limit=12)
    ai_forecast = predict_future_environment(environment_history, profile)
    automation_summary = build_automation_summary(environment_snapshot, ai_forecast)
    air_quality = get_air_quality_status(reading["air_quality"]) if reading else None
    environment_overview = build_environment_overview(reading, prediction, profile, alert)
    personalized_dashboard = build_personalized_dashboard_context(
        profile,
        reading,
        prediction,
        alert,
        air_quality,
    )

    return render_template(
        "dashboard.html",
        reading=reading,
        readings=readings,
        prediction=prediction,
        alert=alert,
        summary=summary,
        trend_data=trend_data,
        air_quality=air_quality,
        trend_insight=trend_insight,
        daily_summary=daily_summary,
        environment_snapshot=environment_snapshot,
        ai_forecast=ai_forecast,
        automation_summary=automation_summary,
        environment_overview=environment_overview,
        profile=profile,
        personalized_dashboard=personalized_dashboard,
        active_notifications=active_notifications,
    )


@dashboard_bp.route("/history")
def history():
    profile_redirect = require_completed_profile()
    if profile_redirect:
        return profile_redirect

    profile = get_user_profile(session["user_id"])
    readings = enrich_readings_with_risk(get_reading_history(session["user_id"]), profile)
    summary = build_risk_summary(readings)

    return render_template("history.html", readings=readings, summary=summary)


@dashboard_bp.route("/history/export")
def export_history():
    profile_redirect = require_completed_profile()
    if profile_redirect:
        return profile_redirect

    profile = get_user_profile(session["user_id"])
    readings = enrich_readings_with_risk(get_reading_history(session["user_id"]), profile)
    rows = []

    for reading in readings:
        rows.append(
            {
                "pollen": reading["pollen"],
                "dust": reading["dust"],
                "air_quality": reading["air_quality"],
                "mold_spores": reading["mold_spores"],
                "humidity": reading["humidity"],
                "temperature": reading["temperature"],
                "risk_level": reading["risk"],
                "created_at": reading["created_at"],
            }
        )

    return create_csv_response(
        "allersense_sensor_history.csv",
        [
            "pollen",
            "dust",
            "air_quality",
            "mold_spores",
            "humidity",
            "temperature",
            "risk_level",
            "created_at",
        ],
        rows,
    )


@dashboard_bp.route("/readings/new", methods=["GET", "POST"])
def add_reading():
    profile_redirect = require_completed_profile()
    if profile_redirect:
        return profile_redirect

    if request.method == "POST":
        sensor_data, error = parse_sensor_form(request.form)
        if error:
            flash(error, "error")
            return render_template("reading_form.html", reading=request.form, form_mode="add")

        sensor_data["user_id"] = session["user_id"]
        insert_sensor_reading(sensor_data)
        flash("New environmental reading added successfully.", "success")
        return redirect(url_for("dashboard.history"))

    return render_template("reading_form.html", reading=None, form_mode="add")


@dashboard_bp.route("/readings/<int:reading_id>/edit", methods=["GET", "POST"])
def edit_reading(reading_id):
    profile_redirect = require_completed_profile()
    if profile_redirect:
        return profile_redirect

    reading = get_reading_by_id(session["user_id"], reading_id)
    if not reading:
        flash("Environmental reading not found.", "error")
        return redirect(url_for("dashboard.history"))

    if request.method == "POST":
        sensor_data, error = parse_sensor_form(request.form)
        if error:
            flash(error, "error")
            form_values = dict(request.form)
            form_values["id"] = reading_id
            form_values["created_at"] = reading["created_at"]
            return render_template("reading_form.html", reading=form_values, form_mode="edit")

        updated_rows = update_sensor_reading(reading_id, session["user_id"], sensor_data)
        if updated_rows:
            flash("Environmental reading updated successfully.", "success")
        else:
            flash("No changes were saved.", "error")
        return redirect(url_for("dashboard.history"))

    return render_template("reading_form.html", reading=reading, form_mode="edit")


@dashboard_bp.route("/readings/<int:reading_id>/delete", methods=["POST"])
def remove_reading(reading_id):
    profile_redirect = require_completed_profile()
    if profile_redirect:
        return profile_redirect

    deleted_rows = delete_sensor_reading(reading_id, session["user_id"])
    if deleted_rows:
        flash("Environmental reading deleted successfully.", "success")
    else:
        flash("Environmental reading not found.", "error")

    return redirect(url_for("dashboard.history"))


@dashboard_bp.route("/alerts")
def alerts():
    profile_redirect = require_completed_profile()
    if profile_redirect:
        return profile_redirect

    profile = get_user_profile(session["user_id"])
    reading = get_latest_reading(session["user_id"])
    prediction = predict_allergy_risk(reading, profile) if reading else None
    alert = build_alert(reading, prediction, profile) if reading else None

    return render_template("alerts.html", alert=alert, profile=profile)


@dashboard_bp.route("/dashboard/analytics")
def analytics_dashboard():
    profile_redirect = require_completed_profile()
    if profile_redirect:
        return profile_redirect

    profile = get_user_profile(session["user_id"])
    readings = get_reading_history(session["user_id"])
    analytics = build_historical_chart_payload(readings, profile=profile, limit=24)

    return render_template(
        "analytics_dashboard.html",
        analytics=analytics,
        profile=profile,
    )


@dashboard_bp.route("/dashboard/predictions")
def prediction_dashboard():
    profile_redirect = require_completed_profile()
    if profile_redirect:
        return profile_redirect

    profile = get_user_profile(session["user_id"])
    readings = get_reading_history(session["user_id"])
    prediction_data = build_prediction_payload(readings, profile=profile, limit=12)

    return render_template(
        "prediction_dashboard.html",
        prediction_data=prediction_data,
        profile=profile,
    )


@dashboard_bp.route("/dashboard/health-insights")
def health_insights_dashboard():
    profile_redirect = require_completed_profile()
    if profile_redirect:
        return profile_redirect

    profile = get_user_profile(session["user_id"])
    readings = get_reading_history(session["user_id"])
    insights = build_health_insights(readings, profile=profile, limit=48)

    return render_template(
        "health_insights_dashboard.html",
        insights=insights,
        profile=profile,
    )


@dashboard_bp.route("/dashboard/alert-history")
def alert_history_dashboard():
    profile_redirect = require_completed_profile()
    if profile_redirect:
        return profile_redirect

    alert_entries = get_user_alert_history(session["user_id"])

    return render_template(
        "alert_history_dashboard.html",
        alerts=serialize_alerts(alert_entries),
    )


@dashboard_bp.route("/debug/email-config")
def debug_email_config():
    profile_redirect = require_completed_profile()
    if profile_redirect:
        return profile_redirect

    password = current_app.config.get("MAIL_PASSWORD", "") or ""
    debug_values = {
        "MAIL_ENABLED": current_app.config.get("MAIL_ENABLED"),
        "MAIL_SERVER": current_app.config.get("MAIL_SERVER"),
        "MAIL_PORT": current_app.config.get("MAIL_PORT"),
        "MAIL_USERNAME": current_app.config.get("MAIL_USERNAME"),
        "MAIL_USE_TLS": current_app.config.get("MAIL_USE_TLS"),
        "MAIL_USE_SSL": current_app.config.get("MAIL_USE_SSL"),
        "MAIL_DEFAULT_SENDER": current_app.config.get("MAIL_DEFAULT_SENDER"),
        "MAIL_PASSWORD_STATUS": "loaded" if password else "missing",
        "MAIL_PASSWORD_LENGTH": len(password),
    }

    current_app.logger.info("AllerSense email debug: runtime config %s", debug_values)
    return render_template("email_debug.html", debug_values=debug_values)


@dashboard_bp.route("/test-email")
def test_email():
    profile_redirect = require_completed_profile()
    if profile_redirect:
        return profile_redirect

    user = get_user_contact(session["user_id"])
    sent, reason = send_test_email(user)

    if sent:
        flash("Test email sent successfully. Check your inbox.", "success")
    else:
        flash(f"Test email failed: {reason}", "error")

    return redirect(url_for("dashboard.alerts"))
