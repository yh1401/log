#!/bin/bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"

echo "=========================================="
echo "   日志分析系统 - 预加载启动脚本"
echo "=========================================="

OLD_PID=$(lsof -t -i:8000)
if [ -n "$OLD_PID" ]; then
    echo "杀掉旧进程: $OLD_PID"
    kill -9 $OLD_PID
    sleep 1
fi

source venv/bin/activate
export PYTHONPATH="$PROJECT_ROOT"

echo "预加载应用模块..."
python3 -c "import sys; sys.path.insert(0, '$PROJECT_ROOT'); from log_analyzer.web.app import app; print('App preloaded')"
echo "应用模块预加载完成"

echo "启动服务..."
nohup python3 -m uvicorn log_analyzer.web.app:app --host 0.0.0.0 --port 8000 >> run.log 2>&1 &
sleep 5

if lsof -i :8000 >/dev/null; then
    echo "✅ 服务后台启动成功 端口8000"
    echo "访问地址: http://localhost:8000"
else
    echo "❌ 启动失败"
fi