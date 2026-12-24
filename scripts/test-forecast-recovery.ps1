# Exercise forecast recovery logic with simulated processes only.
$ErrorActionPreference = 'Stop'
$financeRoot = Split-Path -Parent $PSScriptRoot
$financeLogs = Join-Path $financeRoot 'logs'
$PythonExecutable = 'test-python'
$errors = $null
$tree = [Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot 'ensure-local-services.ps1'),[ref]$null,[ref]$errors)
if ($errors.Count) {throw $errors[0]}
. (Join-Path $PSScriptRoot 'forecast-recovery.ps1')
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
if ((Get-FinanceForecastStatus ($start.AddDays(34))).status -ne 'ended' -or $script:launches -ne 2) {throw 'Study did not end'}
Write-Output 'Forecast recovery tests passed'
