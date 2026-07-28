# Flora Agent Installers

Cross-platform installer scripts for provisioning Flora agent nodes.

## Quick Start (scripts)

```bash
# Linux / macOS
bash install.sh <enrollment_token> [api_base_url]

# Any OS (Python 3.6+)
python3 install.py <enrollment_token> [api_base_url]

# Windows (PowerShell 5.1+)
.\install.ps1 -EnrollmentToken <enrollment_token> [-ApiBaseUrl <url>]
```

## Windows GUI Installer (FloraAgent-Setup.exe)

A proper Windows installer with GUI wizard, Windows Service auto-start, and uninstall support.

### Prerequisites (build machine only, not end users)

1. **Inno Setup 6+** — https://jrsoftware.org/isinfo.php
2. **Windows** (the installer must be built on Windows)

### Build

```
build.bat
```

Output: `dist\FloraAgent-Setup-1.0.0.exe`

### What the installer does

1. **GUI wizard** — Prompts for enrollment token and API base URL
2. **Bundles embedded Python** — No external dependencies required on the target machine
3. **Registers agent** — Redeems the token and saves durable credentials
4. **Windows Service** — Installs `FloraAgent` service (auto-start on boot)
5. **Start Menu** — Shortcuts for dashboard, service restart, logs, and uninstall
6. **Event logging** — Registers a Windows Event Log source
7. **Uninstaller** — Cleanly removes service, credentials, and files

### End-user installation

1. Run `FloraAgent-Setup.exe` as Administrator
2. Enter the enrollment token from the Flora dashboard
3. Click through the wizard
4. The agent registers, starts, and heartbeats automatically

### Files installed

| Path | Purpose |
|------|---------|
| `%ProgramFiles%\FloraAgent\flora-agent-runner.py` | Main agent runner (install/uninstall/service) |
| `%ProgramFiles%\FloraAgent\python\` | Embedded Python 3.12 |
| `%ProgramFiles%\FloraAgent\config\credentials.json` | Durable agent credentials |
| `%ProgramFiles%\FloraAgent\data\` | Agent working data |
| `%ProgramFiles%\FloraAgent\logs\agent.log` | Agent log output |
| `%ProgramFiles%\FloraAgent\service-wrapper.bat` | SCM wrapper for Windows Service |

### Silent / enterprise install

```powershell
.\FloraAgent-Setup-1.0.0.exe /VERYSILENT /SUPPRESSMSGBOXES ^
  /COMPONENTS="agent,service" ^
  /LOG="install.log"
```

Silent install skips the enrollment token page; configure `%ProgramFiles%\FloraAgent\config\install.conf` manually after install:

```ini
ENROLLMENT_TOKEN=flora_enroll_your_token_here
API_BASE_URL=http://your-server:8001/api/v1
```

Then run as Admin:
```powershell
& "C:\Program Files\FloraAgent\python\python.exe" "C:\Program Files\FloraAgent\flora-agent-runner.py" --install
```

---

## How each method works

1. Redeems enrollment token via `POST /api/v1/flora/enrollments/redeem`
2. Saves durable credentials (agent_key, agent_secret, agent_auth_token)
3. Agent heartbeats every 60s and can ingest signals

## Agent Auth

After enrollment, agents authenticate via `POST /api/v1/flora/agents/auth` with their `agent_key` + `agent_secret`. Returns `agent_auth_token` used as a Bearer token.

Agents can rotate their secret at any time via `POST /api/v1/flora/agents/rotate-secret`.

## Linux / macOS (systemd)

```bash
sudo cat > /etc/systemd/system/flora-agent.service << EOF
[Unit]
Description=Flora Agent
After=network.target

[Service]
ExecStart=python3 $HOME/.flora/agent/run-agent.py
Restart=always
User=$(whoami)

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload && sudo systemctl enable --now flora-agent
```
