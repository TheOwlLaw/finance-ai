$ErrorActionPreference = 'Stop'
$financeRoot = Split-Path $PSScriptRoot -Parent
$financeLogs = Join-Path $financeRoot 'logs'
$PythonExecutable = 'mock-python'
. (Join-Path $financeRoot 'scripts/forecast-recovery.ps1')
$script:launches = 0
$script:nextImpactForwardAttempt = $null
function Get-CimInstance {
    if ($script:running) { [pscustomobject]@{CommandLine='python -u -m analysis.impact_forward'} }
}
function Start-Process {
    param($FilePath,$ArgumentList,$WorkingDirectory,$WindowStyle,$RedirectStandardOutput,$RedirectStandardError,[switch]$PassThru)
    if (($ArgumentList -join ' ') -ne '-u -m analysis.impact_forward' -or $WindowStyle -ne 'Hidden' -or $WorkingDirectory -ne $financeRoot) { throw 'Unexpected worker' }
    $script:launches++
}
function Assert-ImpactStatus($at,$expected) {
    $actual = Get-FinanceImpactForwardStatus $at
    if ($actual -ne $expected) { throw "Expected $expected, received $actual" }
}
$now = [datetime]::new(2026,12,29,9,0,0,[DateTimeKind]::Utc)
$script:running = $true
Assert-ImpactStatus $now 'already_running'
$script:running = $false
Assert-ImpactStatus $now.AddDays(-1) 'outside_study'
Assert-ImpactStatus $now 'started'
Assert-ImpactStatus $now.AddMinutes(4) 'between_checks'
Assert-ImpactStatus $now.AddMinutes(5) 'started'
Assert-ImpactStatus $now.AddDays(32).Date 'outside_study'
if ($script:launches -ne 2) { throw 'Unexpected launch count' }
