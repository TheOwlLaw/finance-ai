# Observe two completed checks without launching or restarting any service.
param([int]$TimeoutSeconds = 180)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$path = Join-Path $root 'logs/local-watchdog-status.json'
$timer = [Diagnostics.Stopwatch]::StartNew()
$first = $null
while ($timer.Elapsed.TotalSeconds -lt $TimeoutSeconds) {
    try {
        $state = Get-Content -LiteralPath $path -Raw | ConvertFrom-Json
        $when = ([datetime]$state.checked_at).ToUniversalTime()
        $age = ([datetime]::UtcNow - $when).TotalSeconds
        $worker = @($state.services | Where-Object mode -eq 'serve')
        if ($worker.Count -ne 1 -or $age -lt 0 -or $age -gt 150) { throw 'No current observation' }
        $watch = Get-CimInstance Win32_Process -Filter "ProcessId=$([int]$state.watchdog_pid)"
        $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$([int]$worker[0].process_id)"
        if ($watch.CommandLine -notmatch 'ensure-local-services\.ps1.*-Watch' -or
            $proc.CommandLine -notmatch 'finance_ai\.cli\s+serve\b' -or
            $watch.CreationDate.ToUniversalTime() -gt $when -or
            $proc.CreationDate.ToUniversalTime() -gt $when) { throw 'Process identity mismatch' }
        $identity = "$($watch.ProcessId)/$($proc.ProcessId)/$($watch.CreationDate.Ticks)/$($proc.CreationDate.Ticks)"
        if (!$first -or $first.identity -ne $identity) {
            $first = @{identity=$identity; time=$when}
        } elseif ($when -ge $first.time.AddSeconds(60) -and
                  $worker[0].progress.freshness -eq 'recent' -and $worker[0].progress.paper -eq 'ok') {
            [pscustomobject]@{first_utc=$first.time; second_utc=$when; monitor=$watch.ProcessId
                worker=$proc.ProcessId; trial=$worker[0].progress.trial}
            return
        }
    } catch { $lastProblem = $_.Exception.Message }
    Start-Sleep -Seconds 5
}
throw "Unable to verify repeated checks within the observation period. $lastProblem"
