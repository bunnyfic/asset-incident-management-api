$ErrorActionPreference = "Stop"

$assetRoot = $PSScriptRoot
$workspaceRoot = Split-Path -Parent $assetRoot
$incidentRoot = Join-Path $workspaceRoot "Code\incident_management_api"
$assetPython = Join-Path $assetRoot "venv\Scripts\python.exe"
$incidentPython = $assetPython
$envFile = Join-Path $assetRoot ".env"

foreach ($requiredPath in @($incidentRoot, $assetPython, $incidentPython)) {
    if (-not (Test-Path $requiredPath)) {
        throw "Required API project path not found: $requiredPath"
    }
}

$portsInUse = @(
    Get-NetTCPConnection -LocalPort 8000, 8001 -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty LocalPort -Unique
)
$incidentAlreadyRunning = $portsInUse -contains 8000

$apiKey = $null
$keyWasGenerated = $false
if (Test-Path $envFile) {
    $keyLine = Get-Content $envFile | Where-Object { $_ -like "ASSET_API_KEY=*" } | Select-Object -First 1
    if ($keyLine) {
        $apiKey = $keyLine.Substring("ASSET_API_KEY=".Length)
    }
}

if ($portsInUse -contains 8001) {
    if (-not $apiKey) {
        throw "The Asset API is already running, but no shared .env key exists. Stop the Asset API window with Ctrl+C and run this script again."
    }
    try {
        $assets = Invoke-RestMethod `
            -Uri "http://127.0.0.1:8001/api/v1/assets/synthetic?limit=500" `
            -Headers @{ "X-API-Key" = $apiKey } -TimeoutSec 5
    } catch {
        throw "The existing Asset API rejected the key in .env. Stop its window with Ctrl+C and run this script again."
    }
    if ($assets.Count -ne 60) {
        throw "The existing Asset API did not return the expected 60 synthetic assets."
    }
} elseif (-not $apiKey) {
    $apiKey = (& $assetPython -c "import secrets; print(secrets.token_urlsafe(32))").Trim()
    if ($LASTEXITCODE -ne 0 -or -not $apiKey) {
        throw "Could not generate the shared Asset API key."
    }
    $keyWasGenerated = $true
    $environment = @(
        "ASSET_API_KEY=$apiKey"
        "ASSET_API_BASE_URL=http://127.0.0.1:8001"
    ) -join "`n"
    [System.IO.File]::WriteAllText($envFile, "$environment`n", [System.Text.Encoding]::ASCII)
}

Write-Host "Shared API key (keep private): $apiKey"
Write-Host "The launcher applies the shared .env configuration to both APIs."

$env:ASSET_API_KEY = $apiKey
$env:ASSET_API_BASE_URL = "http://127.0.0.1:8001"

$commonArguments = @(
    "-m", "uvicorn", "app.main:app", "--reload", "--host", "127.0.0.1"
)

if ($portsInUse -notcontains 8001) {
    Start-Process -FilePath $assetPython `
        -ArgumentList ($commonArguments + @("--port", "8001")) `
        -WorkingDirectory $assetRoot
}

$assetReady = $false
for ($attempt = 0; $attempt -lt 30; $attempt++) {
    try {
        $assets = Invoke-RestMethod `
            -Uri "http://127.0.0.1:8001/api/v1/assets/synthetic?limit=500" `
            -Headers @{ "X-API-Key" = $apiKey } -TimeoutSec 2
        if ($assets.Count -eq 60) {
            $assetReady = $true
            break
        }
    } catch {
        if ($attempt -eq 29) {
            throw "Asset API did not become ready. Check its window for startup errors."
        }
    }
    Start-Sleep -Seconds 1
}
if (-not $assetReady) {
    throw "Asset API started but did not return all 60 synthetic assets."
}

if ($incidentAlreadyRunning) {
    $probeAssetId = "NOT-A-REAL-ASSET-$([guid]::NewGuid().ToString('N'))"
    $probePayload = @{
        employee_name = "API Connectivity Probe"
        employee_email = "api-probe@example.com"
        description = "Non-persistent shared-key verification."
        priority = "Low"
        asset_id = $probeAssetId
    } | ConvertTo-Json
    $probeStatus = 0
    $probeDetail = ""
    try {
        $probeResponse = Invoke-WebRequest `
            -Uri "http://127.0.0.1:8000/incidents" `
            -Method Post -ContentType "application/json" -Body $probePayload `
            -UseBasicParsing -TimeoutSec 5
        $probeStatus = [int]$probeResponse.StatusCode
        $probeDetail = $probeResponse.Content
    } catch {
        if ($_.Exception.Response) {
            $probeStatus = [int]$_.Exception.Response.StatusCode
            $probeDetail = $_.ErrorDetails.Message
        } else {
            throw "Could not contact the existing Incident API on port 8000."
        }
    }
    if ($probeStatus -ne 404 -or $probeDetail -notmatch "not found by the Asset API") {
        throw "The existing Incident API is not forwarding the shared key correctly. Stop it with Ctrl+C, then run this script again."
    }
    Write-Host "Existing Incident API verified; reusing it."
} else {
    Start-Process -FilePath $incidentPython `
        -ArgumentList ($commonArguments + @("--port", "8000")) `
        -WorkingDirectory $incidentRoot
}

$incidentReady = $false
for ($attempt = 0; $attempt -lt 30; $attempt++) {
    try {
        $health = Invoke-WebRequest -Uri "http://127.0.0.1:8000/dashboard" -UseBasicParsing -TimeoutSec 2
        if ($health.StatusCode -eq 200) {
            $incidentReady = $true
            break
        }
    } catch {
        if ($attempt -eq 29) {
            throw "Incident API did not become ready. Check its window for startup errors."
        }
        Start-Sleep -Seconds 1
    }
}
if (-not $incidentReady) {
    throw "Incident API started but its dashboard did not respond."
}

Write-Host "Asset API:    http://127.0.0.1:8001/dashboard"
Write-Host "Incident API: http://127.0.0.1:8000/dashboard"
