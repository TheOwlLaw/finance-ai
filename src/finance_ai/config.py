from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os


def _file_settings(base: Path) -> dict[str, str]:
    path = base / ".env"
    if not path.exists():
        return {}
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


@dataclass(frozen=True)
class Settings:
    database_path: Path
    poll_seconds: int
    user_agent: str
    alpaca_api_key: str | None
    alpaca_secret_key: str | None
    alpaca_data_feed: str
    openai_api_key: str | None
    openai_model: str
    paper_trading_armed: bool
    paper_max_order_notional: float
    paper_max_position_notional: float
    paper_max_daily_loss: float
    auto_paper_enabled: bool
    auto_categories: tuple[str, ...]
    auto_min_confidence: float
    auto_order_notional: float
    auto_max_daily_orders: int
    auto_max_daily_notional: float
    auto_max_concurrent_positions: int
    auto_cooldown_seconds: int
    auto_max_hold_seconds: int
    gdelt_enabled: bool

    @classmethod
    def from_env(cls, base_dir: Path | None = None) -> "Settings":
        base = base_dir or Path.cwd()
        file_values = _file_settings(base)

        def setting(name: str, default: str = "") -> str:
            return os.environ.get(name, file_values.get(name, default))

        raw_db = setting("FINANCE_AI_DB", "./data/rapid_events.sqlite3")
        database_path = Path(raw_db)
        if not database_path.is_absolute():
            database_path = (base / database_path).resolve()
        poll = int(setting("FINANCE_AI_POLL_SECONDS", "60"))
        if poll < 15:
            raise ValueError("FINANCE_AI_POLL_SECONDS must be at least 15")
        user_agent = setting("FINANCE_AI_USER_AGENT", "FinanceAIResearch/0.1 contact-required")
        max_order = float(setting("FINANCE_AI_PAPER_MAX_ORDER_NOTIONAL", "100"))
        max_position = float(setting("FINANCE_AI_PAPER_MAX_POSITION_NOTIONAL", "500"))
        max_daily_loss = float(setting("FINANCE_AI_PAPER_MAX_DAILY_LOSS", "50"))
        if min(max_order, max_position, max_daily_loss) <= 0:
            raise ValueError("paper risk limits must be positive")
        auto_confidence = float(setting("FINANCE_AI_AUTO_MIN_CONFIDENCE", "0.90"))
        auto_notional = float(setting("FINANCE_AI_AUTO_ORDER_NOTIONAL", "25"))
        auto_daily_orders = int(setting("FINANCE_AI_AUTO_MAX_DAILY_ORDERS", "3"))
        auto_daily_notional = float(setting("FINANCE_AI_AUTO_MAX_DAILY_NOTIONAL", "75"))
        auto_positions = int(setting("FINANCE_AI_AUTO_MAX_CONCURRENT_POSITIONS", "2"))
        auto_cooldown = int(setting("FINANCE_AI_AUTO_COOLDOWN_SECONDS", "1800"))
        auto_hold = int(setting("FINANCE_AI_AUTO_MAX_HOLD_SECONDS", "3600"))
        if not 0 <= auto_confidence <= 1 or min(auto_notional, auto_daily_orders, auto_daily_notional,
                                                auto_positions, auto_cooldown, auto_hold) <= 0:
            raise ValueError("automatic paper policy values are invalid")
        return cls(
            database_path=database_path,
            poll_seconds=poll,
            user_agent=user_agent,
            alpaca_api_key=setting("ALPACA_API_KEY") or None,
            alpaca_secret_key=setting("ALPACA_SECRET_KEY") or None,
            alpaca_data_feed=setting("ALPACA_DATA_FEED", "iex"),
            openai_api_key=setting("OPENAI_API_KEY") or None,
            openai_model=setting("FINANCE_AI_OPENAI_MODEL", "gpt-5.4-mini"),
            paper_trading_armed=setting("FINANCE_AI_PAPER_ARMED", "false").lower() == "true",
            paper_max_order_notional=max_order,
            paper_max_position_notional=max_position,
            paper_max_daily_loss=max_daily_loss,
            auto_paper_enabled=setting("FINANCE_AI_AUTO_PAPER_ENABLED", "false").lower() == "true",
            auto_categories=tuple(filter(None, (item.strip() for item in setting(
                "FINANCE_AI_AUTO_CATEGORIES", "monetary_policy"
            ).split(",")))),
            auto_min_confidence=auto_confidence,
            auto_order_notional=auto_notional,
            auto_max_daily_orders=auto_daily_orders,
            auto_max_daily_notional=auto_daily_notional,
            auto_max_concurrent_positions=auto_positions,
            auto_cooldown_seconds=auto_cooldown,
            auto_max_hold_seconds=auto_hold,
            gdelt_enabled=setting("FINANCE_AI_GDELT_ENABLED", "true").lower() == "true",
        )
