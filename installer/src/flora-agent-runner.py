#!/usr/bin/env python3
"""
Flora Agent Runner — Windows Service host.
Compiled to flora-agent-runner.exe by build.bat.
Modes: --install, --uninstall, --service, --dashboard, --restart-service
"""

import json
import os
import sys
import time
import signal
import subprocess
import urllib.request
import urllib.error
import webbrowser
from datetime import datetime, timezone

INSTALL_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_DIR = os.path.join(INSTALL_DIR, "config")
DATA_DIR = os.path.join(INSTALL_DIR, "data")
LOGS_DIR = os.path.join(INSTALL_DIR, "logs")
CRED_FILE = os.path.join(CONFIG_DIR, "credentials.json")
CONF_FILE = os.path.join(CONFIG_DIR, "install.conf")


def log(msg):
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    os.makedirs(LOGS_DIR, exist_ok=True)
    with open(os.path.join(LOGS_DIR, "agent.log"), "a") as f:
        f.write(line + "\n")


def api_post(path, data, token=None):
    creds = _load_creds()
    url = f"{creds['api_base']}{path}"
    body = json.dumps(data).encode()
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    elif creds.get("agent_auth_token"):
        headers["Authorization"] = f"Bearer {creds['agent_auth_token']}"
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        log(f"HTTP {e.code}: {body}")
        return None
    except urllib.error.URLError as e:
        log(f"Connection error: {e.reason}")
        return None


def _load_creds():
    if os.path.exists(CRED_FILE):
        with open(CRED_FILE) as f:
            return json.load(f)
    return {}


def _save_creds(creds):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(CRED_FILE, "w") as f:
        json.dump(creds, f, indent=2)
    log(f"Credentials saved to {CRED_FILE}")


def _find_python():
    bundled = os.path.join(INSTALL_DIR, "python", "python.exe")
    if os.path.exists(bundled):
        return bundled
    return sys.executable


def cmd_install(token, api_base):
    log(f"Installing Flora agent with token: {token[:20]}...")
    resp = api_post("/flora/enrollments/redeem", {
        "token": token,
        "name": f"flora-{os.environ.get('COMPUTERNAME', 'windows')}-{int(time.time())}",
        "agent_type": "transaction_watcher",
        "version": "1.0.0",
        "capabilities": ["transaction_scoring", "heartbeat", "signal_ingest"],
        "config": {"mode": "watch", "interval_seconds": 60},
    })
    if not resp or not resp.get("id"):
        log("ERROR: Enrollment failed. Check token and API URL.")
        return False

    _save_creds({
        "agent_id": resp["id"],
        "agent_key": resp["agent_key"],
        "agent_secret": resp.get("agent_secret", ""),
        "agent_auth_token": resp.get("agent_auth_token", ""),
        "api_base": api_base,
        "tenant_id": "",
    })
    log(f"Agent enrolled: {resp['agent_key']}")
    _install_service()
    return True


def _install_service():
    python_exe = _find_python()
    runner = os.path.join(INSTALL_DIR, "flora-agent-runner.exe")
    service_cmd = f'"{runner}" --service'
    try:
        subprocess.run([
            "sc.exe", "create", "FloraAgent",
            "binPath=", service_cmd,
            "start=", "auto",
            "DisplayName=", "Flora Agent (FraudSense)",
        ], check=True, capture_output=True)
        subprocess.run(["sc.exe", "description", "FloraAgent",
            "Monitors transactions and reports signals to FraudSense Flora control plane."],
            check=True, capture_output=True)
        subprocess.run(["sc.exe", "start", "FloraAgent"], check=True, capture_output=True)
        log("FloraAgent service installed and started.")
    except subprocess.CalledProcessError as e:
        err = e.stderr.decode() if e.stderr else str(e)
        log(f"Service install warning: {err}")


def cmd_uninstall():
    try:
        subprocess.run(["sc.exe", "stop", "FloraAgent"], capture_output=True, timeout=15)
    except Exception:
        pass
    try:
        subprocess.run(["sc.exe", "delete", "FloraAgent"], capture_output=True)
    except Exception:
        pass
    for f in [CRED_FILE, CONF_FILE]:
        if os.path.exists(f):
            os.remove(f)
    log("Flora agent uninstalled.")


def cmd_service():
    log("Flora agent service starting...")
    creds = _load_creds()
    if not creds.get("agent_key"):
        log("ERROR: No credentials found. Run --install first.")
        return

    interval = 60
    running = True

    def handle_stop(signum, frame):
        nonlocal running
        running = False
    signal.signal(signal.SIGINT, handle_stop)
    signal.signal(signal.SIGTERM, handle_stop)

    while running:
        try:
            log("Heartbeat...")
            hb = api_post(f"/flora/agents/{creds['agent_id']}/heartbeat", {
                "status": "online",
                "health_score": 1.0,
                "details": {"source": "flora-agent-windows", "uptime": time.time()},
            }, token=creds.get("agent_auth_token"))
            if hb:
                log(f"  Status: {hb.get('status')}")
        except Exception as e:
            log(f"Error: {e}")
        for _ in range(interval):
            if not running:
                break
            time.sleep(1)
    log("Flora agent service stopped.")


def cmd_dashboard():
    creds = _load_creds()
    base = creds.get("api_base", "http://fraudsense.zm").replace("/api/v1", "").replace("/api", "")
    webbrowser.open(f"{base}/flora")


def cmd_restart_service():
    try:
        subprocess.run(["sc.exe", "stop", "FloraAgent"], capture_output=True, timeout=15)
    except Exception:
        pass
    time.sleep(2)
    try:
        subprocess.run(["sc.exe", "start", "FloraAgent"], capture_output=True)
        log("FloraAgent service restarted.")
    except Exception as e:
        log(f"Failed to restart service: {e}")


def main():
    if len(sys.argv) < 2:
        cmd_service()
        return

    if "--install" in sys.argv:
        args = {k: v for k, v in (a.split("=", 1) for a in sys.argv[1:] if "=" in a)}
        token = args.get("--token", "")
        api_base = args.get("--api", "http://localhost:8001/api/v1")
        if not token and os.path.exists(CONF_FILE):
            with open(CONF_FILE) as f:
                for line in f:
                    if line.startswith("ENROLLMENT_TOKEN="):
                        token = line.strip().split("=", 1)[1]
                    if line.startswith("API_BASE_URL="):
                        api_base = line.strip().split("=", 1)[1]
        if not token:
            print("ERROR: --token=<enrollment_token> is required")
            sys.exit(1)
        if not cmd_install(token, api_base):
            sys.exit(1)

    elif "--uninstall" in sys.argv:
        cmd_uninstall()

    elif "--service" in sys.argv:
        cmd_service()

    elif "--dashboard" in sys.argv:
        cmd_dashboard()

    elif "--restart-service" in sys.argv:
        cmd_restart_service()

    else:
        cmd_service()


if __name__ == "__main__":
    main()
