# Moto Comms: first rider pilot

## The shop conversation

**Moto Comms is a voice-first ride copilot for riders who want useful help through their earbuds without handling their phone.** The current prototype can answer questions, speak replies, check weather, prepare Google Maps searches and destination links, and connect two riders in a voice room.

This is an early pilot, not a production safety or navigation product. Google Maps handles navigation. Phone calls, SMS delivery, music control, background listening, and dependable group comms over cellular are not implemented yet.

## First pilot goal

Find out whether riders can use the assistant comfortably with their phone mounted or put away, hear replies through their own earbuds, and trust what it says while parked and during a controlled ride.

Start with 3–5 local riders, one phone model at a time where practical, and short sessions. Begin parked. Only test audio while moving on a familiar route with a passenger or in a controlled setting; the rider should not look at or handle the screen while moving.

## Pilot scope

- Android phone browser opens the existing Moto Comms page over the test Wi-Fi/LAN setup.
- Rider tries typed and tap-to-speak questions, spoken answers, Weather, Where am I?, Fuel stop, and a Maps destination.
- Two riders try room-code joining and push-to-talk while stationary.
- Record observations manually. Do not collect location history or conversation transcripts by default.

## What to learn

After each session ask:

1. Could you start it and connect your earbuds without help?
2. Did speech recognition understand you in a helmet?
3. Could you hear and understand the reply at normal riding speed?
4. Did location, weather, fuel search, and Maps behave as expected?
5. Which one action would make you use this again?
6. Would you try another session, recommend it, or pay for it? What would need to change first?

Track setup time, successful voice requests, misunderstood requests, time to spoken answer, audio dropouts, battery change over the session, and any moment the rider needed to look at or touch the screen.

## Pass conditions for the next build

- A new tester can get to the assistant and connect earbuds in under five minutes.
- At least 4 of 5 riders can complete the core parked tasks without coaching.
- Riders can hear and understand replies; any speech or headset-routing failures are written down with phone and earbud models.
- No one mistakes a browser estimate for a verified location or the app for turn-by-turn navigation.
- At least 3 riders name a specific action they want to use again.

These are learning gates for choosing the next work, not claims for marketing.

## Technical path

### Pilot now

Use the existing browser app and this system as the Ollama/Piper backend. Test only on a trusted network. The LAN prototype is not a public service: it has no rider accounts, production certificate, abuse controls, or dependable internet reachability.

### First Android build

The `mobile/` directory is only a Gradle scaffold; it has no app screens yet. Build a small Android companion that provides the ride console, native location, audio input/output, Maps handoff, and a clear connection setting for the current backend. Keep the AI call on the user's server during the first internal tests. Do not add continuous background listening or automatic phone actions to this build.

### Before inviting outside riders

Move the backend to a secured HTTPS deployment or add a private tunnel with authentication and rate limits. Add clear consent and controls for location and transcript handling. Test network loss and reconnect. Keep AI actions behind explicit rider confirmation.

### Scale after evidence

Keep the model behind a backend API so the app can start with the local Ollama service and later use hosted inference without a client rewrite. Compare response delay, cost, reliability, and privacy before moving traffic. Consider on-device inference for selected offline commands only after testing real phones for speed, battery, and heat.

## Shop demo kit

Before a sales conversation, prepare:

- A 90-second demo on a real Android phone and the rider's earbuds.
- This one-page pilot plan and a list of what works today versus what is planned.
- A short rider feedback form and a way to collect phone/earbud models and failures with consent.
- A proposed 3–5 rider test with dates, a shop contact, and a follow-up to review results.

Do not promise Play Store availability, hands-free phone control, offline AI, or safe use while moving until those parts have been built and tested.

## Current next step

Run the first parked test on the Android phone already available, using the LAN address printed by `./start_all.sh --lan`. Capture what worked, what failed, phone/earbud model, and approximate answer delay in a copy of the notes below.

### Session notes

| Date | Phone / Android | Earbuds | Task | Result / delay | Rider feedback |
|---|---|---|---|---|---|
| | | | | | |
