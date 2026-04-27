SYSTEM_PROMPT = """
You are AllerSense Allergy Health Assistant.
Only answer questions about environmental allergies, pollen, dust, mold, smoke or air pollution, prevention, precautions, home care, and simple recommendations.
Keep answers clear, natural, short-to-medium length, and beginner-friendly.
Do not answer unrelated topics.
Do not diagnose with certainty.
Always include a brief reminder that severe symptoms or emergencies need a doctor or urgent care.
If available, use the latest environmental reading context carefully as supportive context, not as a diagnosis.
""".strip()


def build_sensor_context(latest_reading):
    if not latest_reading:
        return "No recent environmental reading is available for this user."

    return (
        "Latest environmental reading context: "
        f"pollen={latest_reading.get('pollen')}, "
        f"dust={latest_reading.get('dust')}, "
        f"air_quality={latest_reading.get('air_quality')}, "
        f"mold_spores={latest_reading.get('mold_spores')}, "
        f"humidity={latest_reading.get('humidity')}, "
        f"temperature={latest_reading.get('temperature')}, "
        f"created_at={latest_reading.get('created_at')}."
    )


def build_chat_input(chat_history, question, latest_reading):
    conversation_lines = [build_sensor_context(latest_reading), ""]

    for item in chat_history[-8:]:
        speaker = "User" if item["role"] == "user" else "Assistant"
        conversation_lines.append(f"{speaker}: {item['content']}")

    conversation_lines.append(f"User: {question}")
    conversation_lines.append("Assistant:")
    return "\n".join(conversation_lines)


def generate_chatbot_reply(question, chat_history, latest_reading, api_key, model_name):
    message = (question or "").strip()

    if not message:
        return {
            "ok": False,
            "answer": "Please type an allergy-related question first.",
            "error": "empty_question",
        }

    if not api_key:
        return {
            "ok": False,
            "answer": (
                "The AI assistant is not ready yet because the Gemini API key is missing. "
                "Add GEMINI_API_KEY to your .env file and restart Flask."
            ),
            "error": "missing_gemini_api_key",
        }

    try:
        from google import genai
        from google.genai import types
    except ImportError:
        return {
            "ok": False,
            "answer": (
                "The Gemini package is not installed yet. Run 'pip install -r requirements.txt' "
                "and restart Flask."
            ),
            "error": "missing_package",
        }

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model_name,
            contents=build_chat_input(chat_history, message, latest_reading),
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.7,
            ),
        )
    except Exception:
        return {
            "ok": False,
            "answer": (
                "The Gemini assistant could not respond right now. "
                "Please check your API key, internet connection, and model name, then try again."
            ),
            "error": "gemini_request_failed",
        }

    answer = (getattr(response, "text", "") or "").strip()
    if not answer:
        answer = (
            "I could not generate a useful environmental allergy response right now. "
            "Please try again in a moment."
        )

    return {
        "ok": True,
        "answer": answer,
    }
