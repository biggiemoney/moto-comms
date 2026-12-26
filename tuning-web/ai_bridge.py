# --------------------------------------------------------------
# moto-comms/tuning-web/ai_bridge.py
# --------------------------------------------------------------
import requests
import json
import logging
import time
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("moto-ai-bridge")

class AIBridge:
    def __init__(self, model_name=None, base_url=None):
        self.model_name = model_name or os.getenv("MOTO_MODEL", "qwen3:1.7b")
        self.base_url = base_url or os.getenv("OLLAMA_GENERATE_URL", "http://127.0.0.1:11434/api/generate")

    def query(self, text: str, location: str = None, history=None):
        location_line = f"Approximate coordinates supplied by rider: {location}." if location else "No location supplied."
        recent = "\n".join(
            f"{'Rider' if turn['role'] == 'rider' else 'Moto'}: {turn['text'][:240]}"
            for turn in (history or [])[-4:]
            if isinstance(turn, dict) and turn.get("role") in ("rider", "moto") and isinstance(turn.get("text"), str)
        )
        system_prompt = f"""You are Moto, a concise motorcycle riding assistant. Reply in plain speech, usually one or two short sentences. Prioritize safe, hands-free use; suggest stopping for anything that needs screen attention. {location_line}

You have no live weather, traffic, maps, route, phone, messaging, or rider-group tools. Coordinates alone do not tell you nearby businesses, routes, travel times or conditions. Never invent current conditions, an ETA, a nearby place, or claim to have called, messaged, navigated, or contacted anyone. When a requested action needs a missing integration, say so briefly and offer a useful next step. Answer stable general knowledge normally.

Recent conversation:
{recent or "(none)"}

Rider: {text[:1000]}"""

        logger.info("Querying model %s", self.model_name)
        payload = {
            "model": self.model_name,
            "prompt": system_prompt,
            "stream": False,
            "think": False,
            "options": {"num_predict": 110, "temperature": 0.4},
            "keep_alive": "5m"
        }
        try:
            response = requests.post(self.base_url, json=payload, timeout=60)
            response.raise_for_status()
            result = response.json()
            return result.get("response", "").strip() or "I couldn't complete that answer. Please try again."
        except Exception as e:
            logger.error(f"LLM Error: {e}")
            return "The local assistant is unavailable. Check Ollama and the selected model."

# Global instance
ai_bridge = AIBridge()
