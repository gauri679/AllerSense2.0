from flask import Blueprint, current_app, jsonify, redirect, render_template, request, session, url_for

from app.services.chatbot_service import generate_chatbot_reply
from app.services.sensor_service import get_latest_reading


chatbot_bp = Blueprint("chatbot", __name__)


def get_chat_history():
    return session.get("chat_history", [])


def save_chat_history(history):
    session["chat_history"] = history[-12:]


@chatbot_bp.route("/assistant", methods=["GET"])
def assistant():
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))

    suggested_questions = [
        "How can I reduce pollen allergy symptoms at home?",
        "What should I do if dust allergy gets worse indoors?",
        "How can I reduce mold triggers in damp rooms?",
        "How do I notice important allergy symptoms early?",
    ]

    return render_template(
        "chatbot.html",
        chat_history=get_chat_history(),
        suggested_questions=suggested_questions,
    )


@chatbot_bp.route("/api/chat", methods=["POST"])
def ask_assistant():
    if not session.get("user_id"):
        return jsonify({"message": "Login required."}), 401

    payload = request.get_json(silent=True) or {}
    question = (payload.get("question") or "").strip()
    history = get_chat_history()
    latest_reading = get_latest_reading(session["user_id"])

    reply = generate_chatbot_reply(
        question=question,
        chat_history=history,
        latest_reading=latest_reading,
        api_key=current_app.config.get("GEMINI_API_KEY", ""),
        model_name=current_app.config.get("GEMINI_CHAT_MODEL", "gemini-2.5-flash"),
    )

    if not question:
        return jsonify(reply), 400

    history.append({"role": "user", "content": question})
    history.append({"role": "assistant", "content": reply["answer"]})
    save_chat_history(history)

    return jsonify(
        {
            "ok": reply["ok"],
            "answer": reply["answer"],
            "chat_history": get_chat_history(),
        }
    )


@chatbot_bp.route("/assistant/reset", methods=["POST"])
def reset_assistant():
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))

    session.pop("chat_history", None)
    return redirect(url_for("chatbot.assistant"))
