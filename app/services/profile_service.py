import json

from app.extensions import mysql


ALLERGEN_OPTIONS = [
    "Dust",
    "Pollen",
    "Mold",
    "Smoke / Air Pollution",
]

SENSITIVITY_OPTIONS = ["Low", "Medium", "High"]
REQUIRED_PROFILE_COLUMNS = {
    "user_id": "INT NOT NULL UNIQUE",
    "allergens": "TEXT NOT NULL",
    "severity": "VARCHAR(20) NOT NULL DEFAULT 'Medium'",
    "air_quality_sensitive": "TINYINT(1) NOT NULL DEFAULT 0",
    "profile_completed": "TINYINT(1) NOT NULL DEFAULT 0",
    "created_at": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
    "updated_at": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP",
}
OBSOLETE_PROFILE_COLUMNS = ["symptoms", "asthma_sensitive"]
SUPPORTED_ALLERGENS = set(ALLERGEN_OPTIONS)


def ensure_user_profiles_table():
    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS user_allergy_profiles (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL UNIQUE,
            allergens TEXT NOT NULL,
            severity VARCHAR(20) NOT NULL DEFAULT 'Medium',
            air_quality_sensitive TINYINT(1) NOT NULL DEFAULT 0,
            profile_completed TINYINT(1) NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
        """
    )

    cursor.execute("SHOW COLUMNS FROM user_allergy_profiles")
    existing_columns = {row["Field"] for row in cursor.fetchall()}

    for column_name, column_definition in REQUIRED_PROFILE_COLUMNS.items():
        if column_name not in existing_columns:
            cursor.execute(
                f"ALTER TABLE user_allergy_profiles ADD COLUMN {column_name} {column_definition}"
            )

    for column_name in OBSOLETE_PROFILE_COLUMNS:
        if column_name in existing_columns:
            cursor.execute(f"ALTER TABLE user_allergy_profiles DROP COLUMN {column_name}")

    mysql.connection.commit()
    cursor.close()


def _serialize_list(values):
    return json.dumps(values or [])


def _deserialize_list(raw_value):
    if not raw_value:
        return []

    try:
        values = json.loads(raw_value)
    except (TypeError, ValueError):
        return []

    return values if isinstance(values, list) else []


def normalize_profile(profile_row):
    if not profile_row:
        return None

    normalized_allergens = [
        allergen
        for allergen in _deserialize_list(profile_row.get("allergens"))
        if allergen in SUPPORTED_ALLERGENS
    ]

    stored_sensitivity = profile_row.get("severity", "Medium")
    if stored_sensitivity == "Mild":
        stored_sensitivity = "Low"
    elif stored_sensitivity == "Moderate":
        stored_sensitivity = "Medium"
    elif stored_sensitivity == "Severe":
        stored_sensitivity = "High"

    return {
        "id": profile_row["id"],
        "user_id": profile_row["user_id"],
        "allergens": normalized_allergens,
        "severity": stored_sensitivity,
        "air_quality_sensitive": bool(profile_row.get("air_quality_sensitive")),
        "profile_completed": bool(profile_row.get("profile_completed")),
        "created_at": profile_row.get("created_at"),
        "updated_at": profile_row.get("updated_at"),
    }


def get_user_profile(user_id):
    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        SELECT
            id,
            user_id,
            allergens,
            severity,
            air_quality_sensitive,
            profile_completed,
            created_at,
            updated_at
        FROM user_allergy_profiles
        WHERE user_id = %s
        LIMIT 1
        """,
        (user_id,),
    )
    profile = cursor.fetchone()
    cursor.close()
    return normalize_profile(profile)


def is_profile_complete(user_id):
    profile = get_user_profile(user_id)
    return bool(profile and profile["profile_completed"])


def save_user_profile(user_id, payload):
    allergens = [
        allergen
        for allergen in payload.get("allergens", [])
        if allergen in SUPPORTED_ALLERGENS
    ]

    sensitivity = payload.get("severity", "Medium")
    if sensitivity not in SENSITIVITY_OPTIONS:
        sensitivity = "Medium"

    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        INSERT INTO user_allergy_profiles (
            user_id,
            allergens,
            severity,
            air_quality_sensitive,
            profile_completed
        )
        VALUES (%s, %s, %s, %s, 1)
        ON DUPLICATE KEY UPDATE
            allergens = VALUES(allergens),
            severity = VALUES(severity),
            air_quality_sensitive = VALUES(air_quality_sensitive),
            profile_completed = VALUES(profile_completed)
        """,
        (
            user_id,
            _serialize_list(allergens),
            sensitivity,
            1 if payload.get("air_quality_sensitive") else 0,
        ),
    )
    mysql.connection.commit()
    cursor.close()


def get_profile_form_options():
    return {
        "allergens": ALLERGEN_OPTIONS,
        "severity": SENSITIVITY_OPTIONS,
    }
