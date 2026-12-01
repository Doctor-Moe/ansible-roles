#!/bin/sh
# Installs /usr/local/bin/gateway-check-<name>, run by Monit. Usage: install-gateway-check.sh <gateway> <weekdays_only 0|1> [<optional 0|1>].
# The check exits 1 while the gateway is down or unknown; a degraded one (delay, loss) still carries traffic and is no failure.
# With optional=1 a gateway that the node does not carry at all is no failure: the synchronised Monit service exists on both
# nodes of the pair, and Monit refuses to start when the script of a service is missing.
set -eu
gw=$1
weekdays_only=$2
optional=${3:-0}
case "$gw" in *[!A-Za-z0-9_]*|"") echo "bad gateway name" >&2; exit 2 ;; esac
case "$weekdays_only" in 0|1) ;; *) echo "weekdays_only must be 0 or 1" >&2; exit 2 ;; esac
case "$optional" in 0|1) ;; *) echo "optional must be 0 or 1" >&2; exit 2 ;; esac
dest=/usr/local/bin/gateway-check-$(printf '%s' "$gw" | tr 'A-Z' 'a-z')
tmp=$(mktemp)
{
  printf '#!/bin/sh\ngw=%s\nweekdays_only=%s\noptional=%s\n' "$gw" "$weekdays_only" "$optional"
  cat <<'EOF'
if [ "$weekdays_only" = 1 ] && [ "$(date +%u)" -ge 6 ]; then exit 0; fi
out=$(configctl interface gateways status 2>/dev/null | tr -d '\n ')
state=$(printf '%s' "$out" | sed -n "s/.*\"$gw\":{[^}]*\"status\":\"\([a-z_]*\)\".*/\1/p")
case "$state" in
  down|force_down) echo "$gw: $state"; exit 1 ;;
  "")
    if [ "$optional" = 1 ] && [ -n "$out" ] && ! printf '%s' "$out" | grep -q "\"$gw\":"; then echo "$gw: not carried by this node"; exit 0; fi
    echo "$gw: status unreadable"; exit 1 ;;
esac
exit 0
EOF
} > "$tmp"
if [ -f "$dest" ] && cmp -s "$tmp" "$dest"; then
  rm -f "$tmp"; echo UNCHANGED
else
  install -m 0755 "$tmp" "$dest"; rm -f "$tmp"; echo CHANGED
fi
