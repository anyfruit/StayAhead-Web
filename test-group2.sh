#!/bin/bash
BOT_TOKEN="8517789226:AAGmGZfsdoO4H2jLgt-DmITALuwg0srce_g"
RESULT_FILE="/Users/fruit/.openclaw/workspace/test-group-result2.txt"

launchctl stop ai.openclaw.gateway
sleep 3

# Get FULL raw response from getUpdates
echo "=== Raw getUpdates response ===" > "$RESULT_FILE"
curl -s "https://api.telegram.org/bot${BOT_TOKEN}/getUpdates?timeout=5" >> "$RESULT_FILE"
echo "" >> "$RESULT_FILE"

# Also check getWebhookInfo
echo "=== Webhook info ===" >> "$RESULT_FILE"
curl -s "https://api.telegram.org/bot${BOT_TOKEN}/getWebhookInfo" >> "$RESULT_FILE"
echo "" >> "$RESULT_FILE"

# Try deleteWebhook first then getUpdates
echo "=== After deleteWebhook ===" >> "$RESULT_FILE"
curl -s "https://api.telegram.org/bot${BOT_TOKEN}/deleteWebhook" >> "$RESULT_FILE"
echo "" >> "$RESULT_FILE"
sleep 1
echo "=== getUpdates after deleteWebhook ===" >> "$RESULT_FILE"
curl -s "https://api.telegram.org/bot${BOT_TOKEN}/getUpdates?timeout=15" >> "$RESULT_FILE"
echo "" >> "$RESULT_FILE"

echo "=== Done $(date) ===" >> "$RESULT_FILE"
launchctl start ai.openclaw.gateway
