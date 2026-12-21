param([switch]$CheckOnly, [switch]$DependenciesOnly)
$ErrorActionPreference = 'Stop'
function Test-GoProNode {
    if (!(Get-Command node.exe -ErrorAction SilentlyContinue) -or !(Get-Command npm.cmd -ErrorAction SilentlyContinue)) { return $false }
    return [int]((& node.exe -v).TrimStart('v').Split('.')[0]) -ge 22
}
function Test-GoProPython {
    if (!(Get-Command uv.exe -ErrorAction SilentlyContinue)) { return $false }
    & uv.exe python find --offline --no-cache --no-config '>=3.11' *> $null
    return $LASTEXITCODE -eq 0
}
function Install-GoProTool([string]$Id) {
    if (!(Get-Command winget.exe -ErrorAction SilentlyContinue)) { throw "WinGet missing. Install $Id manually and restart." }
    & winget.exe install --exact --id $Id --source winget
    if ($LASTEXITCODE) { throw "WinGet could not install $Id. Check network access and retry." }
    $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User') + ';' + $env:Path
}
$missing = @()
if (!(Test-GoProNode)) { $missing += 'Node.js LTS with npm' }
if (!(Get-Command uv.exe -ErrorAction SilentlyContinue)) { $missing += 'uv' }
if (!(Test-GoProPython)) { $missing += 'Python 3.13' }
if ($missing.Count) {
    Write-Host ("Missing: " + ($missing -join ', '))
    if ($CheckOnly) { exit 1 }
    if (!$DependenciesOnly -and (Read-Host 'Install these prerequisites using WinGet and uv? [y/N]') -ne 'y') { exit 1 }
    if (!(Test-GoProNode)) { Install-GoProTool 'OpenJS.NodeJS.LTS' }
    if (!(Get-Command uv.exe -ErrorAction SilentlyContinue)) { Install-GoProTool 'astral-sh.uv' }
    if (!(Test-GoProPython)) {
        & uv.exe python install 3.13
        if ($LASTEXITCODE) { throw 'Python installation failed.' }
    }
}
if (!(Test-GoProNode) -or !(Test-GoProPython)) { throw 'Restart your terminal and check the prerequisites again.' }
if ($CheckOnly -or $DependenciesOnly) { Write-Host 'Prerequisites ready.'; exit 0 }
$entry = Join-Path $PSScriptRoot 'bin/gopro.js'
if (Test-Path -LiteralPath $entry) { & node.exe $entry } else { & npx.cmd github:lllllllNEO/GoPro#master }
exit $LASTEXITCODE
