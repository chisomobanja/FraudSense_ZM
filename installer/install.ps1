#Requires -Version 5.1
<#
.SYNOPSIS
    Flora Agent Installer — Windows
.DESCRIPTION
    Downloads and enrolls a Flora agent on Windows using PowerShell.
.PARAMETER EnrollmentToken
    The enrollment token from the Flora dashboard.
.PARAMETER ApiBaseUrl
    Optional API base URL (default: http://localhost:8001/api/v1)
.EXAMPLE
    .\install.ps1 "flora_enroll_abc123"
    .\install.ps1 "flora_enroll_abc123" "https://fraudsense.zm/api/v1"
#>

param(
    [Parameter(Mandatory = $true)]
    [string]$EnrollmentToken,

    [Parameter(Mandatory = $false)]
    [string]$ApiBaseUrl = "http://localhost:8001/api/v1"
)

$ErrorActionPreference = "Stop"
$InstallDir = "$env:USERPROFILE\.flora\agent"
$ConfigDir = "$InstallDir\config"
$DataDir = "$InstallDir\data"
$CredFile = "$ConfigDir\credentials.json"

Write-Host "=== Flora Agent Installer (Windows) ===" -ForegroundColor Cyan
Write-Host "API Base:    $ApiBaseUrl"
Write-Host "Install Dir: $InstallDir"
Write-Host ""

# Create directories
New-Item -ItemType Directory -Path $ConfigDir -Force | Out-Null
New-Item -ItemType Directory -Path $DataDir -Force | Out-Null

# Redeem enrollment token
Write-Host "[1/3] Redeeming enrollment token..." -ForegroundColor Yellow
$body = @{
    token       = $EnrollmentToken
    name        = "flora-$env:COMPUTERNAME-$(Get-Date -Format 'yyyyMMddHHmmss')"
    agent_type  = "transaction_watcher"
    version     = "1.0.0"
    capabilities = @("transaction_scoring", "heartbeat", "signal_ingest")
    config      = @{ mode = "watch"; interval_seconds = 60 }
} | ConvertTo-Json

try {
    $response = Invoke-RestMethod -Uri "$ApiBaseUrl/flora/enrollments/redeem" `
        -Method Post `
        -ContentType "application/json" `
        -Body $body `
        -TimeoutSec 30
} catch {
    Write-Host "ERROR: Enrollment failed: $_" -ForegroundColor Red
    exit 1
}

$agentId = $response.id
$agentKey = $response.agent_key
$agentSecret = $response.agent_secret
$agentAuthToken = $response.agent_auth_token

Write-Host "  Agent ID:    $agentId"
Write-Host "  Agent Key:   $agentKey"
Write-Host ""

# Save credentials
Write-Host "[2/3] Saving credentials..." -ForegroundColor Yellow
$creds = @{
    agent_id         = $agentId
    agent_key        = $agentKey
    agent_secret     = $agentSecret
    agent_auth_token = $agentAuthToken
    api_base         = $ApiBaseUrl
    tenant_id        = ""
} | ConvertTo-Json

Set-Content -Path $CredFile -Value $creds -Force
Write-Host "  Credentials saved to $CredFile"
Write-Host ""

# Create runner script
Write-Host "[3/3] Creating agent runner..." -ForegroundColor Yellow
$runnerPath = "$InstallDir\run-agent.ps1"
$runnerContent = @'
#Requires -Version 5.1
param(
    [int]$IntervalSeconds = 60
)

$ConfigDir = "$env:USERPROFILE\.flora\agent\config"
$CredFile = "$ConfigDir\credentials.json"

function Load-Creds {
    $content = Get-Content $CredFile -Raw | ConvertFrom-Json
    return $content
}

function Send-Heartbeat {
    param($Creds)
    $url = "$($Creds.api_base)/flora/agents/$($Creds.agent_id)/heartbeat"
    $body = @{
        status = "online"
        health_score = 1.0
        details = @{ source = "flora-agent-windows"; uptime = [int](Get-Date -UFormat %s) }
    } | ConvertTo-Json

    try {
        $resp = Invoke-RestMethod -Uri $url -Method Post -ContentType "application/json" -Body $body -TimeoutSec 30
        Write-Host "  Status: $($resp.status)"
    } catch {
        Write-Host "  Heartbeat failed: $_"
    }
}

Write-Host "Flora agent starting..." -ForegroundColor Cyan
$creds = Load-Creds
Write-Host "  Agent: $($creds.agent_key)"

while ($true) {
    $ts = Get-Date -Format "yyyy-MM-ddTHH:mm:ssZ"
    Write-Host "[$ts] Heartbeat..." -ForegroundColor Gray
    Send-Heartbeat -Creds $creds
    Start-Sleep -Seconds $IntervalSeconds
}
'@

Set-Content -Path $runnerPath -Value $runnerContent -Force
Write-Host "  Runner: $runnerPath"
Write-Host ""

Write-Host "=== Installation complete ===" -ForegroundColor Green
Write-Host ""
Write-Host "To start the agent:"
Write-Host "  powershell -ExecutionPolicy Bypass -File $runnerPath"
Write-Host ""
Write-Host "To run as a scheduled task on startup:"
Write-Host '  $action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-ExecutionPolicy Bypass -File $runnerPath"'
Write-Host '  $trigger = New-ScheduledTaskTrigger -AtStartup'
Write-Host '  Register-ScheduledTask -TaskName "FloraAgent" -Action $action -Trigger $trigger -RunLevel Highest'
