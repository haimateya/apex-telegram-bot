#!/bin/bash
# Starts the WhatsApp bridge + Cloudflare tunnel
# Captures the tunnel URL and updates Railway WHATSAPP_BRIDGE_URL automatically
#
# Prerequisites:
#   brew install cloudflared node
#   npm install -g @railway/cli && railway login
#   Build your Baileys bridge: cd ~/whatsapp-bridge && npm install && npm run build

BRIDGE_DIR="${WHATSAPP_BRIDGE_DIR:-$HOME/whatsapp-bridge}"
LOG_FILE="$HOME/.apex-whatsapp-bridge.log"
RAILWAY_SERVICE="${RAILWAY_SERVICE_NAME:-Apex}"

export WHATSAPP_BRIDGE_SECRET="${WHATSAPP_BRIDGE_SECRET:?WHATSAPP_BRIDGE_SECRET is required}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

echo "[$(date)] Starting WhatsApp bridge..." >> "$LOG_FILE"

cd "$BRIDGE_DIR"
node dist/bridge.js >> "$LOG_FILE" 2>&1 &
BRIDGE_PID=$!
echo "[$(date)] Bridge PID: $BRIDGE_PID" >> "$LOG_FILE"

sleep 3

TUNNEL_LOG=$(mktemp)
/opt/homebrew/bin/cloudflared tunnel --url http://localhost:8766 --no-autoupdate >> "$TUNNEL_LOG" 2>&1 &
TUNNEL_PID=$!
echo "[$(date)] Tunnel PID: $TUNNEL_PID" >> "$LOG_FILE"

for i in $(seq 1 20); do
    TUNNEL_URL=$(grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' "$TUNNEL_LOG" 2>/dev/null | head -1)
    if [ -n "$TUNNEL_URL" ]; then
        break
    fi
    sleep 2
done

if [ -n "$TUNNEL_URL" ]; then
    echo "[$(date)] Tunnel URL: $TUNNEL_URL" >> "$LOG_FILE"
    cd "$HOME/apex-telegram-bot"
    railway variables --set "WHATSAPP_BRIDGE_URL=$TUNNEL_URL" --service "$RAILWAY_SERVICE" >> "$LOG_FILE" 2>&1
    echo "[$(date)] Railway updated with new tunnel URL" >> "$LOG_FILE"
else
    echo "[$(date)] ERROR: Could not get tunnel URL" >> "$LOG_FILE"
fi

wait $BRIDGE_PID
