#Requires -Version 5.1
<#
.SYNOPSIS
    Prepara el proyecto: dependencias, interfaz, Ollama portátil, modelos locales y documentación en Atlas.
.DESCRIPTION
    No necesita administrador ni cambia la configuración de Windows. Se puede repetir: omite lo ya hecho.
    La primera vez descarga unos 5 GB.
#>
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
. "$PSScriptRoot\scripts\common.ps1"

$ollama = $null
Push-Location $PSScriptRoot
try {
    Assert-EnvFile

    Write-Host '1/5 Dependencias de Python' -ForegroundColor Green
    $uv = Get-UvPath
    & $uv sync --python 3.12 --quiet
    if ($LASTEXITCODE) { throw 'No se pudieron instalar las dependencias de Python.' }

    Write-Host '2/5 Interfaz web' -ForegroundColor Green
    Update-WebBuild

    Write-Host '3/5 Ollama' -ForegroundColor Green
    Install-PortableOllama
    $ollama = Start-LocalOllama

    Write-Host '4/5 Modelos locales' -ForegroundColor Green
    & .venv\Scripts\python.exe -m mongodb_ai_agent.models
    if ($LASTEXITCODE) { throw 'No se pudieron descargar los modelos.' }

    Write-Host '5/5 Documentación e índice vectorial' -ForegroundColor Green
    & .venv\Scripts\python.exe -m mongodb_ai_agent.ingest
    if ($LASTEXITCODE) { throw 'La carga de la documentación terminó con errores. Puedes repetir setup.ps1.' }

    Write-Host 'Preparación terminada. Inicia la aplicación con start.ps1.' -ForegroundColor Green
}
catch {
    Write-Host "Error: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
finally {
    Stop-OwnProcess $ollama
    Pop-Location
}
