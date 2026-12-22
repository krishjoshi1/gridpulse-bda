#!/bin/bash
# GridPulse live demo. Starts this project's own MongoDB (port 27018) if needed, then runs one command.
#   bash demo.sh start | risk | risk top 10 | risk MTR000123 | risk high 80 | q1 | q2 1000000 | q3 | q4 Industrial | q6 0.5 | stop
cd "$(dirname "$0")" || exit 1
PIDFILE=tools/mongod.pid
if [ "$1" = "stop" ]; then
  [ -f "$PIDFILE" ] && kill "$(cat "$PIDFILE")" 2>/dev/null; rm -f "$PIDFILE"; echo "MongoDB stopped"; exit 0
fi
if ! nc -z 127.0.0.1 27018 2>/dev/null; then
  echo "Starting MongoDB ..."
  nohup tools/mongod --dbpath tools/mongo-data --port 27018 --bind_ip 127.0.0.1 --wiredTigerCacheSizeGB 1.5 --logpath tools/mongod.log >/dev/null 2>&1 &
  echo $! > "$PIDFILE"
  for _ in $(seq 60); do nc -z 127.0.0.1 27018 2>/dev/null && break; sleep 0.5; done
  nc -z 127.0.0.1 27018 2>/dev/null || { echo "MongoDB did not start. See tools/mongod.log"; exit 1; }
fi
[ "$1" = "start" ] && { echo "MongoDB is ready on port 27018"; exit 0; }
exec tools/venv/bin/python demo.py "$@"
