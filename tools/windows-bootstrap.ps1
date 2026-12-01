# One-shot Windows test rig: Python, 7-Zip, repo and stock vga image, then build.
$ErrorActionPreference = 'Stop'
Set-Location $env:USERPROFILE
$py = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
if (-not (Test-Path $py)) {
    winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements
}
if (-not (Test-Path $py)) {
    curl.exe -L -o python.exe https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe
    Start-Process -Wait -FilePath .\python.exe -ArgumentList '/quiet','InstallAllUsers=0','PrependPath=1','Include_test=0'
}
if (-not (Test-Path 'C:\Program Files\7-Zip\7z.exe')) {
    winget install -e --id 7zip.7zip --silent --accept-package-agreements --accept-source-agreements
}
$img = "$env:USERPROFILE\OPNsense-26.7-vga-amd64.img"
if (-not (Test-Path $img)) {
    curl.exe -L -o os.bz2 https://mirror.ams1.nl.leaseweb.net/opnsense/releases/26.7/OPNsense-26.7-vga-amd64.img.bz2
    & 'C:\Program Files\7-Zip\7z.exe' e os.bz2 -y
    # 7-Zip names a bare .bz2 payload "os"; give it the .img name back
    if (-not (Test-Path $img) -and (Test-Path "$env:USERPROFILE\os")) {
        Rename-Item "$env:USERPROFILE\os" $img
    }
}
if (-not (Test-Path "$env:USERPROFILE\kindling-main")) {
    curl.exe -L -o k.zip https://github.com/dennis-kf0rlx/kindling/archive/refs/heads/main.zip
    Expand-Archive k.zip $env:USERPROFILE -Force
}
Set-Location "$env:USERPROFILE\kindling-main"
& $py build\make_installer.py --base $img --output "$env:USERPROFILE\installer.img"
