$ErrorActionPreference = 'Stop'
$financeRoot = Split-Path $PSScriptRoot -Parent
$financeLogs = Join-Path $financeRoot 'logs'
$PythonExecutable = 'mock-python'
. (Join-Path $financeRoot 'scripts/forecast-recovery.ps1')
$script:launches = 0
$script:nextSecGuidanceAttempt = $null
function Get-CimInstance {
    if ($script:running) { [pscustomobject]@{CommandLine='python -u -m analysis.sec_guidance_forward --watch'} }
}
function Start-Process {
    param($FilePath,$ArgumentList,$WorkingDirectory,$WindowStyle,$RedirectStandardOutput,$RedirectStandardError,[switch]$PassThru)
    if (($ArgumentList -join ' ') -ne '-u -m analysis.sec_guidance_forward --watch' -or $WindowStyle -ne 'Hidden' -or $WorkingDirectory -ne $financeRoot) { throw 'Unexpected worker' }
    $script:launches++
}
function Assert-GuidanceStatus($at,$expected) {
    $actual = Get-FinanceSecGuidanceStatus $at
    if ($actual -ne $expected) { throw "Expected $expected, received $actual" }
}
$now = [datetime]::new(2026,12,29,10,0,0,[DateTimeKind]::Utc)
$script:running = $true
Assert-GuidanceStatus $now 'already_running'
$script:running = $false
Assert-GuidanceStatus $now.AddDays(-1) 'outside_study'
Assert-GuidanceStatus $now 'started'
Assert-GuidanceStatus $now.AddMinutes(4) 'between_checks'
Assert-GuidanceStatus $now.AddMinutes(5) 'started'
Assert-GuidanceStatus $now.AddDays(32).Date 'outside_study'
if ($script:launches -ne 2) { throw 'Unexpected launch count' }
