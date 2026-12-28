# Funciones compartidas por setup.ps1 y start.ps1.

$RuntimeDir = Join-Path (Split-Path $PSScriptRoot) '.runtime'
$OllamaExe = Join-Path $RuntimeDir 'ollama\ollama.exe'
$OllamaUrl = 'http://127.0.0.1:11434'
$OllamaVersion = 'v0.40.26'
$OllamaSha256 = '29af00634c3e9122d0c48bc4973b96b5a1fd62ce359b0a25043c36c522bfc891'

function Get-UvPath {
    $command = Get-Command uv -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    # Entorno virtual del curso, si el proyecto está junto a él.
    $nearby = Join-Path (Split-Path (Split-Path $PSScriptRoot)) '.venv\Scripts\uv.exe'
    if (Test-Path $nearby) { return $nearby }
    throw 'Falta uv. Instálalo desde https://docs.astral.sh/uv/getting-started/installation/'
}

function Test-Ollama {
    try {
        Invoke-RestMethod "$OllamaUrl/api/version" -TimeoutSec 2 | Out-Null
        return $true
    }
    catch { return $false }
}

function Install-PortableOllama {
    if ((Test-Path $OllamaExe) -or (Test-Ollama) -or (Get-Command ollama -ErrorAction SilentlyContinue)) { return }
    $zip = Join-Path $RuntimeDir 'download\ollama.zip'
    New-Item -ItemType Directory -Force (Split-Path $zip), (Split-Path $OllamaExe) | Out-Null
    Write-Host "Descargando Ollama $OllamaVersion (1,8 GB)..."
    Invoke-WebRequest "https://github.com/ollama/ollama/releases/download/$OllamaVersion/ollama-windows-amd64.zip" -OutFile $zip -UseBasicParsing
    if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne $OllamaSha256) {
        throw 'La descarga de Ollama no coincide con la suma de verificación oficial.'
    }
    & "$env:SystemRoot\System32\tar.exe" -xf $zip -C (Split-Path $OllamaExe)
    if ($LASTEXITCODE) { throw 'No se pudo extraer Ollama.' }
    Remove-Item $zip
}

# Devuelve el proceso iniciado, o $null si Ollama ya estaba en marcha.
function Start-LocalOllama {
    if (Test-Ollama) { return $null }
    if (Test-Path $OllamaExe) {
        $exe = $OllamaExe
        $env:OLLAMA_MODELS = Join-Path $RuntimeDir 'models'
    }
    else {
        $command = Get-Command ollama -ErrorAction SilentlyContinue
        if (-not $command) { throw 'Falta Ollama. Ejecuta primero setup.ps1.' }
        $exe = $command.Source
    }
    New-Item -ItemType Directory -Force $RuntimeDir | Out-Null
    # Variables solo para este proceso: acceso local y caché comprimida para 4 GB de VRAM.
    $env:OLLAMA_HOST = '127.0.0.1:11434'
    $env:OLLAMA_FLASH_ATTENTION = '1'
    $env:OLLAMA_KV_CACHE_TYPE = 'q8_0'
    $process = Start-Process $exe 'serve' -WindowStyle Hidden -PassThru `
        -RedirectStandardError (Join-Path $RuntimeDir 'ollama.log') `
        -RedirectStandardOutput (Join-Path $RuntimeDir 'ollama-out.log')
    foreach ($i in 1..30) {
        if (Test-Ollama) { return $process }
        Start-Sleep 1
    }
    Stop-LocalOllama $process
    throw 'Ollama no respondió. Revisa .runtime\ollama.log.'
}

function Stop-LocalOllama($process) {
    if ($process -and -not $process.HasExited) {
        & "$env:SystemRoot\System32\taskkill.exe" /PID $process.Id /T /F | Out-Null
    }
}
