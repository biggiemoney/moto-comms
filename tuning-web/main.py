# --------------------------------------------------------------
# moto-comms/tuning-web/main.py
# --------------------------------------------------------------
from fastapi import FastAPI, Request, WebSocket, Response, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel, Field
import uvicorn
import json
import asyncio
import os
import subprocess
import tempfile
import shlex
import base64
import time
import requests
import math
from typing import Dict, Any, Literal

from ai_bridge import ai_bridge
from commands import local_command
from room_signaling import room_socket
from weather_service import current_weather

app = FastAPI(title="Moto Comms Kinetic HUD")


class AskRequest(BaseModel):
    text: str
    location: str | None = None
    history: list[dict[str, str]] = Field(default_factory=list)


class WeatherRequest(BaseModel):
    latitude: float
    longitude: float
    units: Literal["imperial", "metric"] = "imperial"


@app.post("/api/weather")
async def api_weather(payload: WeatherRequest):
    if not (math.isfinite(payload.latitude) and math.isfinite(payload.longitude)
            and -90 <= payload.latitude <= 90 and -180 <= payload.longitude <= 180):
        raise HTTPException(status_code=400, detail="Invalid location coordinates.")
    try:
        return await asyncio.to_thread(current_weather, payload.latitude, payload.longitude, payload.units)
    except (requests.RequestException, ValueError, TypeError, KeyError) as exc:
        print(f"[WEATHER] provider error: {exc}")
        raise HTTPException(status_code=503, detail="Live weather is unavailable right now. Try again later.")


@app.get("/api/status")
async def api_status():
    ollama = False
    model_ready = False
    try:
        response = await asyncio.to_thread(requests.get, "http://127.0.0.1:11434/api/tags", timeout=1.5)
        response.raise_for_status()
        ollama = True
        model_ready = any(model.get("name") == ai_bridge.model_name for model in response.json().get("models", []))
    except requests.RequestException:
        pass
    return {"ollama": ollama, "model_ready": model_ready, "model": ai_bridge.model_name,
            "piper": os.path.isfile(PIPER_MODEL_PATH) and os.access(PIPER_CLI, os.X_OK),
            "comms": "pilot_available"}


@app.post("/api/ask")
async def api_ask(payload: AskRequest):
    question = payload.text.strip()
    if not question or len(question) > 1000:
        raise HTTPException(status_code=400, detail="Enter a question under 1000 characters.")
    if len(payload.history) > 24:
        raise HTTPException(status_code=400, detail="Conversation history is too long.")
    location = None
    if payload.location:
        try:
            lat, lng = (float(value.strip()) for value in payload.location.split(","))
            if not (-90 <= lat <= 90 and -180 <= lng <= 180):
                raise ValueError("Coordinates out of range")
            location = f"{lat:.4f}, {lng:.4f}"
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid location coordinates.")
    start = time.monotonic()
    quick_answer = local_command(question, location)
    answer = quick_answer or await asyncio.to_thread(ai_bridge.query, question, location, payload.history)
    return {"text": answer, "model": ai_bridge.model_name,
            "source": "command" if quick_answer else "model",
            "elapsed_ms": round((time.monotonic() - start) * 1000)}

# -------------------------- Piper (TTS) configuration --------------------------
# Use the Alan (male) voice as primary
PIPER_MODEL_PATH = "/home/biggie/piper/voices/en_GB-alan-low.onnx"
if not os.path.exists(PIPER_MODEL_PATH):
    # Fallback to Amy (female) if Alan is unavailable
    PIPER_MODEL_PATH = "/home/biggie/piper/voices/en_US-amy-medium.onnx"
if not os.path.exists(PIPER_MODEL_PATH):
    raise FileNotFoundError(f"Piper model not found. Checked {PIPER_MODEL_PATH}")

# Use the user-installed piper CLI binary that works (from pip install --user piper-tts)
PIPER_CLI = "/home/biggie/.local/bin/piper"
if not (os.path.isfile(PIPER_CLI) and os.access(PIPER_CLI, os.X_OK)):
    raise RuntimeError(f"Piper CLI not found or not executable at {PIPER_CLI}")

# Serialize TTS calls to avoid multiple concurrent processes (memory spike)
_tts_lock = asyncio.Lock()


