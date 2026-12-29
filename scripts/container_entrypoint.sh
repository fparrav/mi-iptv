#!/usr/bin/env bash
set -uo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"

if [ -z "${ORACLE_PUBLIC_IP:-}" ]; then
    echo "[error] falta ORACLE_PUBLIC_IP"
    exit 1
fi

export TZ="${TZ:-America/Santiago}"
egress_url="${EGRESS_IP_URL:-https://api.ipify.org}"
interval="${INTERVAL_SECONDS:-900}"
limit="${SCRIPT_TIMEOUT_SECONDS:-600}"
max_cycles="${MAX_CYCLES:-0}"
octet='(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])'
ipv4="^($octet\.){3}$octet\$"
child=""
updated_day=""

stop() {
    [ -n "$child" ] && kill "$child" 2>/dev/null
    exit 0
}
trap stop TERM INT

interruptible() {
    "$@" &
    child=$!
    wait "$child"
    local status=$?
    child=""
    return "$status"
}

run_script() {
    interruptible timeout -k 30 "$limit" bash "$repo/scripts/$1"
}

home_egress() {
    local ip
    ip="$(curl -fsS --max-time 15 "$egress_url")" || ip=""
    if ! [[ "$ip" =~ $ipv4 ]] || [ "$ip" = "$ORACLE_PUBLIC_IP" ]; then
        echo "[error] la salida a internet no es la de la casa: '${ip:0:40}'"
        return 1
    fi
}

run_cycle() {
    home_egress || return 1
    local failed=0 now day
    run_script cron_online_refresh.sh || failed=1
    now="$(date +%F_%H%M)"
    day="${now%_*}"
    if [ "$day" != "$updated_day" ] && [ "$((10#${now#*_}))" -ge 705 ]; then
        if run_script cron_update.sh; then
            updated_day="$day"
        else
            failed=1
        fi
    fi
    return "$failed"
}

notify() {
    [ -n "${KUMA_PUSH_URL:-}" ] || return 0
    curl -fsS --max-time 15 -o /dev/null "$KUMA_PUSH_URL" || echo "[warn] no se pudo avisar a Uptime Kuma"
}

cycles=0
while true; do
    if run_cycle; then
        notify
    else
        echo "[error] ciclo fallido"
    fi
    cycles=$((cycles + 1))
    [ "$max_cycles" -gt 0 ] && [ "$cycles" -ge "$max_cycles" ] && exit 0
    interruptible sleep "$interval"
done
