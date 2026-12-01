#!/bin/sh
# Installs /usr/local/bin/vpn-server-watch-<name>, a loop that mails (and posts to Telegram when its relay is configured) each change of the server an OpenVPN client is connected to,
# and the boot hook that starts it. Usage: install-server-watch.sh <name> <interface> <mailserver> <port> <from> <to> <interval>.
set -eu
name=$1; iface=$2; mailsrv=$3; port=$4; from=$5; to=$6; interval=$7
case "$name" in *[!A-Za-z0-9_]*|"") echo "bad name" >&2; exit 2 ;; esac
case "$iface" in *[!A-Za-z0-9_]*|"") echo "bad interface" >&2; exit 2 ;; esac
case "$interval" in *[!0-9]*|"") echo "bad interval" >&2; exit 2 ;; esac
lname=$(printf '%s' "$name" | tr 'A-Z' 'a-z')
dest=/usr/local/bin/vpn-server-watch-$lname
hook=/usr/local/etc/rc.syshook.d/start/95-vpn-server-watch-$lname
pidfile=/var/run/vpn-server-watch-$lname.pid
tmp=$(mktemp)
{
  printf '#!/bin/sh\nstate=/var/db/vpn-server-%s\niface=%s\nmailsrv=%s\nport=%s\nfrom=%s\nto=%s\ninterval=%s\n' "$lname" "$iface" "$mailsrv" "$port" "$from" "$to" "$interval"
  cat <<'EOF'
CONF=/usr/local/etc/monit-telegram.conf
host=$(hostname -s)
notify() {
  text="$1"
  printf 'From: %s\nTo: %s\nSubject: [%s] %s\n\n%s\n' "$from" "$to" "$host" "VPN server changed" "$text" |
    /usr/local/bin/curl -sS -m 20 --mail-from "$from" --mail-rcpt "$to" -T - "smtp://$mailsrv:$port" >/dev/null 2>&1 && m=ok || m=failed
  t=none
  if [ -r "$CONF" ]; then
    t=$( . "$CONF"; printf 'url = "https://api.telegram.org/bot%s/sendMessage"\n' "$TOKEN" |
      /usr/local/bin/curl -sS -m 20 -K - -o /dev/null --fail --data-urlencode "chat_id=$CHAT" --data-urlencode "text=[$host] $text" >/dev/null 2>&1 && echo ok || echo failed )
  fi
  logger -t vpn-server-watch "$text (mail $m, telegram $t)"
}
while :; do
  cur=$(sockstat -4 -c 2>/dev/null | awk '$2 ~ /openvpn/ {print $7; exit}'); cur=${cur%:*}
  # Only an established tunnel counts: a failing connection attempt shows a socket too, but the interface has no address then.
  if [ -n "$cur" ] && ifconfig "$iface" 2>/dev/null | grep -q 'inet '; then
    prev=$(cat "$state" 2>/dev/null || true)
    if [ "$prev" != "$cur" ]; then
      printf '%s\n' "$cur" > "$state"
      [ -n "$prev" ] && notify "VPN server changed from $prev to $cur: the Internet address of the clients changes"
    fi
  fi
  sleep "$interval"
done
EOF
} > "$tmp"
changed=0
if ! [ -f "$dest" ] || ! cmp -s "$tmp" "$dest"; then install -m 0755 "$tmp" "$dest"; changed=1; fi
printf '#!/bin/sh\n/usr/sbin/daemon -f -p %s %s\n' "$pidfile" "$dest" > "$tmp"
if ! [ -f "$hook" ] || ! cmp -s "$tmp" "$hook"; then install -m 0755 "$tmp" "$hook"; changed=1; fi
rm -f "$tmp" "/usr/local/bin/vpn-server-check-$lname"
running=0
if [ -f "$pidfile" ] && kill -0 "$(cat "$pidfile")" 2>/dev/null; then running=1; fi
if [ "$changed" = 1 ] && [ "$running" = 1 ]; then pkill -F "$pidfile" || true; running=0; fi
if [ "$running" = 0 ]; then /usr/sbin/daemon -f -p "$pidfile" "$dest"; changed=1; fi
if [ "$changed" = 1 ]; then echo CHANGED; else echo UNCHANGED; fi
