# Starts BizLedger and opens it in the browser. "Open BizLedger.cmd" and
# "Update BizLedger.cmd" run this, so nobody has to type commands.
# Keep this file plain ASCII and compatible with Windows PowerShell 5.1.
param([switch]$Update)

# Docker and git write progress to stderr, which must not count as a failure.
# Their exit codes are checked instead.
$ErrorActionPreference = 'Continue'
$ProgressPreference = 'SilentlyContinue'
$root = Split-Path -Parent $PSScriptRoot
$stamp = Join-Path $root '.installed-version'
Set-Location -LiteralPath $root

function Stop-WithMessage([string]$Message) {
    Write-Host ''
    Write-Host $Message -ForegroundColor Yellow
    Write-Host 'Your data is safe. If you need help, copy the text in this window.'
    Write-Host ''
    [void](Read-Host 'Press Enter to close')
    exit 1
}

function Test-Docker {
    $null = docker version --format '{{.Server.Version}}' 2>$null
    return $LASTEXITCODE -eq 0
}

function Test-BizLedger {
    try {
        $answer = Invoke-RestMethod -Uri "$url/api/v1/health" -TimeoutSec 5 -ErrorAction Stop
        return $answer.status -eq 'ok'
    } catch {
        return $false
    }
}

function Get-CodeVersion {
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { return '' }
    return [string](git rev-parse HEAD 2>$null)
}

function Add-DesktopShortcut {
    $desktop = [Environment]::GetFolderPath('Desktop')
    if (-not $desktop) { return }
    $path = Join-Path $desktop 'BizLedger.lnk'
    if (Test-Path -LiteralPath $path) { return }
    try {
        $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($path)
        $shortcut.TargetPath = Join-Path $root 'Open BizLedger.cmd'
        $shortcut.WorkingDirectory = $root
        $shortcut.IconLocation = Join-Path $PSScriptRoot 'bizledger.ico'
        $shortcut.Description = 'Start BizLedger and open it in the browser'
        $shortcut.Save()
        Write-Host 'A BizLedger icon is now on your desktop.'
    } catch {
        Write-Host 'The desktop icon could not be made. You can still use "Open BizLedger" in this folder.'
    }
}

$port = '5173'
if (-not (Test-Path -LiteralPath '.env')) {
    Stop-WithMessage 'The .env file is missing. Do step 1 of "Run it on Windows" in README.md first.'
}
foreach ($line in Get-Content -LiteralPath '.env') {
    if ($line -match '^\s*FRONTEND_PORT\s*=\s*(\d+)') { $port = $Matches[1] }
}
$url = "http://127.0.0.1:$port"

# A second double-click waits for the first one instead of starting twice.
$lock = New-Object System.Threading.Mutex($false, 'BizLedgerLauncher')
try { [void]$lock.WaitOne() } catch [System.Threading.AbandonedMutexException] { }

Write-Host 'BizLedger' -ForegroundColor Green

if ($Update) {
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        Stop-WithMessage 'Git is not installed, so the update could not be downloaded.'
    }
    Write-Host 'Downloading the latest version...'
    git pull --ff-only
    if ($LASTEXITCODE -ne 0) {
        Stop-WithMessage 'The update could not be downloaded. Check your internet connection and try again.'
    }
}

# Build again only when the code changed, so a normal start is quick and works offline.
$version = Get-CodeVersion
$installed = ''
if (Test-Path -LiteralPath $stamp) { $installed = [string](Get-Content -LiteralPath $stamp -TotalCount 1) }
$build = (-not (Test-Path -LiteralPath $stamp)) -or ($version -ne $installed)

if ($build -or -not (Test-BizLedger)) {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        Stop-WithMessage 'Docker Desktop is not installed. Get it from https://www.docker.com/products/docker-desktop/'
    }
    if (-not (Test-Docker)) {
        Write-Host 'Starting Docker Desktop. This can take a minute or two...'
        $null = docker desktop start 2>$null
        if ($LASTEXITCODE -ne 0 -and $env:ProgramFiles) {
            $app = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'
            if (Test-Path -LiteralPath $app) { Start-Process -FilePath $app }
        }
        $deadline = (Get-Date).AddMinutes(5)
        while (-not (Test-Docker)) {
            if ((Get-Date) -gt $deadline) {
                Stop-WithMessage 'Docker Desktop did not start. Open it from the Start menu, wait for "Engine running", then try again.'
            }
            Start-Sleep -Seconds 3
        }
    }

    if ($build) {
        Write-Host 'Installing this version. It can take a few minutes, only this time...'
        docker compose up --build -d --wait
    } else {
        Write-Host 'Starting BizLedger...'
        docker compose up -d --wait
    }
    if ($LASTEXITCODE -ne 0) { Stop-WithMessage 'BizLedger could not start. The reason is in the lines above.' }

    if ($build) {
        Set-Content -LiteralPath $stamp -Value $version -Encoding ascii
        Add-DesktopShortcut
    }
}

Write-Host "Opening $url"
Start-Process $url
$lock.ReleaseMutex()
