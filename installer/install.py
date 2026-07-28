#!/usr/bin/env python3
"""
Flora Agent Installer — Windows (PowerShell alternative)
Run: python install.py <enrollment_token> [api_base_url]

Cross-platform Python installer that works on Windows, Linux, and macOS.
"""

import json
import os
import sys
import time
import urllib.request
import urllib.error

FLORA_ENROLL_TOKEN = sys.argv[1] if len(sys.argv) > 1 else ""
API_BASE = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8001/api/v1"

if not FLORA_ENROLL_TOKEN:
    print("Usage: python install.py <enrollment_token> [api_base_url]")
    sys.exit(1)

INSTALL_DIR = os.path.expanduser("~/.flora/agent")
CONFIG_DIR = os.path.join(INSTALL_DIR, "config")
DATA_DIR = os.path.join(INSTALL_DIR, "data")
CRED_FILE = os.path.join(CONFIG_DIR, "credentials.json")

os.makedirs(CONFIG_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)


def api_post(path, data, token=None):
    url = f"{API_BASE}{path}"
    body = json.dumps(data).encode()
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        print(f"  HTTP {e.code}: {e.read().decode()}")
        return None
    except urllib.error.URLError as e:
        print(f"  Connection error: {e.reason}")
        return None


print("=== Flora Agent Installer ===")
print(f"API Base:    {API_BASE}")
print(f"Install Dir: {INSTALL_DIR}")
print()

print("[1/3] Redeeming enrollment token...")
resp = api_post("/flora/enrollments/redeem", {
    "token": FLORA_ENROLL_TOKEN,
    "name": f"flora-{os.uname().nodename if hasattr(os, 'uname') else 'host'}-{int(time.time())}",
    "agent_type": "transaction_watcher",
    "version": "1.0.0",
    "capabilities": ["transaction_scoring", "heartbeat", "signal_ingest"],
    "config": {"mode": "watch", "interval_seconds": 60},
})

if not resp or not resp.get("id"):
    print("ERROR: Enrollment failed.")
    sys.exit(1)

agent_id = resp["id"]
agent_key = resp["agent_key"]
agent_secret = resp.get("agent_secret", "")
agent_auth_token = resp.get("agent_auth_token", "")
print(f"  Agent ID:    {agent_id}")
print(f"  Agent Key:   {agent_key}")
print()

print("[2/3] Saving credentials...")
creds = {
    "agent_id": agent_id,
    "agent_key": agent_key,
    "agent_secret": agent_secret,
    "agent_auth_token": agent_auth_token,
    "api_base": API_BASE,
    "tenant_id": "",
}
with open(CRED_FILE, "w") as f:
    json.dump(creds, f, indent=2)
os.chmod(CRED_FILE, 0o600)
print(f"  Credentials saved to {CRED_FILE}")
print()

print("[3/3] Creating agent runner script...")
runner_code = r'''#!/usr/bin/env python3
"""Flora agent — lightweight watcher that heartbeats and reports signals."""
import json, os, time, uuid, signal as sig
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
    interval = 60

    running = True
    def handle_stop(signum, frame):
        nonlocal running
        running = False
    signal.signal(signal.SIGINT, handle_stop)
    signal.signal(signal.SIGTERM, handle_stop)

    while running:
        print(f"[{datetime.now(timezone.utc).isoformat()}] Heartbeat...", flush=True)
        hb = heartbeat(creds)
        if hb:
            print(f"  Status: {hb.get('status')}", flush=True)
        time.sleep(interval)

if __name__ == "__main__":
    main()
'''

runner_path = os.path.join(INSTALL_DIR, "run-agent.py")
with open(runner_path, "w") as f:
    f.write(runner_code)
os.chmod(runner_path, 0o755)

print(f"  Runner: {runner_path}")
print()
print("=== Installation complete ===")
print()
print("To start the agent:")
print(f"  python3 {runner_path}")
print()
print("On Windows, you can create a Scheduled Task to run on startup:")
print(f'  schtasks /create /tn "FloraAgent" /tr "python {runner_path}" /sc minute /mo 60 /f')
