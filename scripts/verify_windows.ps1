<#
.SYNOPSIS
    Runs every GamifyLearn check that can run on Windows and exits non-zero on any failure.

.DESCRIPTION
    1. swift build   (Core)
    2. swift test    (Core)
    3. validate_storyboard.py
    4. contrast_check.py
    The iOS app itself (UIKit, storyboards, ibtool, Simulator) can only be built on macOS;
    see .github/workflows/ios.yml.
#>
[CmdletBinding()]
param()

$ErrorActionPreference = 'Continue'
$repo = Split-Path -Parent $PSScriptRoot
$core = Join-Path $repo 'Core'

# Pick up PATH / SDKROOT changes made by the Swift installer without needing a new terminal.
$env:Path = @(
    [Environment]::GetEnvironmentVariable('Path', 'Machine'),
    [Environment]::GetEnvironmentVariable('Path', 'User'),
    $env:Path
) -join ';'
if (-not $env:SDKROOT) {
    $env:SDKROOT = [Environment]::GetEnvironmentVariable('SDKROOT', 'User')
    if (-not $env:SDKROOT) { $env:SDKROOT = [Environment]::GetEnvironmentVariable('SDKROOT', 'Machine') }
}

$python = if (Get-Command python -ErrorAction SilentlyContinue) { 'python' } elseif (Get-Command py -ErrorAction SilentlyContinue) { 'py' } else { $null }
$results = [System.Collections.Generic.List[object]]::new()

function Invoke-Step {
    param([string]$Name, [string]$WorkingDirectory, [scriptblock]$Command)
    Write-Host ""
    Write-Host "==> $Name" -ForegroundColor Cyan
    $watch = [Diagnostics.Stopwatch]::StartNew()
    Push-Location $WorkingDirectory
    try {
        $global:LASTEXITCODE = 0
        & $Command 2>&1 | ForEach-Object { Write-Host $_ }
        $code = $LASTEXITCODE
    } catch {
        Write-Host $_ -ForegroundColor Red
        $code = 1
    } finally {
        Pop-Location
    }
    $watch.Stop()
    $results.Add([pscustomobject]@{
        Step    = $Name
        Result  = if ($code -eq 0) { 'PASS' } else { 'FAIL' }
        Seconds = [math]::Round($watch.Elapsed.TotalSeconds, 1)
    })
}

if (Get-Command swift -ErrorAction SilentlyContinue) {
    Invoke-Step 'swift --version' $core { swift --version }
    Invoke-Step 'swift build (Core)' $core { swift build }
    Invoke-Step 'swift test (Core)' $core { swift test }
} else {
    Write-Host 'swift was not found on PATH. Install the toolchain from https://swift.org/install/windows/' -ForegroundColor Red
    $results.Add([pscustomobject]@{ Step = 'swift build / test (Core)'; Result = 'FAIL'; Seconds = 0 })
}

if ($python) {
    Invoke-Step 'validate_storyboard.py' $repo { & $python scripts/validate_storyboard.py }
    Invoke-Step 'contrast_check.py' $repo { & $python scripts/contrast_check.py }
} else {
    Write-Host 'Python 3 was not found on PATH.' -ForegroundColor Red
    $results.Add([pscustomobject]@{ Step = 'python scripts'; Result = 'FAIL'; Seconds = 0 })
}

Write-Host ""
Write-Host "==================== Windows verification summary ===================="
$results | Format-Table -AutoSize | Out-String | Write-Host
$failed = @($results | Where-Object { $_.Result -ne 'PASS' }).Count
if ($failed -gt 0) {
    Write-Host "$failed step(s) FAILED" -ForegroundColor Red
    exit 1
}
Write-Host 'All Windows-side checks PASSED (the iOS app itself is built and tested by the macOS CI workflow).' -ForegroundColor Green
exit 0
