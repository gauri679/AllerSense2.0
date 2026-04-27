from flask import current_app

from app.extensions import mysql
from app.services.alert_service import build_alert, get_profile_allergen_alerts
from app.services.email_service import send_profile_alert_email
from app.services.prediction_service import predict_allergy_risk
from app.services.profile_service import get_user_profile


REQUIRED_SENSOR_COLUMNS = {
    "user_id": "INT NULL",
    "pollen": "FLOAT NOT NULL DEFAULT 0",
    "dust": "FLOAT NOT NULL DEFAULT 0",
    "air_quality": "FLOAT NOT NULL DEFAULT 0",
    "mold_spores": "FLOAT NOT NULL DEFAULT 0",
    "humidity": "FLOAT NOT NULL DEFAULT 0",
    "temperature": "FLOAT NOT NULL DEFAULT 0",
    "created_at": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
}
OBSOLETE_SENSOR_COLUMNS = [
    "heart_rate",
    "respiratory_rate",
    "skin_conductance",
    "chemical_harmful_gases",
    "pet_dander",
    "grass_pollen",
    "tree_pollen",
]


def ensure_sensor_readings_table():
    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS sensor_readings (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NULL,
            pollen FLOAT NOT NULL DEFAULT 0,
            dust FLOAT NOT NULL DEFAULT 0,
            air_quality FLOAT NOT NULL DEFAULT 0,
            mold_spores FLOAT NOT NULL DEFAULT 0,
            humidity FLOAT NOT NULL DEFAULT 0,
            temperature FLOAT NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
        """
    )

    cursor.execute("SHOW COLUMNS FROM sensor_readings")
    existing_columns = {row["Field"] for row in cursor.fetchall()}

    for column_name, column_definition in REQUIRED_SENSOR_COLUMNS.items():
        if column_name not in existing_columns:
            cursor.execute(
                f"ALTER TABLE sensor_readings ADD COLUMN {column_name} {column_definition}"
            )

    for column_name in OBSOLETE_SENSOR_COLUMNS:
        if column_name in existing_columns:
            cursor.execute(f"ALTER TABLE sensor_readings DROP COLUMN {column_name}")

    mysql.connection.commit()
    cursor.close()

    ensure_alerts_table()


def ensure_alerts_table():
    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS alerts (
            id INT AUTO_INCREMENT PRIMARY KEY,
            reading_id INT NOT NULL,
            alert_level VARCHAR(20) NOT NULL,
            message TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (reading_id) REFERENCES sensor_readings(id)
        )
        """
    )
    mysql.connection.commit()
    cursor.close()


def sync_alert_for_reading(reading_id, reading_payload):
    current_app.logger.info(
        "AllerSense email debug: sync_alert_for_reading reading_id=%s user_id=%s",
        reading_id,
        reading_payload.get("user_id"),
    )
    profile = get_user_profile(reading_payload.get("user_id")) if reading_payload.get("user_id") else None
    prediction = predict_allergy_risk(reading_payload, profile)
    alert = build_alert(reading_payload, prediction, profile)
    allergen_alerts = get_profile_allergen_alerts(reading_payload, profile)

    current_app.logger.info(
        "AllerSense email debug: prediction=%s alert_level=%s focus_areas=%s allergen_alerts=%s",
        prediction,
        alert.get("level"),
        alert.get("focus_areas"),
        allergen_alerts,
    )

    cursor = mysql.connection.cursor()
    cursor.execute("DELETE FROM alerts WHERE reading_id = %s", (reading_id,))

    if alert["level"] in {"Moderate", "High"}:
        cursor.execute(
            """
            INSERT INTO alerts (reading_id, alert_level, message)
            VALUES (%s, %s, %s)
            """,
            (reading_id, alert["level"], alert["message"]),
        )

    mysql.connection.commit()
    cursor.close()

    if profile and allergen_alerts:
        user = get_user_contact(reading_payload.get("user_id"))
        current_app.logger.info(
            "AllerSense email debug: attempting personalized email for user_email=%s",
            user.get("email") if user else None,
        )
        sent, reason = send_profile_alert_email(user, allergen_alerts)
        current_app.logger.info(
            "AllerSense email debug: personalized email sent=%s reason=%s",
            sent,
            reason,
        )
    else:
        current_app.logger.info(
            "AllerSense email debug: email skipped profile_exists=%s allergen_alert_count=%s",
            bool(profile),
            len(allergen_alerts),
        )


def insert_sensor_reading(payload):
    current_app.logger.info(
        "AllerSense email debug: insert_sensor_reading called for user_id=%s payload=%s",
        payload.get("user_id"),
        payload,
    )
    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        INSERT INTO sensor_readings (
            user_id,
            pollen,
            dust,
            air_quality,
            mold_spores,
            humidity,
            temperature
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        (
            payload.get("user_id"),
            payload["pollen"],
            payload["dust"],
            payload["air_quality"],
            payload["mold_spores"],
            payload["humidity"],
            payload["temperature"],
        ),
    )
    mysql.connection.commit()
    reading_id = cursor.lastrowid
    cursor.close()
    sync_alert_for_reading(reading_id, payload)
    return reading_id


