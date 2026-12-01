#!/bin/sh
# Run by Monit every cycle: posts each state change of the other services (failure, recovery) to Telegram.
# The bot token and chat id come from the 0600 file below; the token reaches curl through stdin, never argv.
CONF=/usr/local/etc/monit-telegram.conf
STATE=/var/db/monit-telegram.state
NEW="$STATE.new"
MSGS="$STATE.msgs"

. "$CONF" || exit 1
HOST=$(hostname -s)

SUMMARY=$(/usr/local/bin/monit summary -B 2>/dev/null) || exit 1
[ -n "$SUMMARY" ] || exit 1

# A service still initializing keeps its previous state; the first run records the state and sends nothing.
echo "$SUMMARY" | awk -v statefile="$STATE" -v newfile="$NEW" -v msgs="$MSGS" '
BEGIN {
    while ((getline l < statefile) > 0) { split(l, a, " "); old[a[1]] = a[2]; n++ }
    first = (n == 0)
    printf "" > newfile
    printf "" > msgs
}
/^ *(Monit|Service Name)/ || NF < 3 { next }
$1 == "Telegram_relay" { next }
{
    name = $1
    if ($2 == "OK") st = "OK"
    else if ($2 == "Initializing" || $2 == "Waiting") st = (name in old) ? old[name] : "OK"
    else st = "FAIL"
    line = $0; sub(/^ +/, "", line); gsub(/ +/, " ", line)
    print name, st > newfile
    if (!first && st == "FAIL" && old[name] != "FAIL") print "FAIL " line > msgs
    if (!first && st == "OK" && old[name] == "FAIL") print "OK " name " recovered" > msgs
}'

send() {
    printf 'url = "https://api.telegram.org/bot%s/sendMessage"\n' "$TOKEN" |
        /usr/local/bin/curl -sS -m 20 -K - -o /dev/null --fail \
            --data-urlencode "chat_id=$CHAT" --data-urlencode "text=$1"
}

while IFS= read -r m; do
    case "$m" in
        FAIL*) text="[$HOST] problem: ${m#FAIL }" ;;
        OK*) text="[$HOST] ok: ${m#OK }" ;;
        *) continue ;;
    esac
    # No Internet link (a secondary while its peer holds the uplink): keep the state, retry at the next cycle.
    send "$text" || { logger -t monit-telegram "send failed, retry at next cycle"; exit 0; }
done < "$MSGS"

mv "$NEW" "$STATE"
rm -f "$MSGS"
exit 0
