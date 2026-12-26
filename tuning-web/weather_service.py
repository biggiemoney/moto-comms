"""Verified current-condition summary for the local browser pilot."""
from datetime import datetime
import os

import requests


def describe_weather_code(code: int) -> str:
    if code == 0:
        return "clear"
    if code == 1:
        return "mainly clear"
    if code == 2:
        return "partly cloudy"
    if code == 3:
        return "overcast"
    if code in (45, 48):
        return "foggy"
    if 51 <= code <= 57:
        return "drizzly"
    if 61 <= code <= 67:
        return "rainy"
    if 71 <= code <= 77:
        return "snowy"
    if 80 <= code <= 82:
        return "rain showers"
    if 85 <= code <= 86:
        return "snow showers"
    if 95 <= code <= 99:
        return "thunderstorms"
    return "conditions unavailable"


def current_weather(latitude: float, longitude: float, units: str = "imperial") -> dict:
    api_key = os.getenv("OPEN_METEO_API_KEY")
    host = "customer-api.open-meteo.com" if api_key else "api.open-meteo.com"
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,weather_code,wind_speed_10m,wind_gusts_10m",
        "temperature_unit": "fahrenheit" if units == "imperial" else "celsius",
        "wind_speed_unit": "mph" if units == "imperial" else "kmh",
        "timezone": "auto",
        "forecast_days": 1,
    }
    if api_key:
        params["apikey"] = api_key
    response = requests.get(f"https://{host}/v1/forecast", params=params, timeout=10)
    response.raise_for_status()
    payload = response.json()
    current = payload.get("current") or {}
    required = ("temperature_2m", "weather_code", "wind_speed_10m", "time")
    if any(current.get(field) is None for field in required):
        raise ValueError("Weather provider returned incomplete current conditions")

    temperature = round(float(current["temperature_2m"]))
    wind = round(float(current["wind_speed_10m"]))
    gust = current.get("wind_gusts_10m")
    unit = "°F" if units == "imperial" else "°C"
    wind_unit = "mph" if units == "imperial" else "km/h"
    condition = describe_weather_code(int(current["weather_code"]))
    try:
        updated = datetime.fromisoformat(current["time"]).strftime("%-I:%M %p")
    except ValueError:
        updated = current["time"]
    text = f"Open-Meteo estimates current conditions near the supplied location: {temperature}{unit}, {condition}, wind {wind} {wind_unit}"
    if gust is not None and float(gust) > float(current["wind_speed_10m"]) + 3:
        text += f", gusting to {round(float(gust))} {wind_unit}"
    text += f". Updated {updated} local time."
    return {"text": text, "source": "Open-Meteo", "updated": current["time"]}
