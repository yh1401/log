#!/bin/bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"

echo "=========================================="
echo "   日志分析系统 调试启动脚本"
echo "=========================================="

OLD_PID=$(lsof -t -i:8000)
if [ -n "$OLD_PID" ]; then
    echo "杀掉旧进程: $OLD_PID"
    kill -9 $OLD_PID
    sleep 1
fi

if [ -d "venv" ]; then
    echo "使用虚拟环境"
    source venv/bin/activate
else
    echo "使用系统Python"
fi

export PYTHONPATH="$PROJECT_ROOT"
export PYTHONUNBUFFERED=1

echo "启动服务..."
cd web
uvicorn app:app --host 0.0.0.0 --port 8000 --log-level info