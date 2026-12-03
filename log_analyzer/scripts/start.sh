#!/bin/bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"

echo "=========================================="
echo "   日志分析系统 启动脚本"
echo "=========================================="

if [ ! -d "venv" ]; then
    echo "错误: 虚拟环境不存在，请先执行 install.sh"
    exit 1
fi

OLD_PID=$(lsof -t -i:8000)
if [ -n "$OLD_PID" ]; then
    echo "发现占用8000端口的旧进程，正在杀掉..."
    kill -9 $OLD_PID
    sleep 1
fi

source venv/bin/activate
export PYTHONPATH="$PROJECT_ROOT"

LOG_FILE="$PROJECT_ROOT/run.log"
> "$LOG_FILE"

echo "启动服务...（应用导入需要约90秒，请耐心等待）"
nohup python3 -m uvicorn log_analyzer.web.app:app --host 0.0.0.0 --port 8000 >> "$LOG_FILE" 2>&1 &
sleep 60

if lsof -i :8000 >/dev/null; then
    echo "✅ 服务后台启动成功 端口8000"
    echo "日志文件: $LOG_FILE"
    echo "访问地址: http://localhost:8000"
else
    echo "❌ 启动失败，查看日志：tail -f $LOG_FILE"
    tail -20 "$LOG_FILE"
fi