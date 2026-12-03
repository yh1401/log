#!/bin/bash
# Auto Commit Script - 自动检测文件变化并提交
# 运行方式: bash auto_commit.sh
# 或后台运行: nohup bash auto_commit.sh &

REPO_PATH="/Users/a666/Documents/trae_projects/log"
COMMIT_MSG_PREFIX="Auto commit"
CHECK_INTERVAL=5

echo "============================================"
echo "  Git Auto Commit Service"
echo "============================================"
echo "  Repository: $REPO_PATH"
echo "  Check Interval: ${CHECK_INTERVAL}s"
echo "============================================"
echo ""

cd "$REPO_PATH" || exit 1

while true; do
    # 检查是否有未提交的更改
    CHANGES=$(git status --porcelain 2>/dev/null)
    
    if [ -n "$CHANGES" ]; then
        echo "[$(date +'%Y-%m-%d %H:%M:%S')] 发现代码变更，正在提交..."
        
        # 添加所有更改
        git add .
        
        # 获取变更详情
        CHANGED_FILES=$(git status --short | wc -l)
        
        # 生成提交消息
        TIMESTAMP=$(date +'%Y-%m-%d %H:%M:%S')
        COMMIT_MSG="${COMMIT_MSG_PREFIX}: ${CHANGED_FILES} files changed (${TIMESTAMP})"
        
        # 提交
        git commit -m "$COMMIT_MSG"
        
        # 推送到远程
        git push origin main
        
        echo "[$(date +'%Y-%m-%d %H:%M:%S')] 提交成功！"
        echo "--------------------------------------------"
    else
        echo "[$(date +'%Y-%m-%d %H:%M:%S')] 无变更"
    fi
    
    sleep $CHECK_INTERVAL
done
