# Product direction: assistant + rider comms

## Product promise

One touch or voice request should let a rider get a short answer, communicate with their group, and control supported phone services while audio stays in their earbuds. Text remains visible for review when stopped. The riding screen should fit in one viewport with large, simple actions.

## What the project history shows

The old dashboard had four canned prompts: weather in Woodbury, ETA to a castle, nearest fuel station, and calling home. A server log records two actual spoken tests: “hey moto can you hear me you got your ears on” and “do we have a wake word programmed in this program.” I found no evidence of a working wake word, live maps, phone calling, or rider audio transport. The prior server speech recognition path is a placeholder.

## Suggested build order

1. **Browser pilot:** Test the new one-screen interface, Piper playback, typed queries, and tap-to-talk with a few riders and earbuds. Measure answer latency, speech recognition failures, and whether replies can be heard over wind noise. Keep commands honest about unavailable integrations.
2. **Useful assistant actions:** The browser now prepares Google Maps links from destinations, opens a Maps search for fuel, requests fresh coordinates for “where am I?”, and fetches current weather estimates from Open-Meteo. It opens a native Share sheet for rider-selected messaging. Add providers to name the current place and report verified traffic, nearby businesses, and route details. A commercial weather subscription is needed before selling the app. Ask before sending a message or placing a call. Let the model explain or fill parameters; never let free-form model text silently execute a phone action.
3. **Two-rider voice pilot:** The browser now has room codes, WebRTC signaling, push-to-talk, and open mic for a same-Wi-Fi trial. Test Bluetooth earbud mic and speaker routing on two real phones. Authentication, TURN relay, reliable reconnect, audio ducking, and wider groups follow after that test.
4. **Android companion:** Move microphone capture, push-to-talk or wake detection, phone integrations, and persistent ride audio to Android where background audio and permissions can be handled deliberately. Keep the browser console as a testing and setup surface.
5. **Sellable release:** Add accounts, privacy controls for location and transcripts, reliable reconnect, subscriptions only after a successful rider pilot, support tools, and field testing for battery, heat, and cellular dropouts.

## Model and voice choice

The launcher prefers a model already installed locally. The previously installed Qwen 3.5 2B reasoning variant gave an empty answer after 54 seconds, then repeated “Thinking” instead of answering when thinking was disabled. Qwen 3 1.7B is now installed; tested answers took about 38 seconds on a first request and 13 seconds on a later riding question. Latency remains an important limitation for use while moving. Gemma 4 E4B is an interesting later comparison, but its standard Ollama package is roughly 6.6–9.5 GB and is a poor fit for this machine's current memory pressure. Keep Piper for speech synthesis on this hardware. Browser SpeechRecognition is convenient for a pilot but may rely on a cloud service and does not give reliable background listening; an Android speech path will need separate evaluation.

## Ride canvas

Keep the riding console compact. Open the canvas on demand for route links now, then add map previews, shared stop photos, weather images, and other group media. The route canvas can broadcast a destination to riders currently connected to the room; offline group messages and SMS delivery come later. Prefer spoken summaries while moving and larger visuals when stopped. A Maps URL needs no API key; displaying a live embedded Google map is a separate integration that needs a Google Cloud key and billing setup. A shared route link omits the sender's origin so each rider opens directions from their own device location.

## Open decisions

- Which earbud button, if any, should control push-to-talk when an Android companion exists?
- Which maps, weather, music, and messaging services should be connected first?
- Should the assistant run on a rider's phone, a hosted server, or a hybrid setup?
- What is an acceptable response delay over a real cellular connection?
