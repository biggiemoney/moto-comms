#!/usr/bin/env bash
# Local ride-console launcher. Only manages processes recorded in .run/.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN_DIR="$ROOT/.run"
PYTHON="$ROOT/tuning-web/.venv/bin/python"
CERT="$ROOT/tuning-web/cert.pem"
KEY="$ROOT/tuning-web/key.pem"
HOST="127.0.0.1"
PORT="8000"
MODEL="${MOTO_MODEL:-}"
ACTION="start"

usage() {
  cat <<'HELP'
Usage: ./start_all.sh [--lan] [--port NUMBER] [--model NAME] [--status | --stop]

Starts the browser prototype and Ollama if needed. No models are downloaded.
Default address is HTTPS on localhost. Use --lan to reach it from a phone
on the same network; the development certificate may require browser approval.
HELP
}

while (($#)); do
  case "$1" in
    --lan) HOST="0.0.0.0"; shift ;;
    --port) PORT="${2:?Missing port}"; shift 2 ;;
    --model) MODEL="${2:?Missing model}"; shift 2 ;;
    --status) ACTION="status"; shift ;;
    --stop) ACTION="stop"; shift ;;
    --help|-h) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage; exit 2 ;;
  esac
done
[[ "$PORT" =~ ^[0-9]+$ ]] && ((PORT >= 1 && PORT <= 65535)) || { echo "Invalid port: $PORT" >&2; exit 2; }
REQUESTED_HOST="$HOST"
REQUESTED_PORT="$PORT"
REQUESTED_MODEL="$MODEL"
mkdir -p "$RUN_DIR"

