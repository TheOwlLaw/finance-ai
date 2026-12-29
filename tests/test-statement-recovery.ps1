$ErrorActionPreference = 'Stop'
$financeRoot = Split-Path $PSScriptRoot -Parent
$financeLogs = Join-Path $financeRoot 'logs'
$PythonExecutable = 'mock-python'
. (Join-Path $financeRoot 'scripts/forecast-recovery.ps1')
$script:launches = 0
$script:studyAttempts = $null
function Get-CimInstance {
    if ($script:running) { [pscustomobject]@{CommandLine='python -u -m analysis.statement_hour_pairs --watch'} }
}
function Start-Process {
    param($FilePath,$ArgumentList,$WorkingDirectory,$WindowStyle,$RedirectStandardOutput,$RedirectStandardError,[switch]$PassThru)
    if (($ArgumentList -join ' ') -ne "-u -m analysis.$module --watch" -or $WindowStyle -ne 'Hidden' -or $WorkingDirectory -ne $financeRoot) { throw 'Unexpected worker' }
    $script:launches++
}
function Assert-StatementStatus($module,$at,$expected) {
    $actual = Get-FinanceStudyStatus $at $module
    if ($actual -ne $expected) { throw "Expected $expected, received $actual" }
}
$now = [datetime]::new(2026,12,29,10,20,0,[DateTimeKind]::Utc)
$script:running = $true
Assert-StatementStatus statement_hour_pairs $now already_running
Assert-StatementStatus endorsement_quotes $now started
$script:running = $false
Assert-StatementStatus statement_hour_pairs $now started
Assert-StatementStatus endorsement_quotes $now.AddMinutes(4) between_checks
Assert-StatementStatus endorsement_quotes $now.AddMinutes(5) started
Assert-StatementStatus statement_hour_pairs $now.AddDays(1) outside_study
Assert-StatementStatus endorsement_quotes $now.AddDays(38) outside_study
Assert-StatementStatus endorsement_quotes $now.AddMinutes(-3) outside_study
Assert-StatementStatus trial_first_close $now started
Assert-StatementStatus trial_first_close $now.AddMinutes(1) between_checks
Assert-StatementStatus trial_first_close $now.AddDays(81).Date outside_study
if ($script:launches -ne 4) { throw 'Unexpected launch count' }
