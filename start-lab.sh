#!/usr/bin/env bash
# Create private credentials if needed, start the lab, pull the model and seed sample data.
set -euo pipefail
cd "$(dirname "$0")"
umask 077

if [ ! -f .env ]; then
  if [ -n "$(docker ps -aq --filter name=security-range-)" ]; then
    echo "security-range-* containers exist but .env does not." >&2
    echo "Restore .env, or remove the old containers with 'docker compose down' from the old checkout." >&2
    exit 1
  fi
  echo "Splunk 10 requires acceptance of the Splunk General Terms:"
  echo "  https://www.splunk.com/en_us/legal/splunk-general-terms.html"
  read -r -p "Type 'accept' to accept them: " answer
  [ "$answer" = accept ] || { echo "Terms not accepted. Nothing was started."; exit 1; }
  rnd() { od -An -N"$1" -tx1 /dev/urandom | tr -d ' \n'; }
  cat > .env <<EOF
SPLUNK_PASSWORD=P1!$(rnd 16)
SPLUNK_GENERAL_TERMS=--accept-sgt-current-at-splunk-com
SPLUNK_HEC_TOKEN=$(cat /proc/sys/kernel/random/uuid)
LITELLM_MASTER_KEY=sk-$(rnd 16)
WEBUI_SECRET_KEY=$(rnd 32)
BIFROST_VIRTUAL_KEY=sk-bf-$(rnd 24)
EOF
  echo "Created .env with new private credentials."
fi

(umask 022; mkdir -p logs)
docker compose up -d           # waits for Splunk to become healthy
docker compose exec -T ollama ollama pull llama3.2:latest
# Cap answer length so one runaway generation cannot block the shared CPU-only Ollama.
docker compose exec -T ollama sh -c 'printf "FROM llama3.2:latest\nPARAMETER num_predict 1024\n" > /tmp/Modelfile && ollama create llama3.2:latest -f /tmp/Modelfile'
python3 seed_mcp.py
echo "Splunk: http://localhost:8000  user: admin  password: SPLUNK_PASSWORD in .env"
