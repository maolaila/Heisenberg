#!/bin/bash
# 启动靶场 + 跑全量测试，一个脚本内完成（不跨 WSL 会话）
cd /tmp/atk
pkill -f target_linux.py 2>/dev/null
sleep 1
setsid nohup python3 target_linux.py 8766 > srv.log 2>&1 < /dev/null &
sleep 3
python3 full_linux.py
echo "--- server log ---"
head -5 srv.log