def _build_wav_header(pcm_bytes: bytes,
                      sample_rate: int = 22050,
                      channels: int = 1,
                      bits: int = 16) -> bytes:
    """Create a minimal RIFF/WAV header for raw PCM data."""
    byte_rate = sample_rate * channels * bits // 8
    block_align = channels * bits // 8
    data_len = len(pcm_bytes)
    chunk_size = 36 + data_len

    hdr = bytearray()
    hdr.extend(b'RIFF')
    hdr.extend((chunk_size).to_bytes(4, 'little'))
    hdr.extend(b'WAVE')
    hdr.extend(b'fmt ')
    hdr.extend((16).to_bytes(4, 'little'))   # Subchunk1Size
    hdr.extend((1).to_bytes(2, 'little'))    # AudioFormat = PCM
    hdr.extend(channels.to_bytes(2, 'little'))
    hdr.extend(sample_rate.to_bytes(4, 'little'))
    hdr.extend(byte_rate.to_bytes(4, 'little'))
    hdr.extend(block_align.to_bytes(2, 'little'))
    hdr.extend(bits.to_bytes(2, 'little'))
    hdr.extend(b'data')
    hdr.extend(data_len.to_bytes(4, 'little'))
    return bytes(hdr)


async def synthesize_wav(text: str) -> bytes:
    """
    Convert text to WAV audio using the Piper CLI binary.
    The function is async and serialized by a lock to avoid multiple
    concurrent subprocesses (which would spike memory usage).
    """
    if not text.strip():
        return b""

    async with _tts_lock:
        # Write input text to a temporary file
        with tempfile.NamedTemporaryFile("w", delete=False, suffix=".txt") as tf:
            tf.write(text)
            txt_path = tf.name

        # Run the Piper CLI, outputting WAV to a temporary file
        # --length-scale 0.7: faster synthesis (lower = faster, slightly less natural)
        # --noise-scale 0.3: reduce noise for cleaner output
        wav_path = txt_path.replace(".txt", ".wav")
        cmd = [
            PIPER_CLI,
            "-m", PIPER_MODEL_PATH,
            "-f", wav_path,
            "-i", txt_path,
            "--length-scale", "0.5",
            "--noise-scale", "0.2",
        ]
        # Debug output – appears in the server log (or terminal if foreground)
        print(f"[TTS] Running: {' '.join(map(shlex.quote, cmd))}")
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            # No env param -> inherits current environment (including venv)
        )
        stdout, stderr = await proc.communicate()
        # Log output regardless of return code for debugging
        if stdout:
            print(f"[TTS] stdout: {stdout[:200]}")  # limit length
        if stderr:
            print(f"[TTS] stderr: {stderr[:200]}")
        # Check return code first
        if proc.returncode != 0:
            err = stderr.decode() if stderr else "unknown error"
            print(f"[TTS] Error: returncode={proc.returncode}, stderr={err}")
            # Clean up temp files before raising
            try:
                os.unlink(txt_path)
            except FileNotFoundError:
                pass
            try:
                os.unlink(wav_path)
            except FileNotFoundError:
                pass
            raise RuntimeError(f"Piper CLI failed (code {proc.returncode}): {err}")

        # If we got here, the process succeeded; attempt to read the WAV file
        wav_data = b""
        try:
            with open(wav_path, "rb") as f:
                wav_data = f.read()
        except FileNotFoundError:
            print(f"[TTS] WAV file not found at {wav_path} after successful subprocess")
            # This should not happen if the CLI succeeded, but handle gracefully
            raise RuntimeError(f"Piper CLI succeeded but output file missing: {wav_path}")

        # Clean up temp files
        try:
            os.unlink(txt_path)
        except FileNotFoundError:
            pass
        try:
            os.unlink(wav_path)
        except FileNotFoundError:
            pass

        return wav_data


# ----------------------------------------------------------------------
# Routes & WebSocket
# ----------------------------------------------------------------------
@app.get("/")
async def index():
    base = os.path.dirname(os.path.abspath(__file__))
    return FileResponse(os.path.join(base, "index.html"))


