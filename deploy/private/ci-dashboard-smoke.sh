#!/usr/bin/env bash
# Run only on a disposable hosted CI machine.
set -euo pipefail
if [[ "${GITHUB_ACTIONS:-}" != true || "${RUNNER_ENVIRONMENT:-}" != github-hosted ]]; then
  echo 'This smoke test requires a disposable GitHub-hosted runner.' >&2
  exit 2
fi

unit='finance-ai@dashboard.service'
worker='finance-ai@worker.service'
intake='finance-ai@form4.service'
root='/srv/finance-ai'
status_file="$root/logs/dashboard-session.json"

cleanup() {
  outcome=$?
  if (( outcome != 0 )); then
    sudo systemctl status "$unit" "$worker" "$intake" --no-pager || true
    sudo journalctl -u "$unit" --no-pager -n 50 || true
    sudo find "$root/logs" -maxdepth 1 -name '*.err.log' -exec tail -n 30 {} + || true
  fi
  sudo systemctl stop "$unit" "$worker" "$intake" || true
  sudo rm -f /etc/finance-ai/ready
}
trap cleanup EXIT

sudo useradd --system --no-create-home finance-ai
sudo mkdir -p "$root" /etc/finance-ai
git archive HEAD | sudo tar -x -C "$root"
for dir in data logs research_runs backups; do
  sudo install -d -m 700 -o finance-ai -g finance-ai "$root/$dir"
done
sudo "$(command -v python)" -m venv "$root/.venv"
sudo "$root/.venv/bin/python" -m pip install -e "$root" pillow==13.0.0
sudo install -m 600 deploy/private/host.env.example /etc/finance-ai/host.env
sudo install -m 644 deploy/private/finance-ai@.service /etc/systemd/system/
sudo systemd-analyze verify /etc/systemd/system/finance-ai@.service
sudo install -D -m 644 deploy/private/finance-ai@form4.service.d/10-research.conf /etc/systemd/system/finance-ai@form4.service.d/10-research.conf
# No broker secrets or external connections in the worker/collector test.
for role in "$worker" "$intake"; do
  sudo mkdir -p "/run/systemd/system/$role.d"
  printf '%s\n' '[Service]' 'PrivateNetwork=yes' 'Restart=no' \
    'UnsetEnvironment=ALPACA_API_KEY ALPACA_SECRET_KEY' | \
    sudo tee "/run/systemd/system/$role.d/90-ci.conf" >/dev/null
done
sudo systemctl daemon-reload

# The ready marker is a manual act on a real host. Here it is scoped to CI.
sudo systemctl start "$unit"
if sudo systemctl is-active --quiet "$unit"; then
  echo 'Dashboard started without the readiness marker.' >&2
  exit 1
fi
sudo install -m 600 /dev/null /etc/finance-ai/ready
sudo systemctl start "$unit"

wait_for_dashboard() {
  for attempt in {1..30}; do
    if sudo test -f "$status_file" &&
       curl --fail --silent --max-time 2 http://127.0.0.1:8501/_stcore/health >/dev/null; then
      sudo systemctl is-active --quiet "$unit"
      # Verify the listening address, not just that localhost can connect.
      test "$(ss -H -ltn '( sport = :8501 )' | awk '{print $4}')" = '127.0.0.1:8501'
      return
    fi
    sleep 1
  done
  echo 'Dashboard did not reach local health endpoint.' >&2
  return 1
}

wait_for_dashboard
first_pid="$(sudo "$root/.venv/bin/python" -c 'import json,sys; print(json.load(open(sys.argv[1]))["process_id"])' "$status_file")"
sudo systemctl restart "$unit"
wait_for_dashboard
second_pid="$(sudo "$root/.venv/bin/python" -c 'import json,sys; print(json.load(open(sys.argv[1]))["process_id"])' "$status_file")"
test "$first_pid" != "$second_pid"
sudo systemctl stop "$unit"
test -z "$(ss -H -ltn '( sport = :8501 )')"

# Exercise the actual worker and the read-only intake against the same empty ledger.
sudo systemctl start "$worker"
for attempt in {1..60}; do
  worker_log="$(sudo find "$root/logs" -name 'worker-*.err.log' -print -quit)"
  sudo systemctl is-active --quiet "$worker"
  if sudo grep -q 'cycle_complete' "$worker_log" 2>/dev/null; then
    break
  fi
  sleep 1
done
sudo grep -q 'cycle_complete' "$worker_log"
sudo systemctl start "$intake"
state="$root/research_runs/form4-intake/coverage.state"
for attempt in {1..20}; do
  sudo systemctl is-active --quiet "$intake"
  if sudo test -s "$state"; then break; fi
  sleep 1
done
sudo "$root/.venv/bin/python" - "$state" <<'PY'
import json
import sys
from pathlib import Path
state = json.loads(Path(sys.argv[1]).read_bytes())
assert state['eligible'] == state['pending'] == state['invalid'] == 0
PY
sudo systemctl stop "$intake" "$worker"
