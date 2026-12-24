#!/bin/bash
# IPTV 抓取 + 分组，每日 cron 跑（服务器版）
export PATH=/usr/bin:/bin
cd /home/admin/iptv
LOGF=/home/admin/iptv/output/run.log
echo "===== $(date "+%Y-%m-%d %H:%M:%S") 开始 =====" >> "$LOGF"
timeout 5400 /home/admin/iptv/venv/bin/python /home/admin/iptv/pipeline.py >> "$LOGF" 2>&1
echo "===== $(date "+%Y-%m-%d %H:%M:%S") 结束 =====" >> "$LOGF"
