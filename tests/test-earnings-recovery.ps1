$ErrorActionPreference = 'Stop'
$financeRoot = Split-Path $PSScriptRoot -Parent
$financeLogs = Join-Path $financeRoot 'logs'
$PythonExecutable = 'mock-python'
. (Join-Path $financeRoot 'scripts/forecast-recovery.ps1')
$script:launches = 0
$script:nextSecEarningsAttempt = $null
function Get-CimInstance {
    if ($script:running) { [pscustomobject]@{CommandLine='python -u -m analysis.sec_earnings_discovery --watch'} }
}
function Start-Process {
    param($FilePath,$ArgumentList,$WorkingDirectory,$WindowStyle,$RedirectStandardOutput,$RedirectStandardError,[switch]$PassThru)
    if (($ArgumentList -join ' ') -ne '-u -m analysis.sec_earnings_discovery --watch' -or $WindowStyle -ne 'Hidden' -or $WorkingDirectory -ne $financeRoot) { throw 'Unexpected worker' }
    $script:launches++
}
function Assert-EarningsStatus($at,$expected) {
    $actual = Get-FinanceSecEarningsStatus $at
    if ($actual -ne $expected) { throw "Expected $expected, received $actual" }
}
$now = [datetime]::new(2026,12,29,10,0,0,[DateTimeKind]::Utc)
$script:running = $true
Assert-EarningsStatus $now 'already_running'
$script:running = $false
Assert-EarningsStatus $now.AddDays(-1) 'outside_study'
Assert-EarningsStatus $now 'started'
Assert-EarningsStatus $now.AddMinutes(4) 'between_checks'
Assert-EarningsStatus $now.AddMinutes(5) 'started'
Assert-EarningsStatus $now.AddDays(31).Date 'outside_study'
if ($script:launches -ne 2) { throw 'Unexpected launch count' }
