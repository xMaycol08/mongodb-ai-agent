# Funciones compartidas por setup.ps1 y start.ps1.

$RuntimeDir = Join-Path (Split-Path $PSScriptRoot) '.runtime'
$OllamaExe = Join-Path $RuntimeDir 'ollama\ollama.exe'
$UvExe = Join-Path $RuntimeDir 'uv\uv.exe'
$UvVersion = '0.14.0'
$UvSha256 = '4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f'
$OllamaUrl = 'http://127.0.0.1:11434'
$OllamaVersion = 'v0.40.26'
$OllamaSha256 = '29af00634c3e9122d0c48bc4973b96b5a1fd62ce359b0a25043c36c522bfc891'

# Descarga un archivo oficial, comprueba su suma SHA-256 y lo extrae dentro de .runtime.
function Install-Portable($name, $url, $sha256) {
    $zip = Join-Path $RuntimeDir "download\$name.zip"
    $target = Join-Path $RuntimeDir $name
    New-Item -ItemType Directory -Force (Split-Path $zip), $target | Out-Null
    try { Invoke-WebRequest $url -OutFile $zip -UseBasicParsing }
    catch { throw "No se pudo descargar $name. Revisa tu conexión y vuelve a intentarlo." }
    # Con .NET: Get-FileHash falla si Windows PowerShell hereda los módulos de PowerShell 7.
    $stream = [IO.File]::OpenRead($zip)
    try { $hash = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($stream)) -replace '-' }
    finally { $stream.Dispose() }
    if ($hash -ne $sha256) {
        Remove-Item $zip
        throw "La descarga de $name no coincide con la suma de verificación oficial."
    }
    & "$env:SystemRoot\System32\tar.exe" -xf $zip -C $target
    if ($LASTEXITCODE) { throw "No se pudo extraer $name." }
    Remove-Item $zip
}

function Get-UvPath {
    $command = Get-Command uv -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    if (-not (Test-Path $UvExe)) {
        Write-Host "    Descargando uv $UvVersion (16 MB)..."
        Install-Portable 'uv' "https://github.com/astral-sh/uv/releases/download/$UvVersion/uv-x86_64-pc-windows-msvc.zip" $UvSha256
    }
    return $UvExe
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
    Write-Host "    Descargando Ollama $OllamaVersion (1,8 GB)..."
    Install-Portable 'ollama' "https://github.com/ollama/ollama/releases/download/$OllamaVersion/ollama-windows-amd64.zip" $OllamaSha256
}

# Devuelve el proceso iniciado, o $null si Ollama ya estaba en marcha.
function Start-LocalOllama {
    if (Test-Ollama) { return $null }
    # Variables solo para Ollama: acceso local y caché comprimida para 4 GB de VRAM.
    $variables = @{
        OLLAMA_HOST            = '127.0.0.1:11434'
        OLLAMA_FLASH_ATTENTION = '1'
        OLLAMA_KV_CACHE_TYPE   = 'q8_0'
    }
    if (Test-Path $OllamaExe) {
        $exe = $OllamaExe
        $variables.OLLAMA_MODELS = Join-Path $RuntimeDir 'models'
    }
    else {
        $command = Get-Command ollama -ErrorAction SilentlyContinue
        if (-not $command) { throw 'Falta Ollama. Ejecuta primero setup.ps1.' }
        $exe = $command.Source
    }
    New-Item -ItemType Directory -Force $RuntimeDir | Out-Null
    $previous = @{}
    foreach ($name in $variables.Keys) {
        $previous[$name] = [Environment]::GetEnvironmentVariable($name)
        [Environment]::SetEnvironmentVariable($name, $variables[$name])
    }
    try {
        # En la misma consola: si se cierra la ventana, Ollama también termina.
        $process = Start-Process $exe 'serve' -NoNewWindow -PassThru `
            -RedirectStandardError (Join-Path $RuntimeDir 'ollama.log') `
            -RedirectStandardOutput (Join-Path $RuntimeDir 'ollama-out.log')
    }
    finally {
        foreach ($name in $previous.Keys) { [Environment]::SetEnvironmentVariable($name, $previous[$name]) }
    }
    foreach ($i in 1..30) {
        if (Test-Ollama) { return $process }
        if ($process.HasExited) { break }
        Start-Sleep 1
    }
    Stop-OwnProcess $process
    throw 'Ollama no respondió. Revisa .runtime\ollama.log.'
}

# Cierra un proceso iniciado por estos scripts, con sus hijos. Nunca toca procesos ajenos.
function Stop-OwnProcess($process) {
    if ($process -and -not $process.HasExited) {
        & "$env:SystemRoot\System32\taskkill.exe" /PID $process.Id /T /F | Out-Null
    }
}

function Assert-EnvFile {
    if (-not (Test-Path .env)) {
        Copy-Item .env.example .env
        throw 'He creado el archivo .env. Escribe en él tu MONGODB_URI y vuelve a ejecutar este script.'
    }
    # Se comprueba sin mostrar nunca el valor.
    $line = Get-Content .env -Encoding UTF8 | Where-Object { $_ -match '^\s*MONGODB_URI\s*=\s*["'']?mongodb(\+srv)?://' }
    if (-not $line -or $line -match '<') {
        throw 'Falta una MONGODB_URI válida en .env. Cópiala desde Atlas: Connect > Drivers.'
    }
}

# Compila la interfaz solo si falta o si su código es más reciente que la última compilación.
function Update-WebBuild {
    $web = Join-Path (Split-Path $PSScriptRoot) 'web'
    $built = Get-Item (Join-Path $web 'dist\index.html') -ErrorAction SilentlyContinue
    if ($built) {
        $sources = @(Get-ChildItem (Join-Path $web 'src'), (Join-Path $web 'public') -Recurse -File) +
            @(Get-ChildItem $web -File)
        $newest = ($sources | Measure-Object LastWriteTime -Maximum).Maximum
        if ($newest -le $built.LastWriteTime) { return }
    }
    $node = Get-Command node -ErrorAction SilentlyContinue
    if (-not $node -or -not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
        throw 'Falta Node.js 22.18 o posterior para compilar la interfaz: https://nodejs.org'
    }
    $version = (& node --version).TrimStart('v')
    if ([version]$version -lt [version]'22.18') { throw "Node.js $version es antiguo. Se necesita 22.18 o posterior." }
    Push-Location $web
    try {
        $lock = Get-Item package-lock.json
        $installed = Get-Item node_modules\.package-lock.json -ErrorAction SilentlyContinue
        if (-not $installed -or $installed.LastWriteTime -lt $lock.LastWriteTime) {
            & npm.cmd ci --no-fund --no-audit --loglevel=error
            if ($LASTEXITCODE) { throw 'No se pudieron instalar las dependencias de la interfaz.' }
        }
        & npm.cmd run build --silent
        if ($LASTEXITCODE) { throw 'No se pudo compilar la interfaz.' }
    }
    finally { Pop-Location }
}
