# Baixa o netcode (recomp-net e rbengine) do GitHub para snesrecomp\lib\ quando a pasta
# snesrecomp veio de um ZIP (sem git/submodulos). Nao precisa de git.
param([Parameter(Mandatory=$true)][string]$Root)
$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$items = @(
  @{ n = 'recomp-net';        u = 'https://github.com/RetroPortingToolKit/recomp-net/archive/refs/heads/main.zip' },
  @{ n = 'retcomm-rbengine';  u = 'https://github.com/RetroPortingToolKit/rbengine/archive/refs/heads/main.zip' }
)
foreach ($i in $items) {
  $dst = Join-Path $Root ('snesrecomp\lib\' + $i.n)
  if (Test-Path (Join-Path $dst 'CMakeLists.txt')) { continue }
  Write-Host ('Baixando ' + $i.n + ' ...')
  $tmp = Join-Path $env:TEMP ('smw_fetch_' + $i.n)
  if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
  New-Item -ItemType Directory -Path $tmp | Out-Null
  $zip = Join-Path $tmp 'a.zip'
  Invoke-WebRequest -Uri $i.u -OutFile $zip -UseBasicParsing
  Expand-Archive -Path $zip -DestinationPath $tmp -Force
  $inner = Get-ChildItem -Path $tmp -Directory | Select-Object -First 1
  if (-not (Test-Path $dst)) { New-Item -ItemType Directory -Path $dst | Out-Null }
  Copy-Item -Path (Join-Path $inner.FullName '*') -Destination $dst -Recurse -Force
  Remove-Item -Recurse -Force $tmp
}
