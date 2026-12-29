$ErrorActionPreference = 'Stop'
$financeRoot = Split-Path -Parent $PSScriptRoot
$financeLogs = Join-Path $financeRoot 'logs'
$PythonExecutable = 'test-python'
. (Join-Path $PSScriptRoot 'forecast-recovery.ps1')
$script:studyAttempts = @{}
function Get-CimInstance { [pscustomobject]@{CommandLine=$script:command} }
function Start-Process {
    param($FilePath,$ArgumentList,$WorkingDirectory,$WindowStyle,$RedirectStandardOutput,$RedirectStandardError,[switch]$PassThru)
    if ($WindowStyle -ne 'Hidden' -or ($ArgumentList -join ' ') -ne "-u -m analysis.$expected --watch") { throw 'Wrong launch' }
    $script:launches++
}
function Test-Path { param($LiteralPath,$PathType)
    if ($script:closingFile -and $LiteralPath.Replace('\','/').EndsWith($script:closingFile)) { return $script:finished }
    if ($LiteralPath -like '*finished.json' -or $LiteralPath -like '*1409.json') { return $script:finished }
    return $true
}
$script:finished = $false
$script:launches = 0
$now = [datetime]::new(2026,12,29,14,0,0,[DateTimeKind]::Utc)
foreach ($expected in @('disclosed_fresh','sec_direct','ftc_direct','settlement_quotes','dec29_premarket','company_first_rss','company_first_forward','selector_daily','news_forward','mention_forward','defense_forward')) {
    $script:command = "python -u -m analysis.$expected --watch"
    if ((Get-FinanceStudyStatus $now $expected) -ne 'already_running') { throw 'Duplicate launch' }
    $script:command = "python -m analysis.$expected"
    if ((Get-FinanceStudyStatus $now $expected) -ne 'started') { throw 'Missed restart' }
    if ((Get-FinanceStudyStatus $now $expected) -ne 'between_checks') { throw 'Missing throttle' }
    if ((Get-FinanceStudyStatus $now.AddDays(40) $expected) -ne 'outside_study') { throw 'Expired' }
}
$closingFiles = @{
    named_purchases='named-purchases/last.json'
    named_sensitivity='named-purchases/control-last.json'
    ulcc_forward='ownership-13g/ulcc-exit.json'
    news_exits='delayed-news-v1/exit-comparison/long.json'
    dbc_midday='dbc-midday-v1/afternoon.json'
}
foreach ($expected in $closingFiles.Keys) {
    $script:closingFile = $closingFiles[$expected]
    $live = $now.AddHours(6)
    $script:command = "python -m analysis.$expected"
    if ($expected -eq 'news_exits') { $script:command += ' --watch' }
    if ((Get-FinanceStudyStatus $now $expected) -ne 'outside_study') { throw 'Premature recovery' }
    if ((Get-FinanceStudyStatus $live $expected) -ne 'already_running') { throw "Duplicate $expected" }
    $script:command = ''
    if ((Get-FinanceStudyStatus $live $expected) -ne 'started') { throw "Missing recovery $expected" }
    if ((Get-FinanceStudyStatus $live $expected) -ne 'between_checks') { throw 'Missing throttle' }
    $script:finished = $true
    if ((Get-FinanceStudyStatus $live $expected) -ne 'archived') { throw 'Missing archive check' }
    $script:finished = $false
    if ((Get-FinanceStudyStatus $live.AddDays(2) $expected) -ne 'outside_study') { throw 'Recovery after expiry' }
}
$script:closingFile = $null
$expected = 'breadth_forward'
$script:command = 'python -u -m analysis.breadth_forward'
if ((Get-FinanceStudyStatus $now $expected) -ne 'already_running') { throw 'Duplicate initial collector' }
$script:command += ' --watch'
if ((Get-FinanceStudyStatus $now $expected) -ne 'already_running') { throw 'Duplicate recovered collector' }
$script:command = ''
if ((Get-FinanceStudyStatus $now.AddDays(94) $expected) -ne 'started') { throw 'Final collection unavailable' }
if ((Get-FinanceStudyStatus $now.AddDays(94) $expected) -ne 'between_checks') { throw 'Missing retry throttle' }
if ((Get-FinanceStudyStatus $now.AddDays(99) $expected) -ne 'outside_study') { throw 'Study did not expire' }
$script:finished = $true
if ((Get-FinanceStudyStatus $now $expected) -ne 'archived') { throw 'Completed breadth test restarted' }
if ((Get-FinanceStudyStatus $now 'dec29_premarket') -ne 'archived') { throw 'Completed premarket study restarted' }
if ((Get-FinanceStudyStatus $now 'selector_daily') -ne 'archived') { throw 'Completed study restarted' }
if ((Get-FinanceStudyStatus $now.AddMinutes(30) 'dec29_premarket') -ne 'outside_study') { throw 'Premarket collector after open' }
if ($script:launches -ne 17) { throw 'Wrong count' }
Write-Output 'Daily and headline recovery tests passed'
