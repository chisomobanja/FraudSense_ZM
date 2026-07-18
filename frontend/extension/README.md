# FraudSense ZM Browser Extension

Chrome extension for instant phone number fraud lookup and scam reporting.

## Features
- **Right-click lookup** — select any phone number on any page, right-click, and "Look up on FraudSense"
- **Auto-detect numbers** — pages are scanned for Zambian phone numbers; hover to see risk score
- **Popup lookup** — click the extension icon to manually enter and look up a number
- **Paste & lookup** — grab a number from your clipboard with one click
- **Quick report** — report scam numbers directly to the community database
- **API key management** — configure your FraudSense API key in settings

## Install (Developer Mode)
1. Open Chrome and go to `chrome://extensions`
2. Enable "Developer mode" (top right)
3. Click "Load unpacked"
4. Select this directory (`frontend/extension`)

## Build for Distribution
```bash
# Zip the extension for Chrome Web Store submission
cd frontend/extension && zip -r ../fraudsense-extension.zip . -x ".*" -x "README.md"
```

## Required Permissions
- `contextMenus` — right-click integration
- `storage` — save API key locally
- `activeTab` — detect phone numbers on the current page
- `host_permissions` — API calls to `fraudsense.zm`

## API
The extension calls `https://api.fraudsense.zm/api/v1/community/lookup/{phone}` with the user's API key.