running_pid() {
  local file="$1" pid command_line expected
  [[ -f "$file" ]] || return 1
  read -r pid < "$file"
  [[ "$pid" =~ ^[0-9]+$ ]] && kill -0 "$pid" 2>/dev/null || return 1
  command_line="$(tr '\0' ' ' < "/proc/$pid/cmdline" 2>/dev/null)" || return 1
  expected="uvicorn"
  [[ "$file" == *"ollama.pid" ]] && expected="ollama serve"
  [[ "$command_line" == *"$expected"* ]]
}
load_server_info() {
  [[ -f "$RUN_DIR/server.info" ]] || return 0
  mapfile -t server_info < "$RUN_DIR/server.info"
  HOST="${server_info[0]:-$HOST}"
  PORT="${server_info[1]:-$PORT}"
  MODEL="${server_info[2]:-$MODEL}"
}
ollama_ready() { curl -fsS --max-time 2 http://127.0.0.1:11434/api/tags >/dev/null 2>&1; }
server_ready() { curl -kfsS --max-time 2 "https://127.0.0.1:$PORT/api/status" >/dev/null 2>&1; }

if [[ "$ACTION" == "stop" ]]; then
  for service in server ollama; do
    file="$RUN_DIR/$service.pid"
    if running_pid "$file"; then
      read -r pid < "$file"
      kill "$pid"
      echo "Stopped $service (PID $pid)"
    fi
    [[ ! -f "$file" ]] || unlink "$file"
  done
  [[ ! -f "$RUN_DIR/server.info" ]] || unlink "$RUN_DIR/server.info"
  exit 0
fi

if [[ "$ACTION" == "status" ]]; then
  load_server_info
  if running_pid "$RUN_DIR/server.pid"; then
    read -r pid < "$RUN_DIR/server.pid"
    echo "Web server: running (PID $pid)"
  else
    echo "Web server: not managed by this launcher"
  fi
  if server_ready; then echo "HTTPS: responding on port $PORT"; else echo "HTTPS: unavailable on port $PORT"; fi
  if server_ready; then
    echo "Local address: https://localhost:$PORT"
    if [[ "$HOST" == "0.0.0.0" ]]; then
      LAN_IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
      [[ -z "$LAN_IP" ]] || echo "Phone address: https://$LAN_IP:$PORT"
    fi
  fi
  if ollama_ready; then echo "Ollama: responding on 127.0.0.1:11434"; else echo "Ollama: unavailable"; fi
  echo "Model: ${MODEL:-automatic local selection}"
  if [[ -x /home/biggie/.local/bin/piper && -f /home/biggie/piper/voices/en_GB-alan-low.onnx ]]; then
    echo "Speech: Piper installed"
  else
    echo "Speech: check Piper installation"
  fi
  echo "Logs: $RUN_DIR/server.log and $RUN_DIR/ollama.log"
  exit 0
fi

[[ -x "$PYTHON" ]] || { echo "Missing Python environment: $PYTHON" >&2; exit 1; }
[[ -f "$CERT" && -f "$KEY" ]] || { echo "Missing HTTPS certificate or key in tuning-web/" >&2; exit 1; }
if ! ollama_ready; then
  command -v ollama >/dev/null || { echo "Ollama is not installed. Install it or start a compatible service." >&2; exit 1; }
  echo "Starting Ollama..."
  nohup ollama serve >"$RUN_DIR/ollama.log" 2>&1 </dev/null &
  echo $! >"$RUN_DIR/ollama.pid"
  for _ in {1..20}; do ollama_ready && break; sleep .5; done
  ollama_ready || { echo "Ollama did not start. Check $RUN_DIR/ollama.log" >&2; exit 1; }
else
  echo "Using running Ollama service."
fi

AVAILABLE_MODELS="$(ollama list 2>/dev/null | awk 'NR>1 {print $1}')"
if [[ -z "$MODEL" ]]; then
  if printf '%s\n' "$AVAILABLE_MODELS" | grep -Fxq 'qwen3:1.7b'; then
    MODEL='qwen3:1.7b'
  elif printf '%s\n' "$AVAILABLE_MODELS" | grep -Fxq 'qwen:4b'; then
    MODEL='qwen:4b'
  else
    MODEL="$(printf '%s\n' "$AVAILABLE_MODELS" | grep -v 'Reasoning-Distilled' | head -1)"
  fi
fi
if [[ -z "$MODEL" ]]; then
  echo "No suitable local model found. Install a small model separately, for example: ollama pull qwen3:1.7b"
  MODEL="qwen3:1.7b"
elif ! printf '%s\n' "$AVAILABLE_MODELS" | grep -Fxq "$MODEL"; then
  echo "Model $MODEL is not installed. Install it separately with: ollama pull $MODEL"
  echo "The console will still open, but assistant queries will be unavailable."
fi

if running_pid "$RUN_DIR/server.pid"; then
  read -r pid < "$RUN_DIR/server.pid"
  load_server_info
  echo "Using managed web server (PID $pid)."
  if [[ "$REQUESTED_HOST" != "$HOST" || "$REQUESTED_PORT" != "$PORT" || ( -n "$REQUESTED_MODEL" && "$REQUESTED_MODEL" != "$MODEL" ) ]]; then
    echo "Requested options differ from the running server. Use --stop, then start with the new options."
  fi
elif server_ready; then
  echo "Port $PORT already serves HTTPS. Leaving that server running."
else
  echo "Starting web server..."
  (cd "$ROOT/tuning-web"; MOTO_MODEL="$MODEL" nohup "$PYTHON" -m uvicorn main:app --host "$HOST" --port "$PORT" --ssl-keyfile "$KEY" --ssl-certfile "$CERT" >"$RUN_DIR/server.log" 2>&1 </dev/null & echo $! >"$RUN_DIR/server.pid")
  for _ in {1..30}; do server_ready && break; sleep .2; done
  server_ready || { echo "Web server did not start. Check $RUN_DIR/server.log (port $PORT may be busy)." >&2; exit 1; }
  printf '%s\n%s\n%s\n' "$HOST" "$PORT" "$MODEL" >"$RUN_DIR/server.info"
fi

echo
echo "Moto Comms ride console is ready"
echo "  Local: https://localhost:$PORT"
if [[ "$HOST" == "0.0.0.0" ]]; then
  LAN_IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
  [[ -z "$LAN_IP" ]] || echo "  Phone: https://$LAN_IP:$PORT"
  echo "  Phone access: same Wi-Fi; accept the local development certificate."
else
  echo "  Phone access: restart with ./start_all.sh --lan"
fi
echo "  Model: $MODEL"
echo "  Speech: Piper"
echo "  Status: ./start_all.sh --status"
echo "  Stop: ./start_all.sh --stop"
echo "  Logs: $RUN_DIR/server.log"
