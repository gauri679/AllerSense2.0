import smtplib
from email.message import EmailMessage

from flask import current_app


def _mail_config_summary():
    config = current_app.config
    return {
        "MAIL_ENABLED": config.get("MAIL_ENABLED"),
        "MAIL_SERVER": config.get("MAIL_SERVER"),
        "MAIL_PORT": config.get("MAIL_PORT"),
        "MAIL_USERNAME": config.get("MAIL_USERNAME"),
        "MAIL_USE_TLS": config.get("MAIL_USE_TLS"),
        "MAIL_USE_SSL": config.get("MAIL_USE_SSL"),
        "MAIL_DEFAULT_SENDER": config.get("MAIL_DEFAULT_SENDER"),
    }


def send_email(recipient, subject, body):
    config = current_app.config
    current_app.logger.info("AllerSense email debug: preparing email send")
    current_app.logger.info("AllerSense email debug: config summary %s", _mail_config_summary())
    current_app.logger.info("AllerSense email debug: recipient=%s subject=%s", recipient, subject)

    if not recipient:
        current_app.logger.warning("AllerSense email debug: missing recipient email address")
        return False, "Missing recipient email address."

    if not config.get("MAIL_ENABLED"):
        current_app.logger.warning("AllerSense email debug: MAIL_ENABLED is false")
        return False, "MAIL_ENABLED is false."

    if not config.get("MAIL_SERVER"):
        current_app.logger.warning("AllerSense email debug: MAIL_SERVER is missing")
        return False, "MAIL_SERVER is missing."

    if not config.get("MAIL_USERNAME"):
        current_app.logger.warning("AllerSense email debug: MAIL_USERNAME is missing")
        return False, "MAIL_USERNAME is missing."

    if not config.get("MAIL_PASSWORD"):
        current_app.logger.warning("AllerSense email debug: MAIL_PASSWORD is missing")
        return False, "MAIL_PASSWORD is missing."

    if not config.get("MAIL_DEFAULT_SENDER"):
        current_app.logger.warning("AllerSense email debug: MAIL_DEFAULT_SENDER is missing")
        return False, "MAIL_DEFAULT_SENDER is missing."

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = config.get("MAIL_DEFAULT_SENDER")
    message["To"] = recipient
    message.set_content(body)

    try:
        if config.get("MAIL_USE_SSL"):
            current_app.logger.info("AllerSense email debug: using SMTP_SSL")
            with smtplib.SMTP_SSL(config["MAIL_SERVER"], config["MAIL_PORT"]) as smtp:
                smtp.login(config["MAIL_USERNAME"], config["MAIL_PASSWORD"])
                current_app.logger.info("AllerSense email debug: SMTP login successful")
                smtp.send_message(message)
        else:
            current_app.logger.info("AllerSense email debug: using SMTP")
            with smtplib.SMTP(config["MAIL_SERVER"], config["MAIL_PORT"]) as smtp:
                smtp.ehlo()
                if config.get("MAIL_USE_TLS"):
                    current_app.logger.info("AllerSense email debug: starting TLS")
                    smtp.starttls()
                    smtp.ehlo()
                smtp.login(config["MAIL_USERNAME"], config["MAIL_PASSWORD"])
                current_app.logger.info("AllerSense email debug: SMTP login successful")
                smtp.send_message(message)

        current_app.logger.info("AllerSense email debug: email sent successfully to %s", recipient)
        return True, "Email sent successfully."
    except Exception as exc:
        current_app.logger.exception("AllerSense email debug: SMTP send failed")
        return False, str(exc)


def send_test_email(user):
    if not user or not user.get("email"):
        current_app.logger.warning("AllerSense email debug: test email missing user or user email")
        return False, "User email not found."

    return send_email(
        user["email"],
        "AllerSense Test Email",
        "Your email notification system is working correctly.",
    )


def send_profile_alert_email(user, allergen_alerts):
    if not user or not user.get("email"):
        current_app.logger.warning("AllerSense email debug: alert email missing user or user email")
        return False, "User email not found."

    if not allergen_alerts:
        current_app.logger.info("AllerSense email debug: no allergen alerts matched, skipping email")
        return False, "No allergen alerts matched."

    highest_level = "High" if any(item["level"] == "High" for item in allergen_alerts) else "Moderate"
    triggered_allergens = ", ".join(item["allergen"] for item in allergen_alerts)
    user_name = user.get("full_name") or "User"

    current_app.logger.info(
        "AllerSense email debug: sending allergen alert email to=%s highest_level=%s allergens=%s",
        user["email"],
        highest_level,
        triggered_allergens,
    )

    body = "\n".join(
        [
            f"Hello {user_name},",
            "",
            "AllerSense detected elevated levels for the allergen selections in your profile.",
            f"Overall alert level: {highest_level}",
            "",
            "Triggered allergens:",
            *[
                f"- {item['allergen']}: {item['level']} ({item['metric_name']} reading: {item['value']})"
                for item in allergen_alerts
            ],
            "",
            "Recommended precautions:",
            *[f"- {item['recommendation']}" for item in allergen_alerts],
            "",
            "Please review your dashboard for the latest personalized monitoring details.",
            "",
            "AllerSense",
            "Personalized Allergy Monitoring",
        ]
    )

    return send_email(
        user["email"],
        f"AllerSense {highest_level} Allergen Alert: {triggered_allergens}",
        body,
    )
