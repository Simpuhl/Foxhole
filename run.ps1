#requires -Version 7.0
<#
.SYNOPSIS
  Update the Foxhole renders, boards, stats guides and README after a game patch.

.DESCRIPTION
  Run from the repository folder:
      .\run.ps1                 find new and changed vehicles, render them, refresh the wiki stats, rebuild everything, check it
      .\run.ps1 -Push           the same, then commit and push to GitHub if every check passes
      .\run.ps1 -Status         only say what changed in the game (takes seconds, changes nothing)

  Options:
      -Game        Foxhole's folder (default: the usual Steam folders)
      -Only        render just these again, for example -Only nakki,"flood mk"
      -All         render everything again (about 1 to 1.5 hours)
      -SkipWiki    keep the saved stats

  The game folder is only read. The game does not need to be closed, but wait until Steam has finished updating it.
#>
param(
    [string]$Game,
    [string[]]$Only,
    [switch]$All,
    [switch]$Status,
    [switch]$SkipWiki,
    [switch]$Push
)

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$env:PYTHONUTF8 = '1'

if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw 'Python 3.10 or newer is not installed or not on PATH.' }
& python -c "import sys; sys.exit(sys.version_info < (3, 10))"
if ($LASTEXITCODE -ne 0) { throw 'Python 3.10 or newer is needed.' }
& python -c "import numpy, PIL, pypdf, playwright, requests, ziglang" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host '==> Installing the Python packages' -ForegroundColor Cyan
    & python -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Installing the Python packages failed.' }
}

$gameArguments = if ($Game) { @('--game', $Game) } else { @() }
if ($Status) {
    & python miner/mine.py status @gameArguments
    exit $LASTEXITCODE
}

# Does nothing when Playwright's browser is already there.
& python -m playwright install chromium
if ($LASTEXITCODE -ne 0) { throw 'Installing the browser that prints the PDFs failed.' }

$arguments = @() + $gameArguments
if ($Only) { $arguments += @('--only') + $Only }
if ($All) { $arguments += '--all' }
if ($SkipWiki) { $arguments += '--skip-wiki' }
if ($Push) { $arguments += '--push' }
& python tools/update.py @arguments
exit $LASTEXITCODE
