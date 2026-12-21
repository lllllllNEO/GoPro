param(
    [switch]$CheckOnly,
    [switch]$DependenciesOnly,
    [switch]$Download,
    [ValidateSet('master','develop')][string]$Branch = 'master'
)
$ErrorActionPreference = 'Stop'
trap {
    [Console]::Error.WriteLine("GoPro setup failed: " + $_.Exception.Message)
    exit 1
}
function Test-GoProNode {
    if (!(Get-Command node.exe -ErrorAction SilentlyContinue) -or !(Get-Command npm.cmd -ErrorAction SilentlyContinue)) { return $false }
    return [int]((& node.exe -v).TrimStart('v').Split('.')[0]) -ge 22
}
function Test-GoProPython {
    if (!(Get-Command uv.exe -ErrorAction SilentlyContinue)) { return $false }
    # Windows PowerShell can turn expected stderr from a missing interpreter into a terminating error.
    $ErrorActionPreference = 'Continue'
    & uv.exe python find --offline --no-cache --no-config '>=3.11' *> $null
    return $LASTEXITCODE -eq 0
}
function Install-GoProTool([string]$Id) {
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
    if ((!(Test-GoProNode) -or !(Get-Command uv.exe -ErrorAction SilentlyContinue)) -and !(Get-Command winget.exe -ErrorAction SilentlyContinue)) {
        throw 'WinGet missing. Install or update App Installer from Microsoft Store and retry.'
    }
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
$tempRoot = $null
try {
    $source = $PSScriptRoot
    if ($Download -or !(Test-Path -LiteralPath (Join-Path $source 'bin/gopro.js') -PathType Leaf)) {
        $tempRoot = [IO.Directory]::CreateDirectory((Join-Path ([IO.Path]::GetTempPath()) ('gopro-' + [guid]::NewGuid()))).FullName
        $archive = Join-Path $tempRoot 'source.zip'
        $url = "https://codeload.github.com/lllllllNEO/GoPro/zip/refs/heads/$Branch"
        Write-Host "Downloading GoPro ($Branch)..."
        try {
            $ProgressPreference = 'SilentlyContinue'
            Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $archive -TimeoutSec 120 -MaximumRedirection 0
            Expand-Archive -LiteralPath $archive -DestinationPath $tempRoot
        } catch {
            throw "Could not download or extract GoPro. Check GitHub access or use the extracted repository ZIP. $($_.Exception.Message)"
        }
        $source = Join-Path $tempRoot "GoPro-$Branch"
        $env:GOPRO_BOOTSTRAP_BRANCH = $Branch
    }
    foreach ($file in 'bin/gopro.js','bin/install.js','config/environments.json','package.json') {
        if (!(Test-Path -LiteralPath (Join-Path $source $file) -PathType Leaf)) { throw "Incomplete GoPro package: missing $file" }
    }
    & node.exe (Join-Path $source 'bin/gopro.js')
    $code = $LASTEXITCODE
} finally {
    if ($tempRoot) { Remove-Item -LiteralPath $tempRoot -Recurse -Force }
}
exit $code
