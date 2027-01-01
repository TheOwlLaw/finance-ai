param(
    [Parameter(Mandatory)][int]$ExpectedWorker,
    [Parameter(Mandatory)][datetimeoffset]$Due,
    [Parameter(Mandatory)][string]$PythonExecutable
)
$ErrorActionPreference = 'Stop'
$helper = Join-Path $PSScriptRoot 'restart-paper-service.ps1'
$hash = (Get-FileHash -LiteralPath $helper).Hash
Write-Output "Waiting until $($Due.ToString('o')) for worker $ExpectedWorker"
while ([datetimeoffset]::UtcNow -lt $Due) {
    Start-Sleep -Seconds 10
}
if ([datetimeoffset]::UtcNow -gt $Due.AddMinutes(10)) { throw 'Maintenance window expired.' }
if ((Get-FileHash -LiteralPath $helper).Hash -ne $hash) { throw 'Restart helper changed.' }
& $helper -ExpectedWorker $ExpectedWorker -WatchdogHandoff -PythonExecutable $PythonExecutable
