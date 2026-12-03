#!/bin/bash
# Feature study on the 4-year Kite history (engine/research.py): what predicts the move to 15:05, out of sample.
#   bash /opt/intraday-orders/server/research.sh
# Runs in the background (about 10-30 minutes). Result: /root/research.txt, also <server address>/data/research.txt
set -u
APP=/opt/intraday-orders
if [ "${1:-}" != "--run" ]; then
  nohup bash "$0" --run > /root/research.log 2>&1 &
  echo "Started in the background (pid $!). Done when this prints a report: cat /root/research.txt"
  exit 0
fi
H=/var/lib/intraday-history
cd "$APP"
rm -f /root/research.txt
ARCHIVE_DIR=$H XDG_CACHE_HOME=$H/cache nice -n 10 "$APP/venv/bin/python" -W ignore -m engine.research > /root/research.txt.tmp \
  && mv /root/research.txt.tmp /root/research.txt && install -m 644 -o orders -g orders /root/research.txt /var/lib/intraday-public/research.txt
echo "== $(date) finished"
