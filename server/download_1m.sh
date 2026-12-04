#!/bin/bash
# Download 4 years of Kite 1-minute bars (28 stocks + indices) into /var/lib/intraday-history/1m/ for the fill test.
#   bash /opt/intraday-orders/server/download_1m.sh
# Needs today's Kite login. Runs in the background (about 20-40 minutes). Progress: tail -3 /root/download_1m.log
set -u
APP=/opt/intraday-orders
if [ "${1:-}" != "--run" ]; then
  nohup bash "$0" --run > /root/download_1m.log 2>&1 &
  echo "Started in the background (pid $!). Progress: tail -3 /root/download_1m.log"
  exit 0
fi
set -a
[ -f /etc/nifty-orders.env ] && . /etc/nifty-orders.env
. /etc/intraday-orders.env
set +a
export KITE_SHARED_SESSION=/var/lib/nifty-orders/kite/session.json:/var/lib/intraday-orders/kite/session.json
export ARCHIVE_DIR=/var/lib/intraday-history XDG_CACHE_HOME=/var/lib/intraday-history/cache
cd "$APP"
nice -n 10 "$APP/venv/bin/python" -m engine.download_kite --days 1500 --interval minute
echo "== $(date) finished"
