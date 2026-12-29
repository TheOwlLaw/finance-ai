"""Read-only RSS overlap report."""
import json
from pathlib import Path

from finance_ai.config import Settings
from finance_ai.timeutils import utc_now
from finance_ai.world_news_overlap import audit


if __name__ == "__main__":
    print(json.dumps(audit(Path.cwd(), Settings.from_env().database_path, utc_now()), indent=2))
