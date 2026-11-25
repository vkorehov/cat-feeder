#!/bin/bash
# Build the feeder server for the Pi (vhome, pi@192.168.1.159, aarch64) and (re)start it there as the systemd unit
# feeder-server (feeder-server.service, as pi).
#   server/deploy.sh [check-in seconds]   FEEDER_CHECKIN_S for the env file (default 60 for the bench; the server's
#                                         own default is 3600)
# On the Pi: /home/pi/feeder-server/ holds the binary, env (FEEDER_CHECKIN_S, FEEDER_PIN_KEY from .secrets/feeder_pairing_secret),
# tls/ (ca.crt, server.crt, server.key from .secrets/pki: tools/pki/feeder_pki.py), fcm.json (.secrets/fcm.json, the
# Firebase service account's key, when there is one), images/ (bl616_main.bin:
# firmware/bl616_main `make publish`), crashes.jsonl, phones.json, metrics.jsonl. The env and the key go over stdin into
# 600 files, never on a command line (fcm.json too). Ports 8444 (boards, mTLS) and 8093 (app) must be free or held by feeder-server
# itself: checked first, nothing is changed otherwise.
set -euo pipefail
HOST=pi@192.168.1.159
D=feeder-server                          # under the pi user's home
cd "$(dirname "$0")"
SECRETS=../.secrets
PKI=$SECRETS/pki
for f in ca.crt server.crt server.key; do
    [ -s "$PKI/$f" ] || { echo "no $PKI/$f: tools/pki/feeder_pki.py ca, server"; exit 1; }
done
KEY=$(tr -d ' \n' < "$SECRETS/feeder_pairing_secret")
[[ $KEY =~ ^[0-9a-fA-F]{64}$ ]] || { echo "no 64-hex-digit key in $SECRETS/feeder_pairing_secret"; exit 1; }
go vet ./...
go test -count=1 ./...
BIN=$(mktemp)
trap 'rm -f "$BIN"' EXIT
GOOS=linux GOARCH=arm64 go build -ldflags "-s -w" -o "$BIN" .
echo "binary $(sha256sum "$BIN" | cut -c1-16)"
# the ports: free, or the feeder server's own (another program there, e.g. the watermeter service: stop here)
OTHERS=$(ssh "$HOST" 'sudo ss -ltnpH "( sport = :8444 or sport = :8093 )"' | grep -v '"feeder-server"' || true)
if [ -n "$OTHERS" ]; then
    echo "port 8444 or 8093 on the Pi is held by another program; not deployed:"
    echo "$OTHERS"
    exit 1
fi
ssh "$HOST" "mkdir -p ~/$D/images ~/$D/tls && chmod 700 ~/$D ~/$D/tls"
scp -q "$BIN" "$HOST:$D/feeder-server.new"
scp -q feeder-server.service "$PKI/ca.crt" "$PKI/server.crt" "$HOST:$D/"
ssh "$HOST" "mv ~/$D/ca.crt ~/$D/server.crt ~/$D/tls/"
ssh "$HOST" "umask 077 && cat > ~/$D/tls/server.key" < "$PKI/server.key"
# the Firebase service account's key for the failed-feeding push (fcm.go), when there is one; none: pushes only logged
if [ -s "$SECRETS/fcm.json" ]; then
    ssh "$HOST" "umask 077 && cat > ~/$D/fcm.json" < "$SECRETS/fcm.json"
else
    echo "no $SECRETS/fcm.json: the server logs failed feedings, no push"
fi
printf 'FEEDER_CHECKIN_S=%s\nFEEDER_PIN_KEY=%s\n' "${1:-60}" "$KEY" | ssh "$HOST" "umask 077 && cat > ~/$D/env && chmod 600 ~/$D/env"
ssh "$HOST" "chmod +x ~/$D/feeder-server.new && mv ~/$D/feeder-server.new ~/$D/feeder-server &&
  sudo cp ~/$D/feeder-server.service /etc/systemd/system/ && sudo systemctl daemon-reload &&
  sudo systemctl enable --now feeder-server && sudo systemctl restart feeder-server"
# up = feeder-server listens on both ports (the mTLS one only once the certificates loaded); 10 s at most
for i in $(seq 1 10); do
    sleep 1
    UP=$(ssh "$HOST" 'sudo ss -ltnpH "( sport = :8444 or sport = :8093 )"' | grep -c '"feeder-server"' || true)
    if [ "$UP" -ge 2 ]; then
        echo "OK: feeder-server listening on 8444 and 8093 after $i s"
        exit 0
    fi
done
echo "FAIL: feeder-server not listening on 8444 and 8093 within 10 s: ssh $HOST journalctl -u feeder-server -n 30"
exit 1
