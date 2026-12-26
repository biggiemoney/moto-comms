# Moto Comms

Moto Comms is an early browser prototype for a motorcycle ride assistant and rider-to-rider voice app. The current working app lives in `tuning-web/`. The interface keeps the assistant, voice input, service status, group voice status, and common requests on one screen.

## Run the prototype

```bash
./start_all.sh
```

Open the address printed by the script, usually **https://localhost:8000**. For a phone on the same Wi-Fi, run `./start_all.sh --lan` and use the printed phone address. The current HTTPS certificate is for development, so your browser may ask you to accept it. Localhost mode is the default so the prototype does not expose its unauthenticated AI endpoint to the network by accident.

```bash
./start_all.sh --status
./start_all.sh --stop
./start_all.sh --model qwen3:1.7b
./start_all.sh --port 8443 --lan
```

The launcher checks for an existing Ollama service and local model. It does not download anything or kill unrelated processes. It prefers `qwen3:1.7b` when installed, then `qwen:4b`, then other local models. Pass `--model` to choose explicitly. Server logs are in `.run/server.log`.

### Try a two-rider room

Start with `./start_all.sh --lan` and open the printed phone address on two phones on the same Wi-Fi. On the first phone, tap **New** and share its room code. Enter that code and tap **Join** on the second phone. Allow microphone access on both. The default mode is **push to talk**: hold the talk button to transmit. Tap **Mode** to switch to **open mic**. The phone or earbuds selected by the operating system handle audio output. This flow still needs a real two-phone field test.

## What works today

- Typed questions answered by a local Ollama model, with recent conversation kept in this browser until cleared.
- Tap to speak in browsers with SpeechRecognition support. Browser speech recognition may use a remote service and needs microphone permission.
- Optional spoken replies from the installed Piper voice.
- Explicit location sharing for assistant context. “Where am I?” asks the browser for fresh coordinates and offers a Maps link. Coordinates alone cannot name a street or supply live traffic or weather.
- One-screen rider console and common request buttons. Unconnected phone, map, and music actions get immediate, explicit responses.
- Two-rider group voice pilot using a shared room code and WebRTC. Riders can hold to talk or switch to open mic. The server relays connection setup; audio goes between browsers.
- A route canvas that turns a destination into a Google Maps link. Send it to the other connected rider in the room, open Maps, use the phone's Share sheet, or copy the link. Each recipient starts from their own location.
- The Fuel stop shortcut reports the browser's estimated coordinates and opens a Google Maps search. The route canvas lets the rider choose Maps' current location, enter a starting place, or explicitly use checked browser coordinates. Maps determines the results; the app does not claim to know which station is closest.
- The Weather shortcut requests fresh browser location, fetches current temperature, conditions, wind, and gusts from Open-Meteo, shows the source in chat, and speaks the summary with Piper. If location or the weather provider is unavailable, it says so.

## What still needs building

The group voice pilot is intended for two phones on the same Wi-Fi. It has no login, TURN relay, recording, or background audio support, so it is not ready for internet riding groups. Route cards reach only riders currently connected to the room; there is no offline delivery. The route canvas creates a link; Maps calculates the actual route. The prototype cannot place calls, send SMS itself, control music, provide live routes or named-place lookup, or keep listening while the browser is in the background. The interface labels those capabilities accordingly. The `mobile/` directory is a Gradle scaffold with no app screens yet.

Open-Meteo's free API is for non-commercial development. A product sold to riders needs a commercial weather plan and an `OPEN_METEO_API_KEY`; the server then uses Open-Meteo's customer endpoint. Weather is an estimate, not an observation at the rider's exact spot.

See [PRODUCT_DIRECTION.md](PRODUCT_DIRECTION.md) for the product path and key decisions.
See [PILOT_PLAN.md](PILOT_PLAN.md) for the first rider test and shop demo outline.
