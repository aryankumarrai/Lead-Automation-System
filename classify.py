import os
import json
import google.generativeai as genai
from logger import get_logger

logger = get_logger(__name__)

os.environ.pop("GOOGLE_APPLICATION_CREDENTIALS", None)

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
MODEL_NAME = "gemini-3.1-flash-lite-preview"

model = genai.GenerativeModel(MODEL_NAME)

logger.info(f"Using Gemini model: {MODEL_NAME}")

def classify_logic(message: str) -> dict:
    """
    Sends the lead's message to Gemini and asks it to figure out
    what the person wants (sales, support, or general inquiry).
    Returns the intent and a confidence score.
    """

    if not message or not message.strip():
        return {"intent": "general", "confidence": 0.5}

    prompt = f"""
You are a lead classification assistant.

Read the message below and classify the intent into ONE of these categories:
- sales_enquiry     → person is interested in buying, pricing, demos, or partnerships
- support_request   → person has a problem, bug, or needs technical help
- general           → anything else (just asking questions, exploring, etc.)

Respond ONLY with a valid JSON object like this (no extra text, no markdown):
{{
  "intent": "sales_enquiry",
  "confidence": 0.92,
  "reason": "one short sentence explaining your decision"
}}

Message to classify:
\"\"\"{message}\"\"\"
"""

    try:
        response = model.generate_content(prompt)

        raw_text = response.text.strip()

        if raw_text.startswith("```"):
            raw_text = raw_text.split("```")[1]
            if raw_text.startswith("json"):
                raw_text = raw_text[4:]
            raw_text = raw_text.strip()

        result = json.loads(raw_text)

        return {
            "intent": result.get("intent", "general"),
            "confidence": float(result.get("confidence", 0.75))
        }

    except json.JSONDecodeError:
        print("Warning: Gemini returned non-JSON. Using fallback.")
        return _fallback_classify(message)

    except Exception as e:
        print(f"Warning: Gemini API error: {e}. Using fallback.")
        return _fallback_classify(message)


def _fallback_classify(message: str) -> dict:
    """Simple keyword fallback if Gemini API is unavailable."""
    message = message.lower()
    if any(word in message for word in ["price", "pricing", "cost", "buy", "demo", "trial"]):
        return {"intent": "sales_enquiry", "confidence": 0.80}
    elif any(word in message for word in ["help", "support", "broken", "issue", "error", "bug"]):
        return {"intent": "support_request", "confidence": 0.80}
    else:
        return {"intent": "general", "confidence": 0.70}