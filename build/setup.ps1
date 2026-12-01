$ErrorActionPreference = 'Stop'
Set-Location $env:USERPROFILE

$py = "$env:USERPROFILE\AppData\Local\Programs\Python\Python312\python.exe"
if (-not (Test-Path $py)) {
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        winget install --id Python.Python.3.12 -e --silent --accept-package-agreements --accept-source-agreements
    }
    if (-not (Test-Path $py)) {
        curl.exe -L -o python.exe https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe
        Start-Process -Wait -FilePath .\python.exe -ArgumentList '/quiet','InstallAllUsers=0','PrependPath=1','Include_test=0'
    }
}
if (-not (Test-Path $py)) { throw "Python install did not land at $py" }

if (-not (Test-Path usb-base.img)) {
    curl.exe -L -o usb-base.img http://192.168.10.170:8000/usb-base.img
}
curl.exe -L -o kindling.zip https://github.com/dennis-kf0rlx/kindling/archive/refs/heads/main.zip
Expand-Archive -Force kindling.zip $env:USERPROFILE

Set-Location "$env:USERPROFILE\kindling-main"
Write-Host ""
Write-Host "Python:" (& $py --version)
& $py build\make_installer.py --base "$env:USERPROFILE\usb-base.img" --output "$env:USERPROFILE\installer.img"