def get_reading_by_id(user_id, reading_id):
    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        SELECT
            id,
            user_id,
            pollen,
            dust,
            air_quality,
            mold_spores,
            humidity,
            temperature,
            created_at
        FROM sensor_readings
        WHERE id = %s AND user_id = %s
        LIMIT 1
        """,
        (reading_id, user_id),
    )
    reading = cursor.fetchone()
    cursor.close()
    return reading


def update_sensor_reading(reading_id, user_id, payload):
    current_app.logger.info(
        "AllerSense email debug: update_sensor_reading called reading_id=%s user_id=%s payload=%s",
        reading_id,
        user_id,
        payload,
    )
    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        UPDATE sensor_readings
        SET
            pollen = %s,
            dust = %s,
            air_quality = %s,
            mold_spores = %s,
            humidity = %s,
            temperature = %s
        WHERE id = %s AND user_id = %s
        """,
        (
            payload["pollen"],
            payload["dust"],
            payload["air_quality"],
            payload["mold_spores"],
            payload["humidity"],
            payload["temperature"],
            reading_id,
            user_id,
        ),
    )
    mysql.connection.commit()
    updated_rows = cursor.rowcount
    cursor.close()

    if updated_rows:
        payload_with_user = dict(payload)
        payload_with_user["user_id"] = user_id
        sync_alert_for_reading(reading_id, payload_with_user)

    return updated_rows


def delete_sensor_reading(reading_id, user_id):
    cursor = mysql.connection.cursor()
    cursor.execute("DELETE FROM alerts WHERE reading_id = %s", (reading_id,))
    cursor.execute(
        "DELETE FROM sensor_readings WHERE id = %s AND user_id = %s",
        (reading_id, user_id),
    )
    mysql.connection.commit()
    deleted_rows = cursor.rowcount
    cursor.close()
    return deleted_rows


def get_latest_reading(user_id):
    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        SELECT
            id,
            user_id,
            pollen,
            dust,
            air_quality,
            mold_spores,
            humidity,
            temperature,
            created_at
        FROM sensor_readings
        WHERE user_id = %s
        ORDER BY created_at DESC, id DESC
        LIMIT 1
        """,
        (user_id,),
    )
    reading = cursor.fetchone()
    cursor.close()
    return reading


def get_reading_history(user_id):
    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        SELECT
            id,
            user_id,
            pollen,
            dust,
            air_quality,
            mold_spores,
            humidity,
            temperature,
            created_at
        FROM sensor_readings
        WHERE user_id = %s
        ORDER BY created_at DESC, id DESC
        """,
        (user_id,),
    )
    readings = cursor.fetchall()
    cursor.close()
    return readings


def get_all_users():
    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        SELECT id, full_name, email, created_at
        FROM users
        ORDER BY created_at DESC, id DESC
        """
    )
    users = cursor.fetchall()
    cursor.close()
    return users


def get_user_contact(user_id):
    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        SELECT id, full_name, email
        FROM users
        WHERE id = %s
        LIMIT 1
        """,
        (user_id,),
    )
    user = cursor.fetchone()
    cursor.close()
    return user


def get_all_sensor_readings():
    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        SELECT
            sensor_readings.id,
            sensor_readings.user_id,
            users.full_name,
            users.email,
            sensor_readings.pollen,
            sensor_readings.dust,
            sensor_readings.air_quality,
            sensor_readings.mold_spores,
            sensor_readings.humidity,
            sensor_readings.temperature,
            sensor_readings.created_at
        FROM sensor_readings
        LEFT JOIN users ON users.id = sensor_readings.user_id
        ORDER BY sensor_readings.created_at DESC, sensor_readings.id DESC
        """
    )
    readings = cursor.fetchall()
    cursor.close()
    return readings


def get_all_alerts():
    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        SELECT
            alerts.id,
            alerts.reading_id,
            alerts.alert_level,
            alerts.message,
            alerts.created_at,
            users.full_name,
            users.email
        FROM alerts
        LEFT JOIN sensor_readings ON sensor_readings.id = alerts.reading_id
        LEFT JOIN users ON users.id = sensor_readings.user_id
        ORDER BY alerts.created_at DESC, alerts.id DESC
        """
    )
    alerts = cursor.fetchall()
    cursor.close()
    return alerts


def get_user_alert_history(user_id):
    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        SELECT
            alerts.id,
            alerts.reading_id,
            alerts.alert_level,
            alerts.message,
            alerts.created_at
        FROM alerts
        INNER JOIN sensor_readings ON sensor_readings.id = alerts.reading_id
        WHERE sensor_readings.user_id = %s
        ORDER BY alerts.created_at DESC, alerts.id DESC
        """,
        (user_id,),
    )
    alerts = cursor.fetchall()
    cursor.close()
    return alerts
