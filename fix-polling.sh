#!/bin/bash
BOT_TOKEN="8517789226:AAGmGZfsdoO4H2jLgt-DmITALuwg0srce_g"
RESULT="/Users/fruit/.openclaw/workspace/fix-polling-result.txt"

echo "=== $(date) ===" > "$RESULT"

# 1. Stop gateway
launchctl stop ai.openclaw.gateway
sleep 4
echo "Gateway stopped" >> "$RESULT"

# 2. Delete webhook (clean slate)
curl -s "https://api.telegram.org/bot${BOT_TOKEN}/deleteWebhook?drop_pending_updates=false" >> "$RESULT"
echo "" >> "$RESULT"

# 3. Flush any pending updates by doing getUpdates with offset=-1
curl -s "https://api.telegram.org/bot${BOT_TOKEN}/getUpdates?offset=-1&timeout=1" > /tmp/flush.json
echo "Flush result:" >> "$RESULT"
cat /tmp/flush.json >> "$RESULT"
echo "" >> "$RESULT"

# 4. If there was an update, acknowledge it
python3 -c "
import json
d=json.load(open('/tmp/flush.json'))
if d.get('result'):
    last_id = d['result'][-1]['update_id']
    print(f'Last update_id: {last_id}')
    # Acknowledge by calling with offset = last_id + 1
    import urllib.request
    url = f'https://api.telegram.org/bot$BOT_TOKEN/getUpdates?offset={last_id+1}&timeout=0'
    urllib.request.urlopen(url).read()
    print('Acknowledged')
else:
    print('No pending updates')
" >> "$RESULT" 2>&1

# 5. Now send a test message to the group
echo "" >> "$RESULT"
echo "Sending test message to group..." >> "$RESULT"
curl -s "https://api.telegram.org/bot${BOT_TOKEN}/sendMessage" \
  -d chat_id=-1003740642459 \
  -d text="🐷 请立即回复这条消息！我在测试能否收到群消息" >> "$RESULT"
echo "" >> "$RESULT"

# 6. Wait for user to reply, then check getUpdates
echo "Waiting 30s for reply..." >> "$RESULT"
sleep 30

echo "Checking getUpdates..." >> "$RESULT"
curl -s "https://api.telegram.org/bot${BOT_TOKEN}/getUpdates?timeout=5" | python3 -c "
import json,sys
d=json.load(sys.stdin)
print(f'ok={d.get(\"ok\")} count={len(d.get(\"result\",[]))}')
if not d.get('ok'):
    print(f'ERROR: {d.get(\"description\",\"unknown\")}')
for u in d.get('result',[]):
    msg = u.get('message',{})
    chat = msg.get('chat',{})
    print(f'  update_id={u[\"update_id\"]} chat_id={chat.get(\"id\")} type={chat.get(\"type\")} title={chat.get(\"title\",\"DM\")} text={msg.get(\"text\",\"\")[:80]}')
" >> "$RESULT" 2>&1

echo "" >> "$RESULT"
echo "=== Done $(date) ===" >> "$RESULT"

# 7. Restart gateway
launchctl start ai.openclaw.gateway
echo "Gateway restarted" >> "$RESULT"
