#!/bin/sh
# Installs /usr/local/bin/kea-ha-check, run by Monit. It exits 1 unless the Kea HA state of both families is hot-standby with the peer in contact,
# because a server that left that state (terminated, partner-down) stays silent otherwise while the pair has lost its redundancy.
set -eu
dest=/usr/local/bin/kea-ha-check
tmp=$(mktemp)
cat > "$tmp" <<'EOF'
#!/bin/sh
rc=0
for svc in dhcp4 dhcp6; do
  out=$(curl -s -m 10 -X POST -H 'Content-Type: application/json' -d "{\"command\":\"status-get\",\"service\":[\"$svc\"]}" http://127.0.0.1:8000/ || true)
  state=$(printf '%s' "$out" | tr -d '\n ' | sed -n 's/.*"local":{[^}]*"state":"\([a-z-]*\)".*/\1/p')
  if [ "$state" != "hot-standby" ]; then echo "$svc: local state '${state:-unreadable}'"; rc=1; fi
  if printf '%s' "$out" | tr -d '\n ' | grep -q '"communication-interrupted":true'; then echo "$svc: peer communication interrupted"; rc=1; fi
done
exit $rc
EOF
if [ -f "$dest" ] && cmp -s "$tmp" "$dest"; then
  rm -f "$tmp"; echo UNCHANGED
else
  install -m 0755 "$tmp" "$dest"; rm -f "$tmp"; echo CHANGED
fi
