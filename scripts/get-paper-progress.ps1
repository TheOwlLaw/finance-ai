param([Parameter(Mandatory)]$Record, [datetime]$Now = [datetime]::UtcNow)
# Diagnostic only. Never acquire worker ownership or change execution controls.
$ErrorActionPreference = 'Stop'
$result = @{freshness='unknown'}
try {
    $started = ([datetime]$Record.started_at_utc).ToUniversalTime()
    $outputFile = Get-Item -LiteralPath $Record.stdout
    $last = if ($outputFile.Length) { $outputFile.LastWriteTimeUtc } else { $started }
    $age = [math]::Floor(($Now.ToUniversalTime() - $last).TotalSeconds)
    if ($age -lt 0 -or $last -lt $started.AddSeconds(-3)) { return $result }
    $result.age_seconds = $age
    if ($age -ge 300) { $result.freshness = 'stale' }
    elseif (!$outputFile.Length) { $result.freshness = 'starting' }
    if ($outputFile.Length) {
        $cycle = Get-Content -LiteralPath $Record.stdout -Tail 1 | ConvertFrom-Json
        if ($cycle.paper.status -and $cycle.prospective_trial.status) {
            $result.paper = $cycle.paper.status
            $result.trial = $cycle.prospective_trial.status
            if ($age -lt 300) { $result.freshness = 'recent' }
        }
    }
    $stage = Get-Content -LiteralPath $Record.stderr -Tail 1 | ConvertFrom-Json
    if ($stage.runtime_stage) { $result.last_stage = $stage.runtime_stage }
} catch { # A partial line or unavailable log must never trigger a second worker.
}
return $result
