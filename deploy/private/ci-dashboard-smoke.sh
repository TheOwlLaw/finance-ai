#!/usr/bin/env bash
# Run only on a disposable hosted CI machine.
set -euo pipefail
if [[ "${GITHUB_ACTIONS:-}" != true || "${RUNNER_ENVIRONMENT:-}" != github-hosted ]]; then
  echo 'This smoke test requires a disposable GitHub-hosted runner.' >&2
  exit 2
fi

unit='finance-ai@dashboard.service'
root='/srv/finance-ai'
status_file="$root/logs/dashboard-session.json"

cleanup() {
  outcome=$?
  if (( outcome != 0 )); then
    sudo systemctl status "$unit" --no-pager || true
    sudo journalctl -u "$unit" --no-pager -n 50 || true
    sudo find "$root/logs" -maxdepth 1 -name 'dashboard-*.err.log' -exec tail -n 30 {} + || true
  fi
  sudo systemctl stop "$unit" || true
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