@app.post("/update_settings")
async def update_settings(params: Dict[str, Any]):  # accept any JSON; we only need the keys we use
    global current_settings
    # Update only the keys we know about; ignore unknown ones.
    for key in ("wake_up_threshold", "stt_speed", "tts_voice_speed",
                "llm_temperature", "noise_filter_level",
                "volume", "gain", "speaker_on", "muted", "model"):
        if key in params:
            val = params[key]
            if isinstance(val, (int, float)):
                current_settings[key] = float(val)
            elif isinstance(val, bool):
                current_settings[key] = bool(val)
            else:
                # Fallback – try to convert to float if it looks numeric,
                # otherwise keep the raw value (unlikely for our use‑case)
                try:
                    current_settings[key] = float(val)
                except ValueError:
                    current_settings[key] = val
    print("Settings updated:", current_settings)
    return {"status": "ok", "settings": current_settings, "model": "qwen:4b"}


@app.post("/tts")
async def tts_endpoint(payload: Dict[str, Any]):  # accept raw JSON for simplicity
    text = payload.get("text", "")
    if not isinstance(text, str) or len(text) > 1000:
        raise HTTPException(status_code=400, detail="Speech text must be under 1000 characters.")
    try:
        wav_bytes = await synthesize_wav(text)
        return Response(content=wav_bytes, media_type="audio/wav")
    except Exception as exc:  # pragma: no cover
        print(f"[TTS] Error: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))


@app.websocket("/ws/audio")
async def audio_ws(ws: WebSocket):
    await ws.accept()
    print(f"[WS] Client connected: {ws.client}")
    try:
        while True:
            data = await ws.receive_text()
            msg = json.loads(data)
            msg_type = msg.get("type", "unknown")
            print(f"[WS] Received: type={msg_type}")

            if msg_type == "location":
                lat = msg.get("lat")
                lng = msg.get("lng")
                if lat is not None and lng is not None:
                    current_settings["location_lat"] = float(lat)
                    current_settings["location_lng"] = float(lng)
                    print(f"[WS] Location updated: {lat}, {lng}")
                elif lat is not None or lng is not None:
                    print(f"[WS] Incomplete location message: {msg}")
                else:
                    # Clear location if both are None
                    current_settings["location_lat"] = None
                    current_settings["location_lng"] = None
                    print(f"[WS] Location cleared")
                continue

            if msg_type == "test_query":
                text = msg.get("text", "")
                print(f"[WS] test_query: {text}")
                # Include location context in AI query
                location = None
                if current_settings.get("location_lat") is not None and current_settings.get("location_lng") is not None:
                    location = f"{current_settings['location_lat']}, {current_settings['location_lng']}"
                reply = await asyncio.to_thread(ai_bridge.query, text, location)
                print(f"[WS] Response: {reply}")
                await ws.send_json({"status": "response", "text": reply})
                if current_settings.get("speaker_on", False) and not current_settings.get("muted", False):
                    wav_bytes = await synthesize_wav(reply)
                    audio_b64 = base64.b64encode(wav_bytes).decode("ascii")
                    await ws.send_json({"status": "audio", "audio": audio_b64})

            elif msg_type == "audio_chunk":
                # PCM chunk from client - stream to Whisper STT
                pcm_bytes = msg.get("pcm", b"")
                print(f"[WS] PCM chunk: {len(pcm_bytes)} bytes")
                # Queue for Whisper processing (simplified: send to AI bridge for STT)
                # In production, this would be sent to a Whisper STT endpoint
                if state.pcm_buffer:
                    state.pcm_buffer += pcm_bytes
                    # Process if we have enough data (e.g., 10 seconds at 22050Hz = 441000 bytes)
                    if len(state.pcm_buffer) >= 441000:
                        print(f"[WS] Processing audio buffer: {len(state.pcm_buffer)} bytes")
                        # Send to AI bridge for STT
                        # Note: This is a placeholder - actual Whisper STT would be implemented here
                        state.pcm_buffer = b""

            elif msg_type == "audio_done":
                pcm_bytes = msg.get("pcm", b"")
                if pcm_bytes:
                    print(f"[WS] audio_done: {len(pcm_bytes)} bytes")
                    # Send entire recording to AI bridge for STT
                    if state.pcm_buffer:
                        pcm_bytes = state.pcm_buffer + pcm_bytes
                        state.pcm_buffer = b""
                    if pcm_bytes:
                        try:
                            # Convert PCM to WAV for STT
                            wav_bytes = _build_wav_header(pcm_bytes, sample_rate=22050)
                            # Use stt_whisper if available, otherwise use AI bridge directly
                            try:
                                reply = await asyncio.to_thread(stt_whisper, pcm_bytes)
                            except Exception as e:
                                print(f"[WS] stt_whisper error: {e}, falling back to AI bridge")
                                reply = await asyncio.to_thread(ai_bridge.query, "AI: (no STT result received)")
                            print(f"[WS] STT result: {reply}")
                            if reply:
                                await ws.send_json({"status": "transcript", "text": reply})
                        except Exception as e:
                            print(f"[WS] audio_done error: {e}")

            elif msg_type == "stt_result":
                text = msg.get("text", "")
                print(f"[WS] STT result: {text}")
                # Send transcript to AI bridge
                if text:
                    reply = await asyncio.to_thread(ai_bridge.query, text)
                    print(f"[WS] Response: {reply}")
                    await ws.send_json({"status": "response", "text": reply})
                    if current_settings.get("speaker_on", False) and not current_settings.get("muted", False):
                        wav_bytes = await synthesize_wav(reply)
                        audio_b64 = base64.b64encode(wav_bytes).decode("ascii")
                        await ws.send_json({"status": "audio", "audio": audio_b64})

            elif msg_type == "use_server_stt":
                enabled = msg.get("enabled", False)
                print(f"[WS] use_server_stt: {enabled}")
                if enabled:
                    state.use_server_stt = True
                    # If we have accumulated PCM, send it for STT
                    if state.pcm_buffer:
                        pcm_bytes = state.pcm_buffer
                        state.pcm_buffer = b""
                        try:
                            reply = await asyncio.to_thread(stt_whisper, pcm_bytes)
                            if reply:
                                await ws.send_json({"status": "transcript", "text": reply})
                                # Continue to stt_result flow
                                if reply:
                                    reply2 = await asyncio.to_thread(ai_bridge.query, reply)
                                    print(f"[WS] AI response: {reply2}")
                                    await ws.send_json({"status": "response", "text": reply2})
                        except Exception as e:
                            print(f"[WS] use_server_stt error: {e}")
                else:
                    state.use_server_stt = False

            else:
                print(f"[WS] Unknown message type: {msg_type}")

    except Exception as e:
        print(f"[WS] error: {e}")
    finally:
        print(f"[WS] Client disconnected: {ws.client}")
        try:
            await ws.close()
        except RuntimeError:
            pass


@app.websocket("/ws/room/{code}")
async def group_room(ws: WebSocket, code: str):
    await room_socket(ws, code)


# =====================================================================
# STT (Speech-to-Text) - Placeholder for Whisper
# =====================================================================
async def stt_whisper(pcm_bytes: bytes) -> str:
    """Convert PCM audio to text using Whisper STT.
    NOTE: Whisper STT is not yet installed. Install a Whisper model to use this.
    Currently returns an error message.
    """
    print(f"[STT] Received {len(pcm_bytes)} bytes of PCM")
    try:
        import whisper
        # Placeholder: actual Whisper implementation would go here
        # (load model, transcribe audio, return transcript)
        return "Whisper STT is not installed. Install with: pip install openai-whisper"
    except ImportError:
        return "STT service not available: whisper not installed"
    except Exception as e:
        print(f"[STT] Error: {e}")
        return f"STT error: {str(e)}"


# ----------------------------------------------------------------------
# In‑memory state
# ----------------------------------------------------------------------
current_settings = {
    "wake_up_threshold": 0.5,
    "stt_speed": 1.0,
    "tts_voice_speed": 1.0,
    "llm_temperature": 0.7,
    "noise_filter_level": 0.3,
    "volume": 1.0,
    "gain": 1.0,
    "speaker_on": False,
    "muted": False,
    "model": "qwen:4b",
    "location_lat": None,
    "location_lng": None,
}

# PCM buffer for streaming audio
class AppState:
    pcm_buffer = b""
    use_server_stt = False
    audio_buffer = b""

state = AppState()

# ----------------------------------------------------------------------
# Entrypoint
# ----------------------------------------------------------------------
if __name__ == "__main__":
    # Note: we assume the virtual environment is activated before running this script.
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        ssl_keyfile="key.pem",
        ssl_certfile="cert.pem",
    )
