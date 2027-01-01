# Exercise forecast recovery logic with simulated processes only.
$ErrorActionPreference = 'Stop'
$financeRoot = Split-Path -Parent $PSScriptRoot
$financeLogs = Join-Path $financeRoot 'logs'
$PythonExecutable = 'test-python'
$errors = $null
$tree = [Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot 'ensure-local-services.ps1'),[ref]$null,[ref]$errors)
if ($errors.Count) {throw $errors[0]}
. (Join-Path $PSScriptRoot 'forecast-recovery.ps1')
function Invoke-FinanceAfternoonLauncher { return $script:afternoonResult }
$script:afternoonResult = 'finance_ai.afternoon_breadth already present'
$script:nextAfternoonAttempt = $null
$script:nextForecastAttempt = [datetime]::MinValue
$script:launches = 0
$script:command = 'python -m analysis.forecast_watch --watch'
function Get-CimInstance { [pscustomobject]@{CommandLine=$script:command; ProcessId=42} }
function Start-Process {
    param($FilePath,$ArgumentList,$WorkingDirectory,$WindowStyle,$RedirectStandardOutput,$RedirectStandardError,[switch]$PassThru)
    if ($WindowStyle -ne 'Hidden' -or ($ArgumentList -join ' ') -ne '-u -m analysis.forecast_watch') { throw 'Unexpected worker' }
    $script:launches++
    [pscustomobject]@{Id=99}
}
$start = [datetime]::new(2026,12,25,0,0,0,[DateTimeKind]::Utc)
if ((Get-FinanceForecastStatus $start).status -ne 'already_running') {throw 'Duplicate'}
$script:command = 'python -m analysis.forecast_watch_other'
if ((Get-FinanceForecastStatus $start).status -ne 'check_started') {throw 'Missing fallback'}
if ((Get-FinanceForecastStatus ($start.AddMinutes(4))).status -ne 'between_checks') {throw 'Too frequent'}
if ((Get-FinanceForecastStatus ($start.AddMinutes(5))).status -ne 'check_started') {throw 'No retry'}
if ((Get-FinanceForecastStatus ($start.AddDays(98))).status -ne 'ended' -or $script:launches -ne 2) {throw 'Study did not end'}
Write-Output 'Forecast recovery tests passed'

# Simulate an interrupted collector without changing the running forecast worker.
$minuteStart = [datetime]::new(2026,12,29,7,30,0,[DateTimeKind]::Utc)
$script:minuteCommand = 'python -m analysis.tagged_minute --watch'
$script:minuteLaunches = 0
function Get-CimInstance {
    [pscustomobject]@{CommandLine='python -m analysis.forecast_watch --watch'; ProcessId=42}
    [pscustomobject]@{CommandLine=$script:minuteCommand; ProcessId=43}
}
function Start-Process {
    param($FilePath,$ArgumentList,$WorkingDirectory,$WindowStyle,$RedirectStandardOutput,$RedirectStandardError,[switch]$PassThru)
    if ($WindowStyle -ne 'Hidden' -or ($ArgumentList -join ' ') -ne '-u -m analysis.tagged_minute --watch' -or
        $WorkingDirectory -ne $financeRoot) { throw 'Unexpected collector launch' }
    $script:minuteLaunches++
    [pscustomobject]@{Id=44}
}
if ((Get-FinanceForecastStatus ($minuteStart.AddSeconds(-1))).minute_news -ne 'outside_study') {throw 'Early start'}
$r = Get-FinanceForecastStatus $minuteStart
if ($r.minute_news -ne 'already_running' -or $r.process_id -ne 42) {throw 'Duplicate or missing worker'}
$script:minuteCommand = 'python -m analysis.tagged_minute'
if ((Get-FinanceForecastStatus $minuteStart).minute_news -ne 'started') {throw 'Missing recovery'}
if ((Get-FinanceForecastStatus ($minuteStart.AddMinutes(1))).minute_news -ne 'between_checks') {throw 'Too frequent'}
if ((Get-FinanceForecastStatus ($minuteStart.AddMinutes(3))).minute_news -ne 'started') {throw 'No retry'}
if ((Get-FinanceForecastStatus ($minuteStart.AddDays(1))).minute_news -ne 'outside_study' -or $script:minuteLaunches -ne 2) {throw 'Incorrect expiry'}
Write-Output 'Minute news recovery tests passed'

