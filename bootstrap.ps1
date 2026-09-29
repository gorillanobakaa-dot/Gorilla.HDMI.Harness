# HDMI Harness - first run on any Windows 10/11 computer.
# Scans the computer, installs what is missing (Python, libraries), sets up the background
# agent and the Desktop button, then connects the TV. Safe to run again at any time.
param([switch]$NoConnect)
$ErrorActionPreference = 'Stop'
$App  = Split-Path -Parent $MyInvocation.MyCommand.Path
$Base = Join-Path $env:ProgramData 'HDMIHarness'   # not AppData: packaged apps get AppData silently redirected
$Venv = Join-Path $Base 'venv'
$Log  = Join-Path $App 'logs\bootstrap.log'
New-Item -ItemType Directory -Force (Split-Path $Log), $Base | Out-Null

function Say($text) {
    $line = "$(Get-Date -Format 'HH:mm:ss')  $text"
    Write-Host $line
    Add-Content -Path $Log -Value $line -Encoding UTF8
}

# ---------------------------------------------------------------- 1. admin (UAC)
$me = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host ""
    Write-Host "  Windows will ask for permission (User Account Control). Click YES."
    Start-Sleep -Seconds 2
    $a = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$($MyInvocation.MyCommand.Path)`"")
    if ($NoConnect) { $a += '-NoConnect' }
    Start-Process powershell -Verb RunAs -ArgumentList $a
    exit
}

Write-Host "=================================================================="
Write-Host "  HDMI Harness - setup     ($App)"
Write-Host "=================================================================="
try {
    # ------------------------------------------------------------ 2. system check
    $os = Get-CimInstance Win32_OperatingSystem
    Say "System: $($os.Caption) $($os.OSArchitecture) build $($os.BuildNumber)"
    if ([int]$os.BuildNumber -lt 10240) { throw "Windows 10 or newer is required" }

    # ------------------------------------------------------------ 3. find Python >= 3.9 (with tkinter + venv)
    function Test-Py($exe) {
        if (-not $exe -or -not (Test-Path $exe) -or $exe -like '*\WindowsApps\*') { return $false }
        & $exe -c "import sys, tkinter, venv; sys.exit(0 if sys.version_info >= (3, 9) else 1)" 2>$null
        return $LASTEXITCODE -eq 0
    }
    function Find-Python {
        $c = @()
        if (Get-Command py -ErrorAction SilentlyContinue) {
            $p = & py -3 -c "import sys; print(sys.executable)" 2>$null
            if ($LASTEXITCODE -eq 0) { $c += $p }
        }
        foreach ($root in 'HKLM:\SOFTWARE\Python\PythonCore', 'HKCU:\SOFTWARE\Python\PythonCore',
                          'HKLM:\SOFTWARE\WOW6432Node\Python\PythonCore') {
            Get-ChildItem $root -ErrorAction SilentlyContinue | Sort-Object PSChildName -Descending | ForEach-Object {
                $ip = Get-ItemProperty (Join-Path $_.PSPath 'InstallPath') -ErrorAction SilentlyContinue
                if ($ip.ExecutablePath) { $c += $ip.ExecutablePath } elseif ($ip.'(default)') { $c += (Join-Path $ip.'(default)' 'python.exe') }
            }
        }
        $c += (Get-Command python -All -ErrorAction SilentlyContinue | ForEach-Object Source)
        $c += Get-ChildItem "$env:ProgramFiles\Python3*\python.exe", "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe" -ErrorAction SilentlyContinue | ForEach-Object FullName
        foreach ($x in $c) { if (Test-Py $x) { return $x } }
        return $null
    }
    $py = Find-Python
    if ($py) {
        Say "Python found: $py"
    } else {
        Say "Python missing - installing it from the official source"
        $done = $false
        if (Get-Command winget -ErrorAction SilentlyContinue) {
            Say "  through winget (Python.Python.3.12)"
            & winget install -e --id Python.Python.3.12 --scope machine --silent --accept-package-agreements --accept-source-agreements | Out-Null
            $done = $LASTEXITCODE -eq 0
        }
        $py = Find-Python
        if (-not $py) {
            $url = 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe'
            $inst = Join-Path $env:TEMP 'python-3.12.10-amd64.exe'
            Say "  downloading from python.org: $url"
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
            Invoke-WebRequest -Uri $url -OutFile $inst -UseBasicParsing
            $sig = Get-AuthenticodeSignature $inst
            if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Python Software Foundation') {
                throw "installer signature not valid ($($sig.Status)) - not running it"
            }
            Say "  signature verified: Python Software Foundation"
            $p = Start-Process $inst -Wait -PassThru -ArgumentList '/quiet', 'InstallAllUsers=1', 'PrependPath=1',
                    'Include_launcher=1', 'Include_tcltk=1', 'Include_pip=1', 'Include_test=0'
            Remove-Item $inst -Force -ErrorAction SilentlyContinue
            if ($p.ExitCode -ne 0) { throw "Python installer exit code $($p.ExitCode)" }
            $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
            $py = Find-Python
        }
        if (-not $py) { throw "Python could not be installed" }
        Say "Python installed: $py"
    }

    # ------------------------------------------------------------ 4. isolated environment + libraries
    $vpy = Join-Path $Venv 'Scripts\python.exe'
    if (-not (Test-Path $vpy)) {
        Say "Creating the isolated environment: $Venv"
        & $py -m venv $Venv
        if ($LASTEXITCODE -ne 0) { throw "venv creation failed" }
    }
    Say "Installing / checking the libraries (can take a few minutes the first time)"
    & $vpy -m pip install --disable-pip-version-check -q --upgrade pip 2>&1 | Out-Null
    $ok = $false
    foreach ($try in 1..3) {
        & $vpy -m pip install --disable-pip-version-check -q -r (Join-Path $App 'requirements.txt') 2>&1 | Add-Content $Log
        if ($LASTEXITCODE -eq 0) { $ok = $true; break }
        Say "  attempt $try failed, retrying..."
        Start-Sleep -Seconds 5
    }
    if (-not $ok) { throw "library installation failed (internet connection?) - details in $Log" }

    # ------------------------------------------------------------ 5. harness setup (scan, agent, Desktop button)
    Say "Setting up the agent and the Desktop button"
    & $vpy (Join-Path $App 'hdmi.py') setup 2>&1 | ForEach-Object { Say "  $_" }
    if ($LASTEXITCODE -ne 0) { throw "setup reported problems - see above" }
    Set-Content -Path (Join-Path $App 'state\setup_ok') -Value "$Venv`n$App`n$(Get-Date -Format s)" -Encoding UTF8

    # ------------------------------------------------------------ 6. connect
    Say "DONE. The tool is installed."
    if (-not $NoConnect) {
        Start-Process (Join-Path $Venv 'Scripts\pythonw.exe') -ArgumentList "`"$(Join-Path $App 'hdmi.py')`" connect" -WorkingDirectory $App
    }
    Start-Sleep -Seconds 4
} catch {
    Say "ERROR: $_"
    Write-Host ""
    Write-Host "  Something went wrong. Details: $Log"
    Read-Host "  Press ENTER to close"
    exit 1
}
