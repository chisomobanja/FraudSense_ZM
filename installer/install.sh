#!/usr/bin/env bash
set -euo pipefail

# Flora Agent Installer — Linux / macOS
# Usage: bash install.sh <enrollment_token> [api_base_url]
#
# Downloads, configures, and enrolls a Flora agent node.
# The agent registers with durable credentials and begins heartbeating.

FLORA_ENROLL_TOKEN="${1:-}"
API_BASE="${2:-http://localhost:8001/api/v1}"
INSTALL_DIR="${HOME}/.flora/agent"
BIN_DIR="${INSTALL_DIR}/bin"
CONFIG_DIR="${INSTALL_DIR}/config"
DATA_DIR="${INSTALL_DIR}/data"
AGENT_SCRIPT="${BIN_DIR}/flora-agent"

if [ -z "$FLORA_ENROLL_TOKEN" ]; then
  echo "Usage: bash install.sh <enrollment_token> [api_base_url]"
  echo ""
  echo "Get an enrollment token from the Flora dashboard:"
  echo "  POST /flora/enrollments"
  exit 1
fi

echo "=== Flora Agent Installer ==="
echo "API Base:    ${API_BASE}"
echo "Install Dir: ${INSTALL_DIR}"
echo ""

# Create directories
mkdir -p "${BIN_DIR}" "${CONFIG_DIR}" "${DATA_DIR}"

# Redeem enrollment token
echo "[1/3] Redeeming enrollment token..."
REDEEM_RESPONSE=$(curl -s -X POST "${API_BASE}/flora/enrollments/redeem" \
  -H "Content-Type: application/json" \
  -d "$(cat <<EOF
{
  "token": "${FLORA_ENROLL_TOKEN}",
  "name": "flora-$(hostname)-$(date +%s)",
  "agent_type": "transaction_watcher",
  "version": "1.0.0",
  "capabilities": ["transaction_scoring", "heartbeat", "signal_ingest"],
  "config": {"mode": "watch", "interval_seconds": 60}
}
EOF
)")

AGENT_ID=$(echo "${REDEEM_RESPONSE}" | python3 -c "import sys,json; print(json.load(sys.stdin).get('id',''))" 2>/dev/null || echo "")
AGENT_KEY=$(echo "${REDEEM_RESPONSE}" | python3 -c "import sys,json; print(json.load(sys.stdin).get('agent_key',''))" 2>/dev/null || echo "")
AGENT_SECRET=$(echo "${REDEEM_RESPONSE}" | python3 -c "import sys,json; print(json.load(sys.stdin).get('agent_secret',''))" 2>/dev/null || echo "")
AGENT_AUTH_TOKEN=$(echo "${REDEEM_RESPONSE}" | python3 -c "import sys,json; print(json.load(sys.stdin).get('agent_auth_token',''))" 2>/dev/null || echo "")

if [ -z "${AGENT_ID}" ]; then
  echo "ERROR: Enrollment failed. Response:"
  echo "${REDEEM_RESPONSE}"
  exit 1
fi

echo "  Agent ID:    ${AGENT_ID}"
echo "  Agent Key:   ${AGENT_KEY}"
echo ""

# Save credentials
echo "[2/3] Saving credentials..."
cat > "${CONFIG_DIR}/credentials.json" <<CREDEOF
{
  "agent_id": "${AGENT_ID}",
  "agent_key": "${AGENT_KEY}",
  "agent_secret": "${AGENT_SECRET}",
  "agent_auth_token": "${AGENT_AUTH_TOKEN}",
  "api_base": "${API_BASE}",
  "tenant_id": ""
}
CREDEOF
chmod 600 "${CONFIG_DIR}/credentials.json"
echo "  Credentials saved to ${CONFIG_DIR}/credentials.json"

# Create the agent runner script
echo "[3/3] Creating agent runner..."
cat > "${AGENT_SCRIPT}" <<'AGENTSCRIPT'
#!/usr/bin/env python3
"""Flora agent — lightweight watcher that heartbeats and reports signals."""

import json, os, sys, time, uuid, signal as sig
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.error import URLError

CONFIG_DIR = os.path.expanduser("~/.flora/agent/config")
CRED_FILE = os.path.join(CONFIG_DIR, "credentials.json")

def load_creds():
    with open(CRED_FILE) as f:
        return json.load(f)

def api_post(path, data, creds):
    url = f"{creds['api_base']}{path}"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {creds['agent_auth_token']}",
    }
    req = Request(url, data=json.dumps(data).encode(), headers=headers, method="POST")
    try:
        with urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except URLError as e:
        print(f"  API error: {e}", flush=True)
        return None

def heartbeat(creds):
    return api_post(f"/flora/agents/{creds['agent_id']}/heartbeat", {
        "status": "online",
        "health_score": 1.0,
        "details": {"source": "flora-agent", "uptime": time.time()},
    }, creds)

def main():
    print("Flora agent starting...", flush=True)
    creds = load_creds()
    print(f"  Agent: {creds['agent_key']}", flush=True)
    interval = int(json.loads(open(os.path.join(os.path.dirname(CONFIG_DIR), "config", "credentials.json")).read()).get("config", {}).get("interval_seconds", 60))

    running = True
    def handle_stop(signum, frame):
        nonlocal running
        running = False

    sig.signal(sig.SIGINT, handle_stop)
    sig.signal(sig.SIGTERM, handle_stop)

    while running:
        print(f"[{datetime.now(timezone.utc).isoformat()}] Heartbeat...", flush=True)
        hb = heartbeat(creds)
        if hb:
            print(f"  Status: {hb.get('status')}", flush=True)
        time.sleep(interval)

if __name__ == "__main__":
    main()
AGENTSCRIPT
chmod +x "${AGENT_SCRIPT}"

echo ""
echo "=== Installation complete ==="
echo ""
echo "Agent runner: ${AGENT_SCRIPT}"
echo "Credentials:  ${CONFIG_DIR}/credentials.json"
echo ""
echo "To start the agent:"
echo "  python3 ${AGENT_SCRIPT}"
echo ""
echo "To run as a systemd service (Linux):"
echo "  cat > /etc/systemd/system/flora-agent.service << EOF"
echo "  [Unit]"
echo "  Description=Flora Agent"
echo "  After=network.target"
echo ""
echo "  [Service]"
echo "  ExecStart=python3 ${AGENT_SCRIPT}"
echo "  Restart=always"
echo "  User=$(whoami)"
echo ""
echo "  [Install]"
echo "  WantedBy=multi-user.target"
echo "  EOF"
echo "  sudo systemctl daemon-reload && sudo systemctl enable --now flora-agent"
AGENTSCRIPT

chmod +x /home/chisomobanja/FraudSense_ZM/installer/install.sh

<｜｜DSML｜｜parameter name="filePath" string="true">/home/chisomobanja/FraudSense_ZM/installer/install.sh