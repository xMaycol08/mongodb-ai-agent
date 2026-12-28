#Requires -Version 5.1
<#
.SYNOPSIS
    Prepara el proyecto: dependencias, Ollama portátil, modelos locales y documentación en Atlas.
.DESCRIPTION
    No necesita administrador ni cambia el PATH. Se puede repetir: omite lo que ya está hecho.
    Descarga unos 5 GB la primera vez.
#>
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
. "$PSScriptRoot\scripts\common.ps1"
Set-Location $PSScriptRoot

if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
    throw 'He creado .env. Escribe tu MONGODB_URI en ese archivo y vuelve a ejecutar setup.ps1.'
}

Write-Host '1/4 Dependencias de Python' -ForegroundColor Green
$uv = Get-UvPath
& $uv sync --python 3.12 --quiet
if ($LASTEXITCODE) { throw 'No se pudieron instalar las dependencias de Python.' }

Write-Host '2/4 Ollama' -ForegroundColor Green
Install-PortableOllama
$ollama = Start-LocalOllama
try {
    Write-Host '3/4 Modelos locales' -ForegroundColor Green
    & .venv\Scripts\python.exe -m mongodb_ai_agent.models
    if ($LASTEXITCODE) { throw 'No se pudieron descargar los modelos.' }

    Write-Host '4/4 Documentación e índice vectorial' -ForegroundColor Green
    & .venv\Scripts\python.exe -m mongodb_ai_agent.ingest
    if ($LASTEXITCODE) { throw 'La carga de documentación terminó con errores.' }
}
finally {
    Stop-LocalOllama $ollama
}
Write-Host 'Preparación terminada.' -ForegroundColor Green