function Get-FinanceEntrySessions {
    foreach ($date in @('2026-12-29','2026-12-30','2027-03-15')) {
        [pscustomobject]@{date=$date;open='09:30'}
    }
}
$entryStart = [datetime]::new(2026,12,29,14,20,0,[DateTimeKind]::Utc)
$script:entryLaunches = 0
$script:entryCommand = 'python -u -m analysis.entry_watch --watch'
function Get-CimInstance { [pscustomobject]@{CommandLine=$script:entryCommand; ProcessId=38} }
function Start-Process {
    param($FilePath,$ArgumentList,$WorkingDirectory,$WindowStyle,$RedirectStandardOutput,$RedirectStandardError,[switch]$PassThru)
    if ($WindowStyle -ne 'Hidden' -or ($ArgumentList -join ' ') -ne '-u -m analysis.entry_watch' -or
        $WorkingDirectory -ne $financeRoot) { throw 'Unexpected entry check' }
    $script:entryLaunches++
    [pscustomobject]@{Id=39}
}
if ((Get-FinanceEntryRecheck ($entryStart.AddSeconds(-1))) -ne 'outside_window') { throw 'Early recheck' }
if ((Get-FinanceEntryRecheck $entryStart) -ne 'already_running') { throw 'Duplicate check' }
$script:entryCommand = 'python -m analysis.entry_watch_other'
if ((Get-FinanceEntryRecheck $entryStart) -ne 'check_started') { throw 'Missing recheck' }
if ((Get-FinanceEntryRecheck ($entryStart.AddMinutes(1))) -ne 'between_checks') { throw 'Recheck cooldown' }
if ((Get-FinanceEntryRecheck ($entryStart.AddMinutes(2))) -ne 'check_started') { throw 'Missing retry' }
if ((Get-FinanceEntryRecheck ($entryStart.AddMinutes(5))) -ne 'outside_window' -or $script:entryLaunches -ne 2) { throw 'Late recheck' }
if ((Get-FinanceEntryRecheck $entryStart.AddDays(1)) -ne 'check_started') { throw 'Missed next session' }
if ((Get-FinanceEntryRecheck $entryStart.AddDays(3)) -ne 'outside_window') { throw 'Holiday launch' }
$summer = [datetime]::new(2027,3,15,13,20,0,[DateTimeKind]::Utc)
if ((Get-FinanceEntryRecheck $summer) -ne 'check_started') { throw 'Missed daylight time' }
if ((Get-FinanceEntryRecheck $summer.AddHours(1)) -ne 'outside_window') { throw 'Wrong UTC offset' }
if ($script:entryLaunches -ne 4) { throw 'Unexpected check count' }
Write-Output 'Entry recovery tests passed'

$script:nextAfternoonAttempt = $null
if ((Get-FinanceAfternoonStatus $entryStart) -ne 'already_running') { throw 'Duplicate afternoon launch' }
$script:afternoonResult = 'finance_ai.afternoon_breadth launched with process ID 123'
if ((Get-FinanceAfternoonStatus $entryStart) -ne 'started') { throw 'No afternoon restart' }
if ((Get-FinanceAfternoonStatus $entryStart.AddMinutes(4)) -ne 'between_checks') { throw 'Early afternoon retry' }
if ((Get-FinanceAfternoonStatus $entryStart.AddMinutes(5)) -ne 'started') { throw 'Missed afternoon retry' }
Write-Output 'Afternoon recovery tests passed'
