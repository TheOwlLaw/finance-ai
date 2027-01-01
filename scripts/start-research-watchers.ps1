param([Parameter(Mandatory)][string]$PythonExecutable, [switch]$InspectOnly, [string[]]$Only)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = (Resolve-Path -LiteralPath $PythonExecutable).Path
$jobs = [ordered]@{
    'downside' = 'analysis.downside_trial'
    'chip-forward' = 'analysis.chip_forward'
    'chip-policy' = 'analysis.chip_policy'
    'open-comparison' = 'open_comparison'
    'dal-window' = 'analysis.dal_window'
    'revision-pair' = 'analysis.revision_pair'
    'credit-replication' = 'analysis.credit_replication'
    'commodity-replay' = 'analysis.commodity_replay'
    'commodity-forward' = 'analysis.commodity_forward'
    'owner-quotes' = 'analysis.owner_quotes'
    'xrn-quotes' = 'analysis.xrn_quotes'
    'world-news-pairs' = 'analysis.world_news_pairs'
    'glng-quotes' = 'analysis.glng_quotes'
    'glng-pair' = 'analysis.glng_pair'
    'dal-owner' = 'analysis.dal_owner'
    'owner-clusters' = 'analysis.owner_clusters'
    'purchase-context' = 'purchase_context'
    official = 'official_watch'
    attention = 'official_attention'
    replay = 'noon_checks'
    ownership = 'ownership_review'
    form4 = 'form4_intake'
    'form4-daily' = 'form4_daily'
    'form4-screen' = 'form4_screen'
    'form4-forward' = 'form4_forward'
    'form4-liquidity' = 'form4_liquidity'
    'ownership-quotes' = 'ownership_quotes'
    afternoon = 'afternoon_breadth'
    'headline-quote' = 'headline_quote_watch'
}
if ($PSBoundParameters.ContainsKey("Only")) {
    if (!$Only.Count) { throw "Select at least one research job." }
    foreach ($name in $Only) {
        if (!$name -or !$jobs.Contains($name)) { throw "Unknown research job: $name" }
    }
}
$mutex = [Threading.Mutex]::new($false, 'Local\FinanceAIResearchStart')
$locked = $false
$priorPath = $env:PYTHONPATH
try {
    $locked = $mutex.WaitOne(0)
    if (-not $locked) { throw 'Another research startup is in progress.' }
    $env:PYTHONPATH = Join-Path $root 'src'
    $logs = Join-Path $root 'logs'
    if (-not $InspectOnly) { New-Item -ItemType Directory -Force -Path $logs | Out-Null }
    foreach ($key in $jobs.Keys) {
        if ($Only -and $key -notin $Only) { continue }
        if ($key -eq 'open-comparison' -and !(Test-Path (Join-Path $root 'research_runs/open-comparison-v1/registration.json'))) { continue }
        $module = $jobs[$key]
        if (!$module.StartsWith('analysis.')) { $module = 'finance_ai.' + $module }
        $pattern = '\s-m\s+' + [regex]::Escape($module) + '(?:\s|$)'
        $existing = Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" |
            Where-Object { $_.CommandLine -match $pattern }
        if ($existing) { Write-Output "$module already present"; continue }
        if ($InspectOnly) { Write-Output "$module absent"; continue }
        $arguments = @('-m',$module)
        if ($key -eq 'downside') { $arguments += '--watch' }
        if ($key -in @('chip-forward','chip-policy','dal-window','revision-pair','commodity-forward','commodity-replay','credit-replication','owner-quotes','dal-owner','xrn-quotes','world-news-pairs','glng-quotes','glng-pair','owner-clusters','open-comparison','attention','afternoon','replay','ownership','ownership-quotes','form4','form4-forward','form4-liquidity','form4-screen','form4-daily')) { $arguments += '--watch' }
        $out = Join-Path $logs "$key-watch.log"
        $err = Join-Path $logs "$key-watch.err"
        foreach ($file in @($out,$err)) {
            if (Test-Path -LiteralPath $file) {
                Copy-Item -LiteralPath $file -Destination ($file + '.' + [guid]::NewGuid().ToString('N'))
            }
        }
        $proc = Start-Process -FilePath $python -ArgumentList $arguments -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
        if ($proc.WaitForExit(2000)) { throw "$module exited during startup. Inspect its local log." }
        Write-Output "$module launched with process ID $($proc.Id)"
    }
} finally {
    $env:PYTHONPATH = $priorPath
    if ($locked) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
