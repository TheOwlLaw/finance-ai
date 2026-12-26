from dataclasses import replace
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from finance_ai.config import Settings

SPEC = importlib.util.spec_from_file_location('review_policy', Path(__file__).resolve().parents[1] / 'deploy/private/review_policy.py')
review = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(review)


class PolicyTests(unittest.TestCase):
    def test_roundtrip_disarmed_without_secrets(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {}, clear=True):
            root = Path(folder)
            source = replace(Settings.from_env(root), alpaca_api_key='secret-marker',
                             alpaca_secret_key='secret-marker', openai_api_key='secret-marker',
                             user_agent='secret-marker', auto_categories=('one','two'),
                             paper_trading_armed=True, auto_paper_enabled=True,
                             paper_max_order_notional=123.45, gdelt_enabled=False)
            output = root/'.env'
            review.export(source,output)
            self.assertNotIn('secret-marker',output.read_text())
            restored = Settings.from_env(root)
            self.assertFalse(restored.paper_trading_armed or restored.auto_paper_enabled)
            self.assertFalse(restored.alpaca_api_key or restored.alpaca_secret_key)
            self.assertEqual(review.fingerprint(source),review.fingerprint(restored))
            for drift in (dict(alpaca_data_feed='sip'),dict(paper_max_daily_loss=1.0),dict(poll_seconds=17)):
                self.assertNotEqual(review.fingerprint(source),review.fingerprint(replace(restored,**drift)))
            with self.assertRaises(FileExistsError):
                review.export(source,output)

    def test_invalid_policy_values_cannot_inject_settings(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {}, clear=True):
            root = Path(folder)
            source = Settings.from_env(root)
            for invalid in (dict(auto_categories=('abc\nFINANCE_AI_PAPER_ARMED=true',)),
                            dict(auto_order_notional=float('nan')), dict(alpaca_data_feed='bad')):
                with self.assertRaises(ValueError):
                    review.export(replace(source,**invalid), root/'review')
                self.assertFalse((root/'review').exists())
