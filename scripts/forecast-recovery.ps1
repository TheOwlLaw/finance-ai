function Get-FinanceForecastStatus([datetime]$now = [datetime]::UtcNow) {
    if ($now -ge [datetime]::new(2027,1,28,0,0,0,[DateTimeKind]::Utc)) {
        return @{mode='forecast';status='ended'}
    }
    if (!(Test-Path -LiteralPath (Join-Path $financeRoot 'analysis/forecast_watch.py'))) {
        return @{mode='forecast';status='unavailable'}
    }
    $processes = @(Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" |
        Where-Object { $_.CommandLine -match '\s-m\s+analysis[.]forecast_watch(?:\s|$)' })
    if ($processes.Count) {
        return @{mode='forecast';status='already_running';process_id=$processes[0].ProcessId}
    }
    if ($now -lt $script:nextForecastAttempt) {
        return @{mode='forecast';status='between_checks'}
    }
    $script:nextForecastAttempt = $now.AddMinutes(5)
    $log = Join-Path $financeLogs 'forecast-recovery'
    $job = Start-Process -FilePath $PythonExecutable -ArgumentList @('-u','-m','analysis.forecast_watch') -WorkingDirectory $financeRoot -WindowStyle Hidden -RedirectStandardOutput ($log+'.log') -RedirectStandardError ($log+'.err.log') -PassThru
    return @{mode='forecast';status='check_started';process_id=$job.Id}
}
