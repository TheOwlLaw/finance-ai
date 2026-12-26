from datetime import datetime, timezone, timedelta
import importlib.util
from pathlib import Path
import tempfile
import unittest

from finance_ai.trial_monitor import verify_linux_process

ROOT = Path(__file__).resolve().parents[1]


class PrivateHostingTests(unittest.TestCase):
    def test_linux_identity_rejects_reused_pid_and_zombie(self):
        with tempfile.TemporaryDirectory() as directory:
            proc = Path(directory)
            (proc / '123').mkdir()
            (proc / 'stat').write_text('btime 1000\n')
            fields = ['S'] + ['0'] * 18 + ['500']
            path = proc / '123' / 'stat'
            path.write_text('123 (worker (paper)) ' + ' '.join(fields))
            started = datetime.fromtimestamp(1005, timezone.utc)
            self.assertTrue(verify_linux_process(123, started, proc, 100)['alive'])
            self.assertFalse(verify_linux_process(123, started + timedelta(seconds=10), proc, 100)['alive'])
            fields[0] = 'Z'
            path.write_text('123 (worker) ' + ' '.join(fields))
            self.assertFalse(verify_linux_process(123, started, proc, 100)['alive'])
            self.assertFalse(verify_linux_process(124, started, proc, 100)['alive'])

    def test_launcher_import_is_inert_and_commands_are_fixed(self):
        spec = importlib.util.spec_from_file_location('private_service', ROOT / 'deploy/private/service.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(module.command('worker')[-1], 'serve')
        self.assertEqual(module.command('filings')[-1], 'filings-watch')
        for role, target in [('replay','noon_checks'),('ownership','ownership_review'),
                             ('ownership-quotes','ownership_quotes'),('official','official_watch'),('attention','official_attention'),
                             ('afternoon','afternoon_breadth'),('headline-quote','headline_quote_watch')]:
            command = module.command(role)
            self.assertEqual(command[1:3], ['-m','finance_ai.'+target])
            self.assertEqual('--watch' in command, role in ('attention','afternoon','replay','ownership','ownership-quotes'))
        for role in ('form4','form4-screen','form4-forward','form4-liquidity','form4-daily'):
            target = 'form4_intake' if role == 'form4' else role.replace('-', '_')
            self.assertEqual(module.command(role)[1:], ['-m','finance_ai.'+target,'--watch'])
            override = ROOT / f'deploy/private/finance-ai@{role}.service.d/10-research.conf'
            if role == 'form4':
                unset = override.read_text().split('UnsetEnvironment=')[1].split()
                self.assertTrue({'ALPACA_API_KEY','ALPACA_SECRET_KEY'} <= set(unset))
                self.assertEqual(module.child_environment(role, {'FINANCE_AI_USER_AGENT':'sec'})
                                 ['FINANCE_AI_USER_AGENT'], 'sec')
            if role in ('form4-forward','form4-liquidity'):
                self.assertIn('Restart=on-failure', override.read_text().splitlines())
        for role in ('glng-pair', 'dal-owner', 'owner-clusters', 'owner-quotes'):
            target = role.replace('-', '_')
            self.assertEqual(module.command(role)[1:], ['-m', 'analysis.' + target, '--watch'])
            if role != 'owner-quotes':
                self.assertTrue((ROOT / 'analysis' / (target + '_registration.json')).is_file())
            override = ROOT / f'deploy/private/finance-ai@{role}.service.d/10-research.conf'
            self.assertIn('Restart=on-failure', override.read_text().splitlines())
        host = dict(ALPACA_API_KEY='key', ALPACA_SECRET_KEY='secret', OTHER_TOKEN='private',
                    FINANCE_AI_PAPER_ARMED='true', FINANCE_AI_AUTO_PAPER_ENABLED='true')
        self.assertEqual(module.command('purchase-context')[1:], ['-m', 'finance_ai.purchase_context'])
        for name, filename in [('filings', '10-research.conf'), ('purchase-context', '10-public.conf')]:
            override = ROOT / f'deploy/private/finance-ai@{name}.service.d' / filename
            cleared = override.read_text().split('UnsetEnvironment=')[1].split()
            self.assertTrue(set(host).difference({'OTHER_TOKEN'}) <= set(cleared))
        filing_env = module.child_environment('filings', dict(host, FINANCE_AI_USER_AGENT='contact', FINANCE_AI_DB='db'))
        self.assertEqual(filing_env['FINANCE_AI_USER_AGENT'], 'contact')
        self.assertEqual(filing_env['FINANCE_AI_DB'], 'db')
        import re
        script = (ROOT / 'scripts/start-research-watchers.ps1').read_text()
        jobs = script.split('$jobs = [ordered]@{')[1].split('}')[0]
        local = dict(re.findall(r"(?m)^    '?([a-z0-9-]+)'? = '([a-z0-9_.]+)'", jobs))
        self.assertEqual(local, module.WATCHERS)
        for name in ('chip-forward','dal-window','revision-pair','commodity-forward','open-comparison'):
            target = local[name] if name != 'open-comparison' else 'finance_ai.open_comparison'
            self.assertEqual(module.command(name)[1:], ['-m', target, '--watch'])
            config = ROOT / f'deploy/private/finance-ai@{name}.service.d/10-research.conf'
            self.assertIn('Restart=on-failure', config.read_text().splitlines())
            if name == 'open-comparison':
                self.assertIn('open-comparison-v1/registration.json', config.read_text())
        self.assertEqual(module.command('chip-policy')[1:], ['-m', 'analysis.chip_policy', '--watch'])
        public = ROOT / 'deploy/private/finance-ai@chip-policy.service.d/10-public.conf'
        self.assertIn('EnvironmentFile=', public.read_text().splitlines())
        self.assertEqual(module.command('forecast')[1:], ['-u','-m','analysis.forecast_watch','--watch'])
        override = (ROOT / 'deploy/private/finance-ai@forecast.service.d/10-research.conf').read_text()
        self.assertIn('Restart=on-failure', override.splitlines())
        self.assertIn('late-targets-v1/2026-12-28.call.json', override)
        self.assertIn('forecast-outcomes/targets.json', override)
        for role in (*module.WATCHERS, 'filings', 'forecast'):
            env = module.child_environment(role, host)
            self.assertNotIn('OTHER_TOKEN', env)
            for key in ('ALPACA_API_KEY', 'ALPACA_SECRET_KEY'):
                self.assertEqual(key in env, role not in ('official','ownership','form4','filings','purchase-context','chip-policy'))
            self.assertEqual(env['FINANCE_AI_PAPER_ARMED'], 'false')
            self.assertEqual(env['FINANCE_AI_AUTO_PAPER_ENABLED'], 'false')
        self.assertEqual(module.child_environment('worker', host), host)
        override = ROOT / 'deploy/private/finance-ai@official.service.d/10-public.conf'
        self.assertIn('EnvironmentFile=', override.read_text().splitlines())
        dashboard = module.command('dashboard')
        self.assertEqual(dashboard[dashboard.index('--server.address') + 1], '127.0.0.1')
        with self.assertRaises(ValueError):
            module.command('arbitrary command')

    def test_review_defaults_disarm_and_require_explicit_host_readiness(self):
        env = (ROOT / 'deploy/private/host.env.example').read_text()
        self.assertIn('FINANCE_AI_PAPER_ARMED=false', env)
        self.assertIn('FINANCE_AI_AUTO_PAPER_ENABLED=false', env)
        unit = (ROOT / 'deploy/private/finance-ai@.service').read_text()
        self.assertIn('ConditionPathExists=/etc/finance-ai/ready', unit)
        self.assertIn('KillMode=control-group', unit)
        self.assertIn('User=finance-ai', unit)


if __name__ == '__main__':
    unittest.main()
