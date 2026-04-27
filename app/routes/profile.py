from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from app.services.profile_service import (
    get_profile_form_options,
    get_user_profile,
    save_user_profile,
)


profile_bp = Blueprint("profile", __name__)

ONBOARDING_STEPS = 4

STEP_META = {
    1: {
        "title": "Which environmental allergens affect you most?",
        "subtitle": "Choose the triggers AllerSense should monitor most closely for you.",
        "field_name": "allergens",
        "selection_type": "multiple",
        "options_key": "allergens",
    },
    2: {
        "title": "How sensitive are you to these environmental triggers?",
        "subtitle": "This helps AllerSense decide how cautious your alerts and recommendations should be.",
        "field_name": "severity",
        "selection_type": "single",
        "options_key": "severity",
    },
    3: {
        "title": "Are you especially sensitive to poor air quality or smoke?",
        "subtitle": "This improves personalization around AQI, smoke, and pollution-related alerts.",
        "field_name": "air_quality_sensitive",
        "selection_type": "boolean",
        "options": ["Yes", "No"],
    },
    4: {
        "title": "Your AllerSense profile is ready",
        "subtitle": "Personalized environmental alerts and recommendations are now set up for your profile.",
    },
}


def _empty_profile_data():
    return {
        "allergens": [],
        "severity": "Medium",
        "air_quality_sensitive": False,
    }


def _get_profile_draft(existing_profile=None):
    draft = session.get("profile_onboarding")
    if draft:
        return {
            "allergens": draft.get("allergens", []),
            "severity": draft.get("severity", "Medium"),
            "air_quality_sensitive": bool(draft.get("air_quality_sensitive")),
        }

    if existing_profile:
        return {
            "allergens": existing_profile.get("allergens", []),
            "severity": existing_profile.get("severity", "Medium"),
            "air_quality_sensitive": bool(existing_profile.get("air_quality_sensitive")),
        }

    return _empty_profile_data()


def _save_profile_draft(draft):
    session["profile_onboarding"] = draft


def _clear_profile_draft():
    session.pop("profile_onboarding", None)


def _parse_step_payload(step, form_data):
    if step == 1:
        allergens = form_data.getlist("allergens")
        if not allergens:
            return None, "Please choose at least one environmental allergen."
        return {"allergens": allergens}, None

    if step == 2:
        severity = form_data.get("severity", "").strip()
        if severity not in {"Low", "Medium", "High"}:
            return None, "Please choose a sensitivity level."
        return {"severity": severity}, None

    if step == 3:
        value = form_data.get("air_quality_sensitive")
        if value not in {"yes", "no"}:
            return None, "Please choose whether poor air quality affects you."
        return {"air_quality_sensitive": value == "yes"}, None

    return {}, None


def _build_step_options(step, options):
    if step in {1, 2}:
        return options[STEP_META[step]["options_key"]]

    return STEP_META.get(step, {}).get("options", [])


def _step_progress_percent(step):
    return int(((step - 1) / (ONBOARDING_STEPS - 1)) * 100)


def _validate_complete_profile(draft):
    if not draft.get("allergens"):
        return "Please complete the allergen step before finishing your profile."
    if draft.get("severity") not in {"Low", "Medium", "High"}:
        return "Please complete the sensitivity step before finishing your profile."
    return None


@profile_bp.route("/profile/setup", defaults={"step": 1}, methods=["GET", "POST"])
@profile_bp.route("/profile/setup/<int:step>", methods=["GET", "POST"])
def setup(step):
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))

    if step < 1 or step > ONBOARDING_STEPS:
        return redirect(url_for("profile.setup"))

    options = get_profile_form_options()
    existing_profile = get_user_profile(session["user_id"])
    is_edit_mode = request.args.get("edit") == "1"
    session["profile_completed"] = bool(existing_profile and existing_profile["profile_completed"])

    if request.method == "GET" and step == 1:
        _clear_profile_draft()

    if existing_profile and existing_profile["profile_completed"] and not is_edit_mode and step != ONBOARDING_STEPS:
        return redirect(url_for("dashboard.dashboard"))

    draft = _get_profile_draft(existing_profile if is_edit_mode else None)

    if request.method == "POST":
        payload, error = _parse_step_payload(step, request.form)

        if error:
            flash(error, "error")
        else:
            draft.update(payload)
            _save_profile_draft(draft)

            if step < ONBOARDING_STEPS - 1:
                return redirect(url_for("profile.setup", step=step + 1, edit="1" if is_edit_mode else None))

            validation_error = _validate_complete_profile(draft)
            if validation_error:
                flash(validation_error, "error")
                return redirect(url_for("profile.setup", step=1, edit="1" if is_edit_mode else None))

            save_user_profile(session["user_id"], draft)
            session["profile_completed"] = True
            _clear_profile_draft()
            flash("Your allergy profile has been saved successfully.", "success")
            return redirect(url_for("profile.setup", step=ONBOARDING_STEPS))

    current_step = STEP_META[step]
    return render_template(
        "profile_setup.html",
        step=step,
        total_steps=ONBOARDING_STEPS,
        step_meta=current_step,
        progress_percent=_step_progress_percent(step),
        profile=draft if step != ONBOARDING_STEPS else (existing_profile or draft),
        step_options=_build_step_options(step, options),
        is_edit_mode=is_edit_mode,
    )
