from flask import Blueprint, redirect, render_template, session, url_for

from app.services.prediction_service import predict_allergy_risk
from app.services.report_service import create_csv_response
from app.services.sensor_service import get_all_alerts, get_all_sensor_readings, get_all_users

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/")
def panel():
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))

    users = get_all_users()
    readings = get_all_sensor_readings()
    alerts = get_all_alerts()

    for reading in readings:
        prediction = predict_allergy_risk(reading)
        reading["risk"] = prediction["risk_label"]
        reading["risk_score"] = prediction["risk_score"]

    high_risk_readings = [reading for reading in readings if reading["risk"] == "High"][:5]

    summary = {
        "total_users": len(users),
        "total_readings": len(readings),
        "total_alerts": len(alerts),
        "latest_high_risk": high_risk_readings[0] if high_risk_readings else None,
    }

    return render_template(
        "admin/panel.html",
        summary=summary,
        users=users,
        readings=readings[:12],
        alerts=alerts[:12],
        high_risk_readings=high_risk_readings,
    )


@admin_bp.route("/export/readings")
def export_readings():
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))

    readings = get_all_sensor_readings()
    rows = []

    for reading in readings:
        prediction = predict_allergy_risk(reading)
        rows.append(
            {
                "user_name": reading.get("full_name", ""),
                "email": reading.get("email", ""),
                "pollen": reading["pollen"],
                "dust": reading["dust"],
                "air_quality": reading["air_quality"],
                "mold_spores": reading["mold_spores"],
                "humidity": reading["humidity"],
                "temperature": reading["temperature"],
                "risk_level": prediction["risk_label"],
                "created_at": reading["created_at"],
            }
        )

    return create_csv_response(
        "allersense_admin_readings.csv",
        [
            "user_name",
            "email",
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


@admin_bp.route("/export/alerts")
def export_alerts():
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))

    alerts = get_all_alerts()
    rows = []

    for alert in alerts:
        rows.append(
            {
                "reading_id": alert["reading_id"],
                "user_name": alert.get("full_name", ""),
                "email": alert.get("email", ""),
                "alert_level": alert["alert_level"],
                "message": alert["message"],
                "created_at": alert["created_at"],
            }
        )

    return create_csv_response(
        "allersense_admin_alerts.csv",
        ["reading_id", "user_name", "email", "alert_level", "message", "created_at"],
        rows,
    )


@admin_bp.route("/export/risk-summary")
def export_risk_summary():
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))

    readings = get_all_sensor_readings()
    rows = []

    for reading in readings:
        prediction = predict_allergy_risk(reading)
        rows.append(
            {
                "reading_id": reading["id"],
                "user_name": reading.get("full_name", ""),
                "email": reading.get("email", ""),
                "risk_level": prediction["risk_label"],
                "risk_score": prediction["risk_score"],
                "pollen": reading["pollen"],
                "dust": reading["dust"],
                "air_quality": reading["air_quality"],
                "mold_spores": reading["mold_spores"],
                "humidity": reading["humidity"],
                "temperature": reading["temperature"],
                "created_at": reading["created_at"],
            }
        )

    return create_csv_response(
        "allersense_admin_risk_summary.csv",
        [
            "reading_id",
            "user_name",
            "email",
            "risk_level",
            "risk_score",
            "pollen",
            "dust",
            "air_quality",
            "mold_spores",
            "humidity",
            "temperature",
            "created_at",
        ],
        rows,
    )
