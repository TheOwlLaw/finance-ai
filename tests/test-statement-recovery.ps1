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
function Test-Path {
    param($LiteralPath,$PathType)
    if ($PathType -eq 'Leaf') { return ([IO.Path]::GetFileName($LiteralPath) -eq $script:savedName) }
    return $true
}
function Get-CimInstance {
    [pscustomobject]@{CommandLine=$script:command}
}
$script:savedName = 'none'
$script:command = 'python -u -m analysis.disclosed_outcome'
Assert-StatementStatus disclosed_outcome $now already_running
$script:command += ' --watch'
Assert-StatementStatus disclosed_outcome $now already_running
$script:command = 'python -m analysis.disclosed_hold --watch'
Assert-StatementStatus disclosed_hold $now already_running
$script:command = 'python -m analysis.disclosed_hold'
Assert-StatementStatus disclosed_hold $now started
Assert-StatementStatus disclosed_hold $now.AddMinutes(4) between_checks
Assert-StatementStatus disclosed_outcome $now started
$script:savedName = 'quotes.json'
Assert-StatementStatus disclosed_outcome $now.AddMinutes(5) archived
Assert-StatementStatus disclosed_hold $now.AddMinutes(5) started
$script:savedName = 'five-sessions.json'
Assert-StatementStatus disclosed_hold $now.AddMinutes(10) archived
$end = [datetime]::new(2027,1,5,21,16,0,[DateTimeKind]::Utc)
Assert-StatementStatus disclosed_outcome $end outside_study
Assert-StatementStatus disclosed_hold $end.AddDays(7) outside_study
if ($script:launches -ne 7) { throw 'Unexpected disclosed worker count' }
$riskStart = [datetime]::new(2026,12,29,11,35,0,[DateTimeKind]::Utc)
Assert-StatementStatus spy_early_risk $now outside_study
$script:command = 'python -m analysis.spy_early_risk --watch'
Assert-StatementStatus spy_early_risk $riskStart already_running
$script:command = ''
Assert-StatementStatus spy_early_risk $riskStart started
$script:savedName = 'bars.json'
Assert-StatementStatus spy_early_risk $riskStart.AddMinutes(6) archived
Assert-StatementStatus spy_early_risk $riskStart.AddDays(2) outside_study
