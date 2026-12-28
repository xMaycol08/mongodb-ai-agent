#Requires -Version 5.1
<#
.SYNOPSIS
    Inicia MongoDB AI Agent y abre el navegador. Se detiene con Ctrl+C.
.PARAMETER NoBrowser
    No abre el navegador.
#>
param([switch]$NoBrowser)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
. "$PSScriptRoot\scripts\common.ps1"

$url = 'http://127.0.0.1:8010'
$ollama = $null
$server = $null

function Test-App {
    try { return [bool](Invoke-RestMethod "$url/api/health" -TimeoutSec 3).app }
    catch { return $false }
}

Push-Location $PSScriptRoot
try {
    if (Test-App) {
        Write-Host "MongoDB AI Agent ya está en marcha: $url" -ForegroundColor Green
        if (-not $NoBrowser) { Start-Process $url }
        exit 0
    }
    if (Get-NetTCPConnection -State Listen -LocalPort 8010 -ErrorAction SilentlyContinue) {
        throw 'Otro programa usa el puerto 8010. Ciérralo y vuelve a intentarlo.'
    }

    Assert-EnvFile
    $python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path $python)) { throw 'Falta el entorno de Python. Ejecuta primero setup.ps1.' }

    Write-Host '1/4 Interfaz web' -ForegroundColor Green
    Update-WebBuild

    Write-Host '2/4 Ollama' -ForegroundColor Green
    $ollama = Start-LocalOllama
    if ($null -eq $ollama) { Write-Host '    Ya estaba en marcha; se reutiliza y no se cerrará al salir.' }

    Write-Host '3/4 Modelos y MongoDB Atlas' -ForegroundColor Green
    & $python -m mongodb_ai_agent.status
    if ($LASTEXITCODE) { throw 'Corrige los puntos marcados con [X] y vuelve a ejecutar start.ps1.' }

    Write-Host '4/4 Servidor' -ForegroundColor Green
    $server = Start-Process $python '-m', 'mongodb_ai_agent.api' -NoNewWindow -PassThru `
        -RedirectStandardError (Join-Path $RuntimeDir 'api.log') `
        -RedirectStandardOutput (Join-Path $RuntimeDir 'api-out.log')
    foreach ($i in 1..60) {
        if (Test-App) { break }
        if ($server.HasExited) { break }
        Start-Sleep -Milliseconds 500
    }
    if (-not (Test-App)) { throw 'El servidor no respondió. Revisa .runtime\api.log.' }

    Write-Host "`nMongoDB AI Agent está listo: $url" -ForegroundColor Green
    Write-Host 'Pulsa Ctrl+C para detenerlo.'
    if (-not $NoBrowser) { Start-Process $url }
    while (-not $server.HasExited) { Start-Sleep -Milliseconds 500 }
    throw 'El servidor se detuvo de forma inesperada. Revisa .runtime\api.log.'
}
catch {
    Write-Host "Error: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
finally {
    # Solo se cierra lo que inició este script.
    Stop-OwnProcess $server
    Stop-OwnProcess $ollama
    Pop-Location
}
