"""Fast, honest answers for commands that need integrations we do not have yet."""
import re


def local_command(text: str, location: str | None = None) -> str | None:
    request = re.sub(r"^\s*hey\s+moto[,!]?\s*", "", text.strip(), flags=re.I)
    lower = request.lower()
    if re.search(r"\b(where am i|where are we|do you know where i am|what is my (current )?location)\b", lower):
        return (f"This browser last shared coordinates {location}. Check them before using them for directions."
                if location else "I do not have your location. Tap Where am I? and allow this browser's location request.")
    if re.search(r"\b(wake word|always listening)\b", lower):
        return "There is no wake word yet. Tap the microphone to speak while this browser is open."
    if re.search(r"\b(can you hear me|are you listening)\b", lower):
        return "I can read what the browser transcribes after you tap the microphone. Continuous listening is not set up yet."
    if re.search(r"\b(what can you do|what can you help|your abilities)\b", lower):
        return "I can answer ride questions, speak replies, prepare a Google Maps link, and connect two riders in a voice room. Live route data, calls, messages, and music control are still being built."
    if re.search(r"\b(ride check|pre.ride|check before (starting|riding))\b", lower):
        return "Check tires, brakes, lights, fuel, weather, and your gear before you leave. Set your route and earbuds while stopped."
    if re.search(r"^(please\s+)?(call|dial|phone)\b", lower):
        return "Calling is not connected yet. You can use your phone's voice assistant to place the call."
    if re.search(r"^(please\s+)?(send|text|message)\b", lower):
        return "Messaging is not connected yet. I have not sent anything."
    if re.search(r"^(please\s+)?(play|pause|skip)\b", lower):
        return "Music control is not connected yet. Use your phone or earbud controls."
    if re.search(r"\b(navigate|directions|route (me |to )|turn.by.turn)\b", lower):
        return "Open Navigation on this screen to prepare a Google Maps link. Maps handles the actual route."
    if re.search(r"\b(eta|arrival time|how long will it take)\b", lower):
        return "I need a destination and a connected map service to give a reliable ETA."
    if re.search(r"\b(nearest (fuel|gas)|fuel station|gas station|fuel stop)\b", lower):
        return "Use Fuel stop on this screen to search Google Maps for stations near you. Maps determines the actual results."
    if re.search(r"\b(current weather|weather (in|at|near|like)|forecast)\b", lower):
        return "Tap Weather to check current conditions at this browser's reported location. Named-place weather lookup is not connected yet."
    return None
