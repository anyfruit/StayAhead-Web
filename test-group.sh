#!/bin/bash
# Test if bot receives group messages
BOT_TOKEN="8517789226:AAGmGZfsdoO4H2jLgt-DmITALuwg0srce_g"
RESULT_FILE="/Users/fruit/.openclaw/workspace/test-group-result.txt"

echo "=== Test started at $(date) ===" > "$RESULT_FILE"

# Stop gateway
launchctl stop ai.openclaw.gateway
sleep 3
echo "Gateway stopped" >> "$RESULT_FILE"

# Send a message from the bot to prompt user reply
curl -s "https://api.telegram.org/bot${BOT_TOKEN}/sendMessage" \
  -d chat_id=-1003740642459 \
  -d text="🐷 测试中！请回复这条消息（@mininipiggbot 你好）" >> "$RESULT_FILE"
echo "" >> "$RESULT_FILE"

# Poll for updates with 20s timeout
echo "Polling for updates..." >> "$RESULT_FILE"
curl -s "https://api.telegram.org/bot${BOT_TOKEN}/getUpdates?timeout=20&allowed_updates=%5B%22message%22%2C%22my_chat_member%22%2C%22chat_member%22%2C%22edited_message%22%5D" | python3 -c "
import json,sys
d=json.load(sys.stdin)
print(f'ok={d[\"ok\"]} count={len(d.get(\"result\",[]))}')
for u in d.get('result',[]):
    print(json.dumps(u, indent=2, ensure_ascii=False)[:800])
    print('---')
" >> "$RESULT_FILE" 2>&1

echo "=== Test done at $(date) ===" >> "$RESULT_FILE"

# Restart gateway
launchctl start ai.openclaw.gateway
echo "Gateway restarted" >> "$RESULT_FILE"
