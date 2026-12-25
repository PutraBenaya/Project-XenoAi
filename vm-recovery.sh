#!/usr/bin/env bash
# Invoked by a systemd timer on the Ubuntu VM. Do not log messages or credentials.
set -eu
state=/run/xenoverse-recovery
mkdir -p "$state"
chmod 700 "$state"
failed_twice() {
  if [[ -f "$state/$1" ]]; then
    rm -f "$state/$1"
    return 0
  fi
  touch "$state/$1"
  return 1
}
if curl --silent --fail --max-time 8 http://127.0.0.1:5000/healthz >/dev/null; then
  rm -f "$state/backend"
elif failed_twice backend; then
  echo 'Restarting unresponsive backend'
  systemctl restart xeno-backend
fi
if timeout 10 getent ahostsv4 web.whatsapp.com >/dev/null || timeout 10 getent ahostsv4 api.tavily.com >/dev/null; then
  rm -f "$state/dns"
elif failed_twice dns; then
  echo 'DNS lookup failed twice, refreshing resolver and DHCP'
  resolvectl flush-caches || true
  iface=$(ip -4 route show default | awk 'NR==1 {print $5}')
  if [[ -n "$iface" ]]; then networkctl renew "$iface" || true; fi
fi
if [[ "$(timedatectl show -p NTPSynchronized --value)" == yes ]]; then
  rm -f "$state/clock"
elif failed_twice clock; then
  echo 'NTP unsynchronized, restarting time sync'
  systemctl try-restart systemd-timesyncd
fi
if systemctl is-failed --quiet xeno-bridge; then systemctl restart xeno-bridge; fi
