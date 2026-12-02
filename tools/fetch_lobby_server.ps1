# Baixa o codigo do servidor de lobby (recomp-net-server) para <projeto>\lobby_server\src_download
param([Parameter(Mandatory=$true)][string]$Root)
$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$dst = Join-Path $Root 'lobby_server\recomp-net-server'
if (Test-Path (Join-Path $dst 'Cargo.toml')) { exit 0 }
$tmp = Join-Path $env:TEMP 'smw_fetch_lobby_server'
if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
New-Item -ItemType Directory -Path $tmp | Out-Null
$zip = Join-Path $tmp 'a.zip'
Write-Host 'Baixando o servidor de lobby ...'
Invoke-WebRequest -Uri 'https://github.com/RetroPortingToolKit/recomp-net-server/archive/refs/heads/main.zip' -OutFile $zip -UseBasicParsing
Expand-Archive -Path $zip -DestinationPath $tmp -Force
$inner = Get-ChildItem -Path $tmp -Directory | Select-Object -First 1
New-Item -ItemType Directory -Path $dst -Force | Out-Null
Copy-Item -Path (Join-Path $inner.FullName '*') -Destination $dst -Recurse -Force
Remove-Item -Recurse -Force $tmp
