from __future__ import annotations

import argparse
import json
from pathlib import Path

from .config import Settings
from .mapping import DeterministicMapper
from .intelligence import CompanyAssetIntelligence
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .providers.official import official_sources
from .providers.news import news_sources
from .execution import PaperExecutionService, PaperRiskLimits
from .automation import AutomaticPaperPilot, AutomationPolicy
from .service import ObserverService
from .research import OpenAIResponsesClassifier
from .storage import Database
from .operations import backup_database, operational_health, supervise
from .replay import HistoricalEventReplay, ReplayConfig
from .timeutils import utc_now
from .inventory import InventoryRefresh
from .inventory_study import evaluate as evaluate_inventory
from .runtime import ContinuousRuntime
from .sector_volume_forward import refresh as refresh_sector_volume
from .dollar_forward import refresh as refresh_dollar
from .leadership_forward import refresh as refresh_leadership
from .headline_study import refresh as refresh_headlines
from .cross_market_worker import ShadowRefresh
from .trial_distributions import refresh as refresh_distributions
from .performance import PaperPerformanceTracker
from .forecast_capture import ForecastOutcomeCollector
from .strategy_experiment import execute_experiment
from .insider_experiment import execute_study
from .providers.sec_insiders import SecInsiderArchive
from .paper_trial import ProspectivePaperTrial,save_trial_status
from .filing_research import SecFilingResearch
from .guidance_experiment import execute_study as execute_guidance_study


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def build_service(settings: Settings) -> ObserverService:
    database = Database(settings.database_path)
    database.initialize()
    database.remove_invalid_derived_symbols()
    database.remove_invalid_derived_symbols()
    mapper = DeterministicMapper.from_json(project_root() / "config" / "event_mappings.json")
    intelligence = CompanyAssetIntelligence.from_json(project_root() / "config" / "company_intelligence.json")
    intelligence = intelligence.with_sec_company_directory(project_root() / "data" / "sec_company_tickers.json")
    sources = official_sources(settings.user_agent)
    if settings.gdelt_enabled:
        news = news_sources(settings.user_agent)
        for source in news:
            if hasattr(source,'restore_schedule'):
                source.restore_schedule(database)
        sources += news
    market = None
    if settings.alpaca_api_key and settings.alpaca_secret_key:
        market = AlpacaMarketData(settings.alpaca_api_key, settings.alpaca_secret_key, settings.alpaca_data_feed)
    classifier = None
    if settings.openai_api_key:
        classifier = OpenAIResponsesClassifier(settings.openai_api_key, settings.openai_model)
    return ObserverService(database, sources, mapper, market, classifier=classifier,
                           asset_intelligence=intelligence)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Finance AI rapid-event observer (market data only; no orders)")
    parser.add_argument("command", choices=("init-db", "run-once", "run-cycle", "classify-existing", "enrich-existing", "phase10-audit", "reconcile-paper",
                                            "auto-paper-once", "replay", "evaluate-predictions", "benchmark-evaluation", "collect-forecast-outcomes", "paper-performance", "research-experiment", "insider-experiment", "guidance-experiment", "filings-scan", "filings-watch", "trial-preview", "trial-preflight", "trial-arm", "trial-status", "trial-cycle", "trial-stop", "health", "supervise", "backup", "serve"))
    parser.add_argument("--benchmark", default="SPY")
    parser.add_argument("--cost-bps", type=float, default=10)
    parser.add_argument("--materiality-bps", type=float, default=5)
    parser.add_argument("--experiment", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--research-feed", choices=('iex', 'sip'))
    args = parser.parse_args(argv)
    root = project_root()
    settings = Settings.from_env(root)
    if args.command=='guidance-experiment':
        if not settings.alpaca_api_key or not settings.alpaca_secret_key:
            parser.error('guidance research requires Alpaca market-data and read-only calendar access')
        history=AlpacaMarketData(settings.alpaca_api_key,settings.alpaca_secret_key,'sip')
        calendar=AlpacaPaperBroker(settings.alpaca_api_key,settings.alpaca_secret_key).calendar
        result=execute_guidance_study(args.experiment or root/'config'/'guidance_experiment_v1.json',
            args.output or root/'research_runs'/'explicit-guidance-tilt-v1',settings.user_agent,history,calendar,
            progress=lambda row:print(json.dumps(row),flush=True))
        print(json.dumps({'decision':result['decision'],'signals':len(result['selection']['signals']),
                          'rejection_reasons':result.get('rejection_reasons',[])}))
        return 0
    if args.command in ('filings-scan', 'filings-watch'):
        import time
        policy = json.loads((root/'config'/'filing_research.json').read_text(encoding='utf-8'))
        collector = SecFilingResearch(Database(settings.database_path), settings.database_path.parent/'corporate_filings',
                                     policy, settings.user_agent)
        while True:
            print(json.dumps(collector.collect()), flush=True)
            if args.command == 'filings-scan':
                return 0
            time.sleep(policy['poll_seconds'])
    if args.command.startswith('trial-'):
        if not settings.alpaca_api_key or not settings.alpaca_secret_key:
            parser.error('trial commands require Alpaca paper credentials')
        database=Database(settings.database_path)
        if args.command != 'trial-preflight':
            database.initialize()
        broker=AlpacaPaperBroker(settings.alpaca_api_key,settings.alpaca_secret_key)
        market=AlpacaMarketData(settings.alpaca_api_key,settings.alpaca_secret_key,settings.alpaca_data_feed)
        history=AlpacaMarketData(settings.alpaca_api_key,settings.alpaca_secret_key,'sip')
        executor=PaperExecutionService(database,broker,market,PaperRiskLimits(settings.paper_max_order_notional,
            settings.paper_max_position_notional,settings.paper_max_daily_loss),armed=settings.paper_trading_armed)
        plan=json.loads((root/'config'/'paper_trial_v1.json').read_text(encoding='utf-8'))
        trial=ProspectivePaperTrial(database,executor,history,plan)
        if args.command=='trial-preflight':
            print(json.dumps(trial.entry_preflight()))
            return 0
        if args.command=='trial-preview':
            print(trial.preview())
        elif args.command=='trial-arm':
            if executor.reconcile()['status']!='ok':
                parser.error('paper reconciliation must be healthy before arming a trial')
            print(trial.arm())
        elif args.command=='trial-stop':
            trial.request_stop(); print(trial.report())
        elif args.command=='trial-cycle':
            print(trial.run_once())
        else:
            print(trial.report())
        save_trial_status(root/'research_runs'/plan['trial_id'],trial.report(),plan)
        return 0
    if args.command == 'insider-experiment':
        if not settings.alpaca_api_key or not settings.alpaca_secret_key:
            parser.error('insider-experiment requires Alpaca market-data credentials')
        market = AlpacaMarketData(settings.alpaca_api_key, settings.alpaca_secret_key, 'sip')
        archive = SecInsiderArchive(settings.user_agent, root/'data'/'sec_insider')
        print(execute_study(args.experiment or root/'config'/'insider_experiment_v1.json',
                            args.output or root/'research_runs'/'sec-insider-purchases-v1', archive, market))
        return 0
    if args.command == 'research-experiment':
        if not settings.alpaca_api_key or not settings.alpaca_secret_key:
            parser.error('research-experiment requires Alpaca market-data credentials')
        feed = args.research_feed or settings.alpaca_data_feed
        market = AlpacaMarketData(settings.alpaca_api_key, settings.alpaca_secret_key, feed)
        print(execute_experiment(args.experiment or root/'config'/'strategy_experiment_v1.json',
                                 args.output or root/'research_runs'/('etf-regime-research-v1' + ('-sip' if feed == 'sip' else '')), market))
        return 0
    service = build_service(settings)
    if args.command == "collect-forecast-outcomes":
        if not settings.alpaca_api_key or not settings.alpaca_secret_key:
            parser.error("collect-forecast-outcomes requires Alpaca credentials")
        market = AlpacaMarketData(settings.alpaca_api_key, settings.alpaca_secret_key, settings.alpaca_data_feed)
        collector = ForecastOutcomeCollector(service.database, market, args.benchmark, args.cost_bps, args.materiality_bps)
        print({'collection': collector.collect(), **collector.summary()})
        return 0
    if args.command == "paper-performance":
        if not settings.alpaca_api_key or not settings.alpaca_secret_key:
            parser.error("paper-performance requires Alpaca credentials")
        broker = AlpacaPaperBroker(settings.alpaca_api_key, settings.alpaca_secret_key)
        market = AlpacaMarketData(settings.alpaca_api_key, settings.alpaca_secret_key, settings.alpaca_data_feed)
        report = PaperPerformanceTracker(service.database, broker, market, args.benchmark).refresh()
        print({key: value for key, value in report.items() if key != "series"})
        return 0
    if args.command == "benchmark-evaluation":
        print(service.database.benchmark_evaluation(args.benchmark, args.cost_bps, args.materiality_bps))
        return 0
    if args.command == "init-db":
        print(f"Initialized {settings.database_path}")
        return 0
    if args.command == "run-once":
        print(service.run_once())
        return 0
    if args.command == "classify-existing":
        print(service.classify_existing())
        return 0
    if args.command == "enrich-existing":
        print(service.enrich_existing())
        return 0
    if args.command == "phase10-audit":
        refreshed = service.database.refresh_decision_analytics(
            utc_now(), settings.auto_order_notional, full_rebuild=True)
        refreshed["shadow_outcomes"] = service.database.refresh_shadow_outcomes(utc_now())
        print({**refreshed, "diagnostics": service.database.decision_diagnostics()})
        return 0
    if args.command == "health":
        print(operational_health(service.database))
        return 0
    if args.command == "supervise":
        print(supervise(service.database))
        return 0
    if args.command == "backup":
        print(backup_database(settings.database_path, root / "backups", utc_now()))
        return 0
    if args.command == "replay":
        print(HistoricalEventReplay(service.database).run(ReplayConfig(utc_now(), 30, 3600, 10)))
        return 0
    if args.command == "evaluate-predictions":
        added = service.database.refresh_prediction_outcomes(utc_now())
        print({"new_outcomes": added, **service.database.prediction_evaluation_summary()})
        return 0
    if args.command in {"reconcile-paper", "auto-paper-once", "run-cycle", "serve"}:
        if args.command in {"run-cycle", "serve"} and (not settings.alpaca_api_key or not settings.alpaca_secret_key):
            runtime = ContinuousRuntime(service)
            print(runtime.run_once()) if args.command == "run-cycle" else runtime.serve(settings.poll_seconds)
            return 0
        if not settings.alpaca_api_key or not settings.alpaca_secret_key:
            parser.error("reconcile-paper requires Alpaca credentials")
        broker = AlpacaPaperBroker(settings.alpaca_api_key, settings.alpaca_secret_key)
        market = AlpacaMarketData(settings.alpaca_api_key, settings.alpaca_secret_key, settings.alpaca_data_feed)
        executor = PaperExecutionService(
            service.database, broker, market,
            PaperRiskLimits(settings.paper_max_order_notional, settings.paper_max_position_notional,
                            settings.paper_max_daily_loss),
            armed=settings.paper_trading_armed,
        )
        if args.command == "reconcile-paper":
            print(executor.reconcile())
            return 0
        pilot = AutomaticPaperPilot(service.database, executor, AutomationPolicy(
            settings.auto_paper_enabled, settings.auto_categories, settings.auto_min_confidence,
            settings.auto_order_notional, settings.auto_max_daily_orders, settings.auto_max_daily_notional,
            settings.auto_max_concurrent_positions, settings.auto_cooldown_seconds, settings.auto_max_hold_seconds,
        ))
        if args.command in {"run-cycle", "serve"}:
            history=AlpacaMarketData(settings.alpaca_api_key,settings.alpaca_secret_key,'sip')
            trial=ProspectivePaperTrial(service.database,executor,history,
                json.loads((root/'config'/'paper_trial_v1.json').read_text(encoding='utf-8')))
            news = AlpacaMarketData(settings.alpaca_api_key, settings.alpaca_secret_key, timeout=5)
            runtime = ContinuousRuntime(service, executor, pilot,
                                        PaperPerformanceTracker(service.database, broker, market, args.benchmark),
                                        ForecastOutcomeCollector(service.database, market, args.benchmark,
                                                                 args.cost_bps, args.materiality_bps),trial, distribution_refresh=refresh_distributions,
                                        sector_volume_refresh=(lambda: refresh_sector_volume(root,broker,history))
                                        if args.command=='serve' else None,
                                        dollar_refresh=(lambda: refresh_dollar(root,broker,history))
                                        if args.command=='serve' else None,
                                        leadership_refresh=(lambda: refresh_leadership(root,broker,history))
                                        if args.command=='serve' else None,
                                        news_refresh=(lambda: refresh_headlines(root, settings.database_path, broker, news, history))
                                        if args.command=='serve' and settings.gdelt_enabled else None,
                                        inventory_refresh=InventoryRefresh(root,settings.user_agent,
                                            lambda now: evaluate_inventory(root,broker,history,now)) if args.command=='serve' else None,
                                        shadow_refresh=ShadowRefresh(root, broker, history) if args.command=='serve' else None)
            print(runtime.run_once()) if args.command == "run-cycle" else runtime.serve(settings.poll_seconds)
            return 0
        print(pilot.run_once())
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
