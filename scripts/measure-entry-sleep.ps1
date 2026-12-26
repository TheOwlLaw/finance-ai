param([Parameter(Mandatory)][string]$PythonExecutable, [switch]$Entries)
$ErrorActionPreference = 'Stop'
$events = Get-WinEvent -FilterHashtable @{
    LogName='System'
    ProviderName='Microsoft-Windows-Power-Troubleshooter'
    Id=1
    StartTime=(Get-Date).AddDays(-65)
}
$spans = foreach ($event in $events) {
    $record = [xml]$event.ToXml()
    $fields = @{}
    foreach ($field in $record.Event.EventData.Data) {
        $fields[$field.Name] = $field.InnerText
    }
    if (!$fields.SleepTime -or !$fields.WakeTime) { throw 'Missing sleep boundaries' }
    ,@($fields.SleepTime, $fields.WakeTime)
}
$options = @()
if ($Entries) { $options += "--entries" }
ConvertTo-Json -InputObject $spans -Compress | & $PythonExecutable -m finance_ai.sleep_coverage @options
if ($LASTEXITCODE -ne 0) { throw 'Could not measure sleep coverage.' }
