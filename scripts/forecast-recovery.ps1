function Get-FinanceForecastWorker([datetime]$now = [datetime]::UtcNow) {
    if ($now -ge [datetime]::new(2027,4,2,0,0,0,[DateTimeKind]::Utc)) {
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

function Get-FinanceMinuteNewsStatus([datetime]$now) {
    $start = [datetime]::new(2026,12,29,7,30,0,[DateTimeKind]::Utc)
    if ($now -lt $start -or $now -ge $start.AddDays(1)) { return 'outside_study' }
    if (!(Test-Path -LiteralPath (Join-Path $financeRoot 'analysis/tagged_minute.py'))) {
        return 'unavailable'
    }
    $workers = @(Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" |
        Where-Object { $_.CommandLine -match '\s-m\s+analysis[.]tagged_minute\s+--watch\s*$' })
    if ($workers.Count) { return 'already_running' }
    if ($script:nextMinuteNewsAttempt -and $now -lt $script:nextMinuteNewsAttempt) {
        return 'between_checks'
    }
    $script:nextMinuteNewsAttempt = $now.AddMinutes(3)
    $log = Join-Path $financeLogs 'tagged-minute-recovery'
    $job = Start-Process -FilePath $PythonExecutable -ArgumentList @('-u','-m','analysis.tagged_minute','--watch') -WorkingDirectory $financeRoot -WindowStyle Hidden -RedirectStandardOutput ($log+'.log') -RedirectStandardError ($log+'.err.log') -PassThru
    return 'started'
}

function Get-FinanceEntrySessions {
    $path = Join-Path $financeRoot 'research_runs/initial-coverage-calendar.json'
    $calendar = (Get-Content -LiteralPath $path -Raw | ConvertFrom-Json).payload
    if ($calendar.trial -ne 'momentum-forward-paper-v1') { throw 'Unexpected trial calendar' }
    return $calendar.sessions
}

function Get-FinanceEntryRecheck([datetime]$now) {
    $zone = [TimeZoneInfo]::FindSystemTimeZoneById('Eastern Standard Time')
    $eastern = [TimeZoneInfo]::ConvertTimeFromUtc($now,$zone)
    if ($eastern.Hour -ne 9 -or $eastern.Minute -lt 20 -or $eastern.Minute -ge 25) { return 'outside_window' }
    $date = $eastern.ToString('yyyy-MM-dd',[Globalization.CultureInfo]::InvariantCulture)
    $sessions = @(Get-FinanceEntrySessions | Where-Object { $_.date -eq $date })
    if (!$sessions.Count) { return 'outside_window' }
    if ($sessions.Count -ne 1 -or $sessions[0].open -ne '09:30') { return 'unavailable' }
    if (!(Test-Path -LiteralPath (Join-Path $financeRoot 'analysis/entry_watch.py'))) { return 'unavailable' }
    $workers = @(Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" |
        Where-Object { $_.CommandLine -match '\s-m\s+analysis[.]entry_watch(?:\s|$)' })
    if ($workers.Count) { return 'already_running' }
    if ($script:nextEntryAttempt -and $now -lt $script:nextEntryAttempt) { return 'between_checks' }
    $script:nextEntryAttempt = $now.AddMinutes(2)
    $log = Join-Path $financeLogs 'entry-recovery'
    # One read-only check. The Python guard also enforces the session deadline.
    $job = Start-Process -FilePath $PythonExecutable -ArgumentList @('-u','-m','analysis.entry_watch') -WorkingDirectory $financeRoot -WindowStyle Hidden -RedirectStandardOutput ($log+'.log') -RedirectStandardError ($log+'.err.log') -PassThru
    return 'check_started'
}

function Get-FinanceImpactForwardStatus([datetime]$now) {
    $start = [datetime]::new(2026,12,29,7,30,0,[DateTimeKind]::Utc)
    if ($now -lt $start -or $now -ge [datetime]::new(2027,1,30,0,0,0,[DateTimeKind]::Utc)) { return 'outside_study' }
    if (!(Test-Path -LiteralPath (Join-Path $financeRoot 'analysis/impact_forward.py'))) {
        return 'unavailable'
    }
    $workers = @(Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" |
        Where-Object { $_.CommandLine -match '\s-m\s+analysis[.]impact_forward\s*$' })
    if ($workers.Count) { return 'already_running' }
    if ($script:nextImpactForwardAttempt -and $now -lt $script:nextImpactForwardAttempt) {
        return 'between_checks'
    }
    $script:nextImpactForwardAttempt = $now.AddMinutes(5)
    $log = Join-Path $financeLogs 'impact-forward-recovery'
    $job = Start-Process -FilePath $PythonExecutable -ArgumentList @('-u','-m','analysis.impact_forward') -WorkingDirectory $financeRoot -WindowStyle Hidden -RedirectStandardOutput ($log+'.log') -RedirectStandardError ($log+'.err.log') -PassThru
    return 'started'
}

function Get-FinanceSecEarningsStatus([datetime]$now) {
    $start = [datetime]::new(2026,12,29,9,55,0,[DateTimeKind]::Utc)
    if ($now -lt $start -or $now -ge [datetime]::new(2027,1,29,0,0,0,[DateTimeKind]::Utc)) { return 'outside_study' }
    if (!(Test-Path -LiteralPath (Join-Path $financeRoot 'analysis/sec_earnings_discovery.py'))) {
        return 'unavailable'
    }
    $workers = @(Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" |
        Where-Object { $_.CommandLine -match '\s-m\s+analysis[.]sec_earnings_discovery\s+--watch\s*$' })
    if ($workers.Count) { return 'already_running' }
    if ($script:nextSecEarningsAttempt -and $now -lt $script:nextSecEarningsAttempt) {
        return 'between_checks'
    }
    $script:nextSecEarningsAttempt = $now.AddMinutes(5)
    $log = Join-Path $financeLogs 'sec-earnings-recovery'
    $job = Start-Process -FilePath $PythonExecutable -ArgumentList @('-u','-m','analysis.sec_earnings_discovery','--watch') -WorkingDirectory $financeRoot -WindowStyle Hidden -RedirectStandardOutput ($log+'.log') -RedirectStandardError ($log+'.err.log') -PassThru
    return 'started'
}

function Get-FinanceSecGuidanceStatus([datetime]$now) {
    $start = [datetime]::new(2026,12,29,10,0,0,[DateTimeKind]::Utc)
    if ($now -lt $start -or $now -ge [datetime]::new(2027,1,30,0,0,0,[DateTimeKind]::Utc)) { return 'outside_study' }
    if (!(Test-Path -LiteralPath (Join-Path $financeRoot 'analysis/sec_guidance_forward.py'))) {
        return 'unavailable'
    }
    $workers = @(Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" |
        Where-Object { $_.CommandLine -match '\s-m\s+analysis[.]sec_guidance_forward\s+--watch\s*$' })
    if ($workers.Count) { return 'already_running' }
    if ($script:nextSecGuidanceAttempt -and $now -lt $script:nextSecGuidanceAttempt) {
        return 'between_checks'
    }
    $script:nextSecGuidanceAttempt = $now.AddMinutes(5)
    $log = Join-Path $financeLogs 'sec-guidance-recovery'
    $job = Start-Process -FilePath $PythonExecutable -ArgumentList @('-u','-m','analysis.sec_guidance_forward','--watch') -WorkingDirectory $financeRoot -WindowStyle Hidden -RedirectStandardOutput ($log+'.log') -RedirectStandardError ($log+'.err.log') -PassThru
    return 'started'
}

function Get-FinanceStudyStatus([datetime]$now,[ValidateSet('statement_hour_pairs','endorsement_quotes','trial_first_close','disclosed_outcome','disclosed_hold','spy_early_risk','disclosed_fresh','sec_direct','ftc_direct','settlement_quotes','dec29_premarket','company_first_rss','company_first_forward','selector_daily','news_forward','mention_forward','peer_forward','breadth_forward','defense_forward','named_purchases','named_sensitivity','ulcc_forward','news_exits','dbc_midday')]$module) {
    $start = [datetime]::new(2026,12,29,10,15,0,[DateTimeKind]::Utc)
    $stop = $start.AddDays(1)
    $archive = $null
    $folder = 'disclosed-outcome-v1'
    if ($module -in @('company_first_rss','company_first_forward','selector_daily','news_forward')) {
        $start = [datetime]::new(2026,12,29,13,3,0,[DateTimeKind]::Utc)
        $stop = [datetime]::new(2027,1,28,0,0,0,[DateTimeKind]::Utc)
        if ($module -eq 'news_forward') {
            $stop = [datetime]::new(2027,2,1,0,0,0,[DateTimeKind]::Utc)
            $folder = 'delayed-news-v1'
            if (!(Test-Path -LiteralPath (Join-Path $financeRoot "research_runs/$folder/calendar.json"))) { return 'unavailable' }
        }
        if ($module -eq 'company_first_forward') { $stop = $stop.AddDays(7) }
        if ($module -eq 'selector_daily') {
            $stop = $stop.AddDays(7).AddHours(21).AddMinutes(16)
            $folder = 'selector-daily-v1'
            $archive = 'finished.json'
        }
    }
    if ($module -in @('ftc_direct','sec_direct')) {
        $start = [datetime]::new(2026,12,29,13,54,0,[DateTimeKind]::Utc)
        $stop = [datetime]::new(2027,2,4,20,44,55,[DateTimeKind]::Utc)
    }
    if ($module -in @('settlement_quotes','disclosed_fresh')) {
        $start = [datetime]::new(2026,12,29,13,50,0,[DateTimeKind]::Utc)
        $stop = [datetime]::new(2027,2,4,0,0,0,[DateTimeKind]::Utc)
    }
    if ($module -eq 'dec29_premarket') {
        $start = [datetime]::new(2026,12,29,12,51,0,[DateTimeKind]::Utc)
        $stop = [datetime]::new(2026,12,29,14,30,0,[DateTimeKind]::Utc)
        $folder = 'dec29-premarket'
        $archive = '1409.json'
    }
    if ($module -eq 'spy_early_risk') {
        $start = [datetime]::new(2026,12,29,11,35,0,[DateTimeKind]::Utc)
        $stop = [datetime]::new(2026,12,30,21,7,0,[DateTimeKind]::Utc)
        $folder = 'spy-early-risk-v1'
        $archive = 'bars.json'
    }
    if ($module -eq 'disclosed_outcome') {
        $stop = [datetime]::new(2027,1,5,21,16,0,[DateTimeKind]::Utc)
        $archive = 'quotes.json'
    }
    if ($module -eq 'disclosed_hold') {
        $stop = [datetime]::new(2027,1,12,21,16,0,[DateTimeKind]::Utc)
        $archive = 'five-sessions.json'
    }
    $closingStudies = @{
        named_purchases = @('named-purchases','last.json')
        named_sensitivity = @('named-purchases','control-last.json')
        ulcc_forward = @('ownership-13g','ulcc-exit.json')
        news_exits = @('delayed-news-v1/exit-comparison','long.json')
        dbc_midday = @('dbc-midday-v1','afternoon.json')
    }
    if ($closingStudies.ContainsKey($module)) {
        $start = [datetime]::new(2026,12,29,19,31,0,[DateTimeKind]::Utc)
        $stop = [datetime]::new(2026,12,30,20,50,0,[DateTimeKind]::Utc)
        $folder,$archive = $closingStudies[$module]
    }
    if ($module -eq 'defense_forward') {
        $stop = [datetime]::new(2027,1,29,21,0,0,[DateTimeKind]::Utc)
    }
    if ($module -eq 'mention_forward') {
        $stop = [datetime]::new(2027,2,2,0,0,0,[DateTimeKind]::Utc)
        $folder = 'mention-forward-v1'
        $archive = 'finished.json'
    }
    if ($module -eq 'peer_forward') {
        $stop = [datetime]::new(2027,4,6,0,0,0,[DateTimeKind]::Utc)
        $folder = 'peer-forward-v1'
        $archive = 'finished.json'
    }
    if ($module -eq 'breadth_forward') {
        $stop = [datetime]::new(2027,4,6,0,0,0,[DateTimeKind]::Utc)
        $folder = 'breadth-forward-v1'
        $archive = 'finished.json'
    }
    if ($module -eq 'trial_first_close') {
        $stop = [datetime]::new(2027,3,20,0,0,0,[DateTimeKind]::Utc)
    }
    if ($module -eq 'endorsement_quotes') {
        $start = $start.AddMinutes(3)
        $stop = [datetime]::new(2027,2,4,20,44,55,[DateTimeKind]::Utc)
    }
    if ($now -lt $start -or $now -ge $stop) { return 'outside_study' }
    if (!(Test-Path -LiteralPath (Join-Path $financeRoot "analysis/$module.py"))) { return 'unavailable' }
    if ($archive -and (Test-Path -LiteralPath (Join-Path $financeRoot "research_runs/$folder/$archive") -PathType Leaf)) {
        return 'archived'
    }
    $suffix = '\s+--watch\s*$'
    if ($module -in @('disclosed_outcome','breadth_forward','named_purchases','named_sensitivity','ulcc_forward','dbc_midday')) { $suffix = '(?:\s+--watch)?\s*$' }
    $pattern = '\s-m\s+analysis[.]' + $module + $suffix
    $workers = @(Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" |
        Where-Object { $_.CommandLine -match $pattern })
    if ($workers.Count) { return 'already_running' }
    if (!$script:studyAttempts) { $script:studyAttempts = @{} }
    if ($now -lt $script:studyAttempts[$module]) { return 'between_checks' }
    $script:studyAttempts[$module] = $now.AddMinutes(5)
    $log = Join-Path $financeLogs "$module-recovery"
    $job = Start-Process -FilePath $PythonExecutable -ArgumentList @('-u','-m',"analysis.$module",'--watch') -WorkingDirectory $financeRoot -WindowStyle Hidden -RedirectStandardOutput ($log+'.log') -RedirectStandardError ($log+'.err.log') -PassThru
    return 'started'
}

function Invoke-FinanceAfternoonLauncher {
    $launcher = Join-Path $financeRoot 'scripts/start-research-watchers.ps1'
    & $launcher -PythonExecutable $PythonExecutable -Only @('afternoon')
}

function Get-FinanceAfternoonStatus([datetime]$now) {
    if ($script:nextAfternoonAttempt -and $now -lt $script:nextAfternoonAttempt) { return 'between_checks' }
    $script:nextAfternoonAttempt = $now.AddMinutes(5)
    $result = Invoke-FinanceAfternoonLauncher
    if ($result -eq 'finance_ai.afternoon_breadth already present') {
        $script:nextAfternoonAttempt = $null
        return 'already_running'
    }
    if ($result -match '^finance_ai[.]afternoon_breadth launched with process ID [0-9]+$') { return 'started' }
    throw 'Unexpected afternoon collector response'
}

function Get-FinanceForecastStatus([datetime]$now = [datetime]::UtcNow) {
    $forecast = Get-FinanceForecastWorker $now
    try { $forecast.afternoon = Get-FinanceAfternoonStatus $now }
    catch { $forecast.afternoon = 'error' }
    try { $forecast.minute_news = Get-FinanceMinuteNewsStatus $now }
    catch { $forecast.minute_news = 'error' }
    try { $forecast.entry_recheck = Get-FinanceEntryRecheck $now }
    catch { $forecast.entry_recheck = 'error' }
    try { $forecast.impact_forward = Get-FinanceImpactForwardStatus $now }
    catch { $forecast.impact_forward = 'error' }
    try { $forecast.sec_earnings = Get-FinanceSecEarningsStatus $now }
    catch { $forecast.sec_earnings = 'error' }
    try { $forecast.sec_guidance = Get-FinanceSecGuidanceStatus $now }
    catch { $forecast.sec_guidance = 'error' }
    foreach ($module in @('statement_hour_pairs','endorsement_quotes','trial_first_close','disclosed_outcome','disclosed_hold','spy_early_risk','disclosed_fresh','sec_direct','ftc_direct','settlement_quotes','dec29_premarket','company_first_rss','company_first_forward','selector_daily','news_forward','mention_forward','peer_forward','breadth_forward','defense_forward','named_purchases','named_sensitivity','ulcc_forward','news_exits','dbc_midday')) {
        try { $forecast[$module] = Get-FinanceStudyStatus $now $module }
        catch { $forecast[$module] = 'error' }
    }
    return $forecast
}
