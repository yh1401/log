#!/bin/bash
cd /Users/a666/Documents/trae_projects/log
export PATH="/Library/Developer/CommandLineTools/usr/bin:/usr/bin:/bin:/usr/sbin:/sbin:/usr/local/bin"
export PYTHONPATH="/Users/a666/Documents/trae_projects/log:/Users/a666/Library/Python/3.9/lib/python/site-packages"

# 启动 uvicorn
nohup python3 -m uvicorn log_analyzer.web.app:app --host 0.0.0.0 --port 8888 --workers 1 > /tmp/loganalyzer-uvicorn.log 2>&1 &

echo "服务启动完成"

# 本地开发环境：启动 ngrok 隧道（打包时请注释或删除以下代码）
# ============================================
nohup ngrok http 8888 --domain=swept-habitat-daylight.ngrok-free.dev --log=stdout > /tmp/loganalyzer-ngrok.log 2>&1 &
# ============================================
