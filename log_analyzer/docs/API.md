# Log Analyzer API 接口文档 (v2.7.1 - 完整版本)

> 版本: v2.7.1
> 更新日期: 2026-07-08
> 基础URL: `http://localhost:8000`

---

## 目录

1. [概述](#1-概述)
   - [分析模式对比](#1-1-分析模式对比)
   - [认证机制](#1-2-认证机制)
   - [通用请求头](#1-3-通用请求头)
   - [统一响应格式](#1-4-统一响应格式)
   - [权限说明](#1-5-权限说明)
2. [用户识别机制](#2-用户识别机制)
3. [文件管理接口](#3-文件管理接口)
   - [POST /api/upload - 上传文件](#31-上传文件)
   - [POST /api/list-dir - 服务器路径浏览](#32-服务器路径浏览单一接口)
   - [GET /api/download/{file_path} - 文件下载](#33-文件下载)
4. [日志处理接口](#4-日志处理接口)
   - [POST /api/process - 开始处理日志文件（统一接口）](#41-开始处理日志文件统一接口)
5. [任务管理接口](#5-任务管理接口)
   - [GET /api/task/{task_id} - 获取任务状态](#51-获取任务状态)
   - [POST /api/task/{task_id}/cancel - 取消任务](#52-取消任务)
6. [流式输出接口](#6-流式输出接口)
   - [GET /api/stream/{task_id} - 流式分析结果（SSE）](#61-流式分析结果sse)
7. [报告接口](#7-报告接口)
   - [GET /api/reports - 获取报告列表](#71-获取报告列表)
   - [GET /api/report/download/{report_name} - 下载报告](#72-下载报告)
   - [DELETE /api/report/{report_name} - 删除报告](#73-删除报告)
8. [历史报告 CRUD 接口](#8-历史报告-crud-接口)
   - [POST /api/history/reports - 创建历史报告记录](#81-创建历史报告记录)
   - [GET /api/history/reports - 获取历史报告列表](#82-获取历史报告列表)
   - [GET /api/history/reports/{report_id} - 获取单个报告详情](#83-获取单个报告详情)
   - [PUT /api/history/reports/{report_id} - 更新报告记录](#84-更新报告记录)
   - [GET /api/history/reports/search - 搜索历史报告](#85-搜索历史报告)
   - [DELETE /api/history/reports/{report_id} - 删除历史记录](#86-删除历史记录)
9. [数据备份接口](#9-数据备份接口)
   - [POST /api/backup/create - 创建备份](#91-创建备份)
   - [POST /api/backup/export - 导出用户数据](#92-导出用户数据)
   - [POST /api/backup/import - 导入用户数据](#93-导入用户数据)
10. [用户操作历史记录接口](#10-用户操作历史记录接口)
    - [POST /api/history/actions - 创建操作记录](#101-创建操作记录)
    - [GET /api/history/actions - 获取操作记录列表](#102-获取操作记录列表)
    - [GET /api/history/actions/types - 获取操作类型列表](#103-获取操作类型列表)
    - [GET /api/history/actions/count - 获取操作统计](#104-获取操作统计)
    - [GET /api/history/actions/{action_id} - 获取单个操作记录](#105-获取单个操作记录)
    - [DELETE /api/history/actions/{action_id} - 删除操作记录](#106-删除操作记录)
    - [DELETE /api/history/actions/cleanup - 清理操作记录](#107-清理操作记录)
11. [系统接口](#11-系统接口)
    - [GET /api/health - 健康检查](#111-健康检查)
    - [GET /api/system/config - 获取系统配置](#112-获取系统配置)
    - [POST /api/initialize - 系统初始化](#113-系统初始化)
12. [错误码定义](#12-错误码定义)
13. [数据隔离与存储方案](#13-数据隔离与存储方案)
14. [接口调用示例](#14-接口调用示例)

---

## 1. 概述

### 1.1 分析模式对比

系统提供两种分析模式：

- **LLM模式**：基于大语言模型进行深度语义分析，支持复杂问题诊断，响应较慢（5-30秒/1000条），有API调用成本
- **规则模式**：基于预定义规则进行快速匹配，响应极快（<1秒/1000条），完全免费，适用于批量扫描和实时监控

### 1.2 认证机制

采用简化认证机制：
- **移除 Token 鉴权**：不再需要登录、Token验证、登出等流程
- **采用请求头识别用户身份**：通过 `X-User-Id` 头传递用户ID
- **默认用户支持**：未携带头时使用 `default_user`

### 1.3 通用请求头

| 请求头 | 必填 | 说明 |
|--------|------|------|
| `X-User-Id` | 否 | 用户业务ID（缺失则使用 `default_user`），用于身份识别和数据隔离 |
| `X-User_Name` | 否 | 用户显示名称（可选，未提供时自动使用 user_id），用于界面显示 |
| `Content-Type` | 是 | `application/json` 或 `multipart/form-data` |

### 1.4 统一响应格式

```json
{
    "code": 0,
    "message": "操作成功",
    "data": { ... }
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| code | int | 状态码，0=成功，非0=失败 |
| message | string | 操作结果描述 |
| data | object/null | 响应数据 |

### 1.5 权限说明

**v2.5.1 权限优化**：移除了管理员权限限制，所有用户可访问以下功能：

| 权限级别 | 说明 | 适用接口 |
|----------|------|----------|
| 公开 | 无需认证 | `/api/health` |
| 用户级 | 需要 X-User-Id | 大部分业务接口 |
| 数据隔离 | 用户只能访问自己的数据 | 历史报告（仅自己的）、上传文件、任务 |
| 全局访问 | 可访问但数据隔离 | 历史报告管理、操作日志查询、操作统计 |

---

## 2. 用户识别机制

### 2.1 工作流程

```
┌─────────┐                              ┌─────────┐                          ┌─────────┐
│  客户端  │                              │  API    │                          │ 存储层  │
└────┬────┘                              └────┬────┘                          └────┬────┘
     │                                         │                                   │
     │  1. 任意API请求                          │                                   │
     │  Header: X-User-Id: user_001
X-User_Name: user_001            │                                   │
     │────────────────────────────────────────>│                                   │
     │                                         │  2. 提取 X-User-Id                │
     │                                         │     (无值则用 default_user)       │
     │                                         │                                   │
     │                                         │  3. 获取/创建用户档案             │
     │                                         │──────────────────────────────────>│
     │                                         │                                   │
     │                                         │  4. 返回用户信息                  │
     │                                         │<──────────────────────────────────│
     │                                         │                                   │
     │                                         │  5. 执行业务逻辑（用户隔离）       │
     │                                         │──────────────────────────────────>│
     │                                         │                                   │
     │  6. 返回该用户的专属数据                 │                                   │
     │<────────────────────────────────────────│                                   │
     │                                         │                                   │
```

### 2.2 优势

- **前端无需登录逻辑**：首次访问自动创建用户档案
- **后端无需鉴权开销**：不验证 Token 签名
- **数据严格隔离**：所有操作都基于 user_id 进行隔离
- **保留扩展性**：后续可平滑接入 Token 鉴权

---

## 3. 文件管理接口

### 3.1 上传文件

**请求**
```http
POST /api/upload
X-User-Id: user_001
X-User_Name: user_001
Content-Type: multipart/form-data

file: <文件>
```

**支持的文件类型**
- `.log` - 日志文件
- `.txt` - 文本文件
- `.zip` - ZIP压缩包（自动解压到用户目录）
- `.pcap` - 网络抓包文件（需系统安装 `tshark`）

**文件大小限制**
- 单个文件最大：500 MB
- ZIP压缩包解压后最大：1 GB

**文件数量限制**
> 系统自动管理存储空间，超出限制时自动清理旧文件：
- 每个用户最多保留 **100 个上传文件**（超出后自动删除最旧的文件）
- 系统在文件上传成功后自动触发清理逻辑

**成功响应**
```json
{
    "code": 0,
    "message": "上传成功",
    "data": {
        "success": true,
        "file_path": "/users/user_001/uploads/error.log",
        "file_name": "error.log",
        "file_size": "10.5 KB",
        "extracted_files": [],
        "upload_time": "2026-06-01T10:00:00"
    }
}
```

**错误响应**
```json
{
    "code": 101,
    "message": "不支持的文件类型: test.exe\n支持的类型: .log, .txt, .zip, .pcap",
    "data": null
}
```

### 3.2 服务器路径浏览（单一接口）

**请求**
```http
POST /api/list-dir
X-User-Id: user_001
X-User_Name: user_001
Content-Type: application/json

{
    "path": "/var/log/nginx",
    "recursive": false,
    "file_patterns": ["*.log", "*.txt"],
    "validate_only": true
}
```

**参数说明**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| path | string | 是 | - | 文件或目录路径 |
| recursive | bool | 否 | false | 是否递归读取子目录 |
| file_patterns | array | 否 | ["*.log"] | 文件匹配模式列表 |
| validate_only | bool | 否 | false | 是否仅验证路径（不返回完整文件列表） |

**功能模式**

| 参数组合 | 功能 |
|---------|------|
| `validate_only: true` | 路径验证模式 - 验证路径有效性和权限 |
| `validate_only: false` | 目录浏览模式 - 返回目录内容列表 |
| `recursive: true` | 递归读取子目录 |
| `file_patterns: ["*.log"]` | 按通配符匹配文件 |

**成功响应 - 验证模式**
```json
{
    "code": 0,
    "message": "路径验证成功",
    "data": {
        "path": "/var/log/nginx",
        "is_file": false,
        "is_directory": true,
        "file_count": 5,
        "files": [
            {
                "name": "error.log",
                "path": "/var/log/nginx/error.log",
                "size": 1048576,
                "size_str": "1.00 MB",
                "modified": "2024-01-01T12:00:00"
            }
        ]
    }
}
```

**成功响应 - 浏览模式**
```json
{
    "code": 0,
    "message": "获取成功",
    "data": {
        "current_path": "/var/log/nginx",
        "parent_path": "/var/log",
        "files": [
            {
                "name": "error.log",
                "path": "/var/log/nginx/error.log",
                "size": 1048576,
                "size_str": "1.00 MB",
                "type": "file"
            },
            {
                "name": "access/",
                "path": "/var/log/nginx/access",
                "size": 0,
                "size_str": "-",
                "type": "directory"
            }
        ]
    }
}
```

**安全特性**
- **路径遍历攻击防护**：解析绝对路径，防止 `../` 攻击
- **白名单目录限制**：只允许访问 `/var/log`, `/opt/logs`, `/tmp`, `/home`（可配置）
- **自动权限检查**：验证系统读取权限
- **递归深度控制**：避免在大型目录上过度递归

**使用模式说明**

| 模式 | 参数配置 | 适用场景 |
|------|---------|---------|
| **验证模式** | `validate_only: true` | 验证路径有效性和权限 |
| **浏览模式** | `validate_only: false` | 浏览目录内容 |
| **递归模式** | `recursive: true` | 读取子目录中的文件 |
| **精确匹配** | `file_patterns: ["*.log"]` | 按通配符过滤文件 |

**错误响应**

| HTTP 状态码 | 错误码 | 错误场景 | 响应示例 |
|------------|--------|---------|---------|
| 403 | 400 | 路径不在白名单 | `{"code": 400, "message": "路径 /etc 不在允许访问的目录范围内。允许的目录：/var/log, /opt/logs, /tmp, /home"}` |
| 404 | 401 | 路径不存在 | `{"code": 401, "message": "路径不存在"}` |
| 403 | 402 | 无读取权限 | `{"code": 402, "message": "没有读取路径 /var/log/secure 的权限"}` |
| 500 | 5 | 服务器错误 | `{"code": 5, "message": "服务器内部错误"}` |

**最佳实践**

1. **先验证后处理**：使用 `validate_only: true` 先验证路径有效性
2. **限制递归深度**：大目录建议关闭递归选项
3. **精确文件匹配**：使用 `file_patterns` 减少返回数据量
4. **权限检查**：确保应用进程有读取目标路径的权限

### 3.3 文件下载

**请求**
```http
GET /api/download/{file_path}
X-User-Id: user_001
X-User_Name: user_001
```

**路径参数**

| 参数 | 类型 | 说明 |
|------|------|------|
| file_path | string | 文件路径（URL编码） |

**成功响应**
- 返回文件流，Content-Type 根据文件类型自动设置
- Content-Disposition: attachment; filename="xxx"

**错误响应**
```json
{
    "code": 4,
    "message": "文件不存在或无权访问",
    "data": null
}
```

---

## 4. 日志处理接口

### 4.1 开始处理日志文件（统一接口）

统一的日志处理接口，支持从上传文件或服务器路径读取日志进行分析。通过 `source` 参数区分文件来源。

**请求**
```http
POST /api/process
X-User-Id: user_001
X-User_Name: user_001
Content-Type: application/json

{
    "file_path": "/path/to/log/file.log",
    "source": "upload",
    "chunk_size": 50000,
    "force_restart": false,
    "use_llm": true,
    "recursive": false,
    "max_file_size": 104857600,
    "file_patterns": ["*.log"],
    "selected_files": []
}
```

**参数说明**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| file_path | string | 是 | - | 文件或目录路径 |
| source | string | 否 | "upload" | 文件来源：`upload`（上传文件）或 `server`（服务器路径文件） |
| chunk_size | int | 否 | 50000 | 处理块大小（行数） |
| force_restart | bool | 否 | false | 是否强制重启已存在的任务 |
| use_llm | bool | 否 | true | 是否使用LLM分析（false则使用规则引擎） |
| recursive | bool | 否 | false | 是否递归读取子目录（仅source="server"时有效） |
| max_file_size | int | 否 | 104857600 | 最大文件大小（字节），默认100MB（仅source="server"时有效） |
| file_patterns | array | 否 | null | 文件匹配模式（仅source="server"时有效） |
| selected_files | array | 否 | [] | 用户选中的文件路径列表（仅source="server"时有效） |

**source 参数说明**

| 值 | 说明 | 安全验证 | 支持功能 |
|----|------|---------|---------|
| `upload` | 上传文件模式，直接处理指定路径 | 无需 | 仅支持单文件处理 |
| `server` | 服务器路径模式，从服务器读取文件 | 需要（白名单目录） | 支持目录扫描、递归读取、文件选择 |

**两种模式的对比**

| 对比维度 | `source: "upload"` | `source: "server"` |
|---------|-------------------|-------------------|
| **文件来源** | 用户上传到服务器的文件 | 服务器上已存在的文件 |
| **路径验证** | 简单验证文件是否存在 | 严格安全验证（白名单目录限制） |
| **目录扫描** | 不支持 | 支持 |
| **递归读取** | 不支持 | 支持 |
| **报告前缀** | `report_upload_` | `report_server_` |
| **日志前缀** | `web_upload_` | `web_server_` |

**使用示例**

**示例1：处理上传文件**
```http
POST /api/process
Content-Type: application/json

{
    "file_path": "/users/user_001/uploads/error.log",
    "source": "upload",
    "use_llm": true
}
```

**示例2：处理服务器选中文件（单选/多选）**
```http
POST /api/process
Content-Type: application/json

{
    "file_path": "/var/log",
    "source": "server",
    "selected_files": ["/var/log/nginx/error.log", "/var/log/nginx/access.log"],
    "use_llm": true
}
```

**成功响应**
```json
{
    "code": 0,
    "message": "任务已创建，正在处理 1 个文件",
    "data": {
        "task_id": "user_001_20260601_100000_123456",
        "status": "pending",
        "total_files": 1
    }
}
```

**错误响应**
```json
{
    "code": 1,
    "message": "文件不存在",
    "data": null
}
```

**报告和日志文件命名规则**

根据 `source` 参数值，报告和日志文件会自动添加相应前缀：

| 文件类型 | source=upload | source=server |
|---------|--------------|--------------|
| **报告文件** | `report_upload_文件名_时间戳.pdf` | `report_server_文件名_时间戳.pdf` |
| **日志文件** | `web_upload_时间戳_文件名.log` | `web_server_时间戳_文件名.log` |

---

## 5. 任务管理接口

### 5.1 获取任务状态

**请求**
```http
GET /api/task/{task_id}
X-User-Id: user_001
X-User_Name: user_001
```

**路径参数**

| 参数 | 类型 | 说明 |
|------|------|------|
| task_id | string | 任务ID |

**成功响应**
```json
{
    "code": 0,
    "message": "获取成功",
    "data": {
        "task_id": "user_001_20260601_100000_123456",
        "status": "processing",
        "progress": 50.0,
        "message": "正在分析日志...",
        "current_file": "error.log",
        "file_count": 1,
        "processed_files": 0,
        "start_time": "2026-06-01T10:00:00",
        "reports": null,
        "error": null
    }
}
```

**任务状态说明**

| 状态 | 说明 |
|------|------|
| pending | 任务已创建，等待开始 |
| processing | 正在处理 |
| completed | 处理完成 |
| failed | 处理失败 |
| cancelled | 任务已被取消 |

**错误响应**
```json
{
    "code": 200,
    "message": "任务不存在",
    "data": null
}
```

### 5.2 取消任务

**请求**
```http
POST /api/task/{task_id}/cancel
X-User-Id: user_001
X-User_Name: user_001
```

**路径参数**

| 参数 | 类型 | 说明 |
|------|------|------|
| task_id | string | 任务ID |

**成功响应**
```json
{
    "code": 0,
    "message": "任务已成功取消",
    "data": {
        "task_id": "user_001_20260601_100000_123456",
        "status": "cancelled"
    }
}
```

**错误响应**
```json
{
    "code": 1,
    "message": "无权取消此任务",
    "data": null
}
```

---

## 6. 流式输出接口

### 6.1 流式分析结果（SSE）

通过 Server-Sent Events (SSE) 实时接收日志分析过程中的流式输出内容。该接口用于在分析过程中实时展示LLM返回的分析结果。

**请求**
```http
GET /api/stream/{task_id}?user_id=user_001
```

**路径参数**

| 参数 | 类型 | 说明 |
|------|------|------|
| task_id | string | 任务ID |

**查询参数**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| user_id | string | 是 | - | 用户ID，用于身份验证 |

**成功响应**

返回 `text/event-stream` 格式的SSE流，包含以下事件类型：

| 事件类型 | 说明 | 数据格式 |
|----------|------|---------|
| `content` | 流式内容片段 | JSON对象，包含timestamp、content等字段 |
| `progress` | 分析进度更新 | JSON对象，包含进度百分比 |
| `report_ready` | 报告生成完成 | JSON对象，包含报告信息 |
| `error` | 错误信息 | 错误描述文本 |

**content 事件示例**
```
event: content
data: {"timestamp": "2026-07-07T10:30:00.123456", "content": "## 日志分析报告\n\n### 1. 概览\n\n本次分析共处理了 10000 条日志记录...", "file_index": 0, "chunk_index": 0}
```

**progress 事件示例**
```
event: progress
data: {"progress": 50.0, "message": "正在分析第 3/5 块日志"}
```

**report_ready 事件示例**
```
event: report_ready
data: {"task_id": "user_001_20260707_103000_123456", "status": "completed", "reports": ["/users/user_001/reports/report_error.log_20260707_103000.md", "/users/user_001/reports/report_error.log_20260707_103000.html"], "message": "分析完成"}
```

**error 事件示例**
```
event: error
data: {"error": "LLM调用超时", "task_id": "user_001_20260707_103000_123456"}
```

**数据字段说明**

| 字段 | 类型 | 说明 |
|------|------|------|
| timestamp | string | 内容接收时间（ISO格式） |
| content | string | LLM返回的Markdown格式内容片段 |
| file_index | int | 当前处理的文件索引 |
| chunk_index | int | 当前处理的分块索引 |

**使用示例 - JavaScript**
```javascript
const eventSource = new EventSource(`/api/stream/${taskId}?user_id=${userId}`);

eventSource.addEventListener('content', (event) => {
    const data = JSON.parse(event.data);
    console.log('收到内容:', data.content);
    // 实时更新UI
});

eventSource.addEventListener('progress', (event) => {
    const data = JSON.parse(event.data);
    console.log('进度:', data.progress + '%');
});

eventSource.addEventListener('report_ready', (event) => {
    const data = JSON.parse(event.data);
    console.log('报告完成:', data.reports);
    eventSource.close();
});

eventSource.addEventListener('error', (event) => {
    console.error('流式连接错误');
    eventSource.close();
});
```

**使用示例 - Python**
```python
import requests
import json

def stream_results(task_id, user_id):
    url = f'http://localhost:8000/api/stream/{task_id}?user_id={user_id}'
    with requests.get(url, stream=True) as response:
        for line in response.iter_lines():
            if line:
                decoded = line.decode('utf-8')
                if decoded.startswith('event: '):
                    event_type = decoded.split('event: ')[1].strip()
                elif decoded.startswith('data: '):
                    data = json.loads(decoded.split('data: ')[1])
                    if event_type == 'content':
                        print(f"[内容] {data['content'][:50]}...")
                    elif event_type == 'progress':
                        print(f"[进度] {data['progress']}%")
                    elif event_type == 'report_ready':
                        print(f"[完成] {data['message']}")
                        break
```

**注意事项**

1. **连接保持**：SSE连接会持续保持直到任务完成或出错
2. **重连机制**：浏览器EventSource默认支持自动重连，间隔约3秒
3. **内容格式**：LLM返回内容为Markdown格式，需前端渲染展示
4. **并发限制**：每个任务只能有一个流式连接
5. **超时处理**：建议前端设置5分钟超时，超时后重新连接

---

## 7. 报告接口

### 报告数量限制
> 系统自动管理存储空间，超出限制时自动清理旧文件：
- 每个用户最多保留 **50 个报告记录**（约 200 个文件，每个报告包含 md/html/pdf/docx 多种格式）
- 超出后自动删除最旧报告的所有文件
- 系统在报告生成完成后自动触发清理逻辑

### 7.1 获取报告列表

**请求**
```http
GET /api/reports
X-User-Id: user_001
X-User_Name: user_001
```

**成功响应**
```json
{
    "code": 0,
    "message": "获取成功",
    "data": {
        "reports": [
            {
                "name": "report_error.log_20260601_100000.md",
                "path": "/users/user_001/reports/report_error.log_20260601_100000.md",
                "size": 10240,
                "size_str": "10.0 KB",
                "modified": "2026-06-01T10:00:00",
                "type": "markdown",
                "source_file": "error.log"
            }
        ],
        "total": 10
    }
}
```

### 7.2 下载报告

**请求**
```http
GET /api/report/download/{report_name}
X-User-Id: user_001
X-User_Name: user_001
```

**路径参数**

| 参数 | 类型 | 说明 |
|------|------|------|
| report_name | string | 报告文件名 |

**成功响应**
- 返回文件流，Content-Type 根据文件类型自动设置
- 支持格式：.md, .html, .pdf, .docx, .json

**错误响应**
```json
{
    "code": 4,
    "message": "报告不存在或无权访问",
    "data": null
}
```

### 7.3 删除报告

**请求**
```http
DELETE /api/report/{report_name}
X-User-Id: user_001
X-User_Name: user_001
```

**路径参数**

| 参数 | 类型 | 说明 |
|------|------|------|
| report_name | string | 报告文件名 |

**成功响应**
```json
{
    "code": 0,
    "message": "删除成功",
    "data": null
}
```

---

## 7. 历史报告 CRUD 接口

### 8.1 创建历史报告记录

**请求**
```http
POST /api/history/reports
X-User-Id: user_001
X-User_Name: user_001
Content-Type: application/json

{
    "file_name": "error.log",
    "report_path": "/path/to/report.pdf",
    "status": "completed",
    "error_count": 15,
    "warning_count": 30,
    "analysis_summary": "分析完成，共发现 15 个错误..."
}
```

**参数说明**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| file_name | string | 是 | 源文件名 |
| report_path | string | 是 | 报告文件路径 |
| status | string | 是 | 状态：completed/failed |
| error_count | int | 否 | 错误数量 |
| warning_count | int | 否 | 警告数量 |
| analysis_summary | string | 否 | 分析摘要 |

**成功响应**
```json
{
    "code": 0,
    "message": "创建成功",
    "data": {
        "id": 1,
        "user_id": "user_001",
        "file_name": "error.log",
        "report_path": "/path/to/report.pdf",
        "created_at": "2026-06-01T10:00:00"
    }
}
```

### 8.2 获取历史报告列表

**请求**
```http
GET /api/history/reports?page=1&page_size=20
X-User-Id: user_001
X-User_Name: user_001
```

**查询参数**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| page | int | 否 | 1 | 页码 |
| page_size | int | 否 | 20 | 每页数量（最大100） |

**成功响应**
```json
{
    "code": 0,
    "message": "获取成功",
    "data": {
        "reports": [
            {
                "id": 1,
                "user_id": "user_001",
                "file_name": "error.log",
                "report_path": "/path/to/report.pdf",
                "created_at": "2026-06-01T10:00:00",
                "status": "completed",
                "error_count": 15,
                "warning_count": 30,
                "analysis_summary": "分析完成，共发现 15 个错误..."
            }
        ],
        "total": 100,
        "page": 1,
        "page_size": 20
    }
}
```

### 8.3 获取单个报告详情

**请求**
```http
GET /api/history/reports/{report_id}
X-User-Id: user_001
X-User_Name: user_001
```

**路径参数**

| 参数 | 类型 | 说明 |
|------|------|------|
| report_id | int | 报告记录ID |

**成功响应**
```json
{
    "code": 0,
    "message": "获取成功",
    "data": {
        "id": 1,
        "user_id": "user_001",
        "file_name": "error.log",
        "report_path": "/path/to/report.pdf",
        "created_at": "2026-06-01T10:00:00",
        "updated_at": "2026-06-01T10:00:00",
        "status": "completed",
        "error_count": 15,
        "warning_count": 30,
        "analysis_summary": "分析完成，共发现 15 个错误..."
    }
}
```

### 8.4 更新报告记录

**请求**
```http
PUT /api/history/reports/{report_id}
X-User-Id: user_001
X-User_Name: user_001
Content-Type: application/json

{
    "status": "completed",
    "error_count": 20,
    "analysis_summary": "更新后的摘要..."
}
```

**参数说明**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| status | string | 否 | 状态 |
| error_count | int | 否 | 错误数量 |
| warning_count | int | 否 | 警告数量 |
| analysis_summary | string | 否 | 分析摘要 |

**成功响应**
```json
{
    "code": 0,
    "message": "更新成功",
    "data": {
        "id": 1,
        "user_id": "user_001",
        "updated_at": "2026-06-01T10:30:00"
    }
}
```

### 8.5 搜索历史报告

**请求**
```http
GET /api/history/reports/search?keyword=error&start_date=2026-06-01&end_date=2026-06-30&page=1&page_size=20
X-User-Id: user_001
X-User_Name: user_001
```

**查询参数**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| keyword | string | 否 | 搜索关键词（匹配文件名、摘要） |
| start_date | string | 否 | 开始日期（YYYY-MM-DD） |
| end_date | string | 否 | 结束日期（YYYY-MM-DD） |
| page | int | 否 | 页码 |
| page_size | int | 否 | 每页数量 |

**成功响应**
```json
{
    "code": 0,
    "message": "获取成功",
    "data": {
        "reports": [...],
        "total": 5,
        "page": 1,
        "page_size": 20
    }
}
```

### 8.6 删除历史记录

**请求**
```http
DELETE /api/history/reports/{report_id}
X-User-Id: user_001
X-User_Name: user_001
```

**路径参数**

| 参数 | 类型 | 说明 |
|------|------|------|
| report_id | int | 报告记录ID |

**成功响应**
```json
{
    "code": 0,
    "message": "删除成功",
    "data": null
}
```

---

## 8. 数据备份接口

### 9.1 创建备份

**请求**
```http
POST /api/backup/create
X-User-Id: user_001
X-User_Name: user_001
Content-Type: application/json

{
    "include_reports": true,
    "include_checkpoints": false,
    "include_actions": true
}
```

**参数说明**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| include_reports | bool | 否 | true | 是否包含报告文件 |
| include_checkpoints | bool | 否 | false | 是否包含检查点数据 |
| include_actions | bool | 否 | true | 是否包含操作记录 |

**成功响应**
```json
{
    "code": 0,
    "message": "备份创建成功",
    "data": {
        "backup_path": "/data/backups/user_001_20260601_100000.zip",
        "file_count": 15,
        "total_size": 10485760,
        "total_size_str": "10.0 MB",
        "backup_time": "2026-06-01T10:00:00"
    }
}
```

### 9.2 导出用户数据

**请求**
```http
POST /api/backup/export
X-User-Id: user_001
X-User_Name: user_001
Content-Type: application/json

{
    "include_reports": true,
    "include_checkpoints": false
}
```

**参数说明**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| include_reports | bool | 否 | true | 是否包含报告文件 |
| include_checkpoints | bool | 否 | false | 是否包含检查点数据 |

**成功响应**
```json
{
    "code": 0,
    "message": "导出成功",
    "data": {
        "backup_path": "/path/to/backup.zip",
        "file_count": 15,
        "total_size": 10485760,
        "total_size_str": "10.0 MB"
    }
}
```

### 9.3 导入用户数据

**请求**
```http
POST /api/backup/import
X-User-Id: user_001
X-User_Name: user_001
Content-Type: multipart/form-data

file: <backup.zip>
```

**成功响应**
```json
{
    "code": 0,
    "message": "导入成功",
    "data": {
        "imported_files": 15,
        "imported_reports": 10,
        "imported_checkpoints": 5,
        "import_time": "2026-06-01T10:00:00"
    }
}
```

---

## 9. 用户操作历史记录接口

### 10.1 创建操作记录

**请求**
```http
POST /api/history/actions
X-User-Id: user_001
X-User_Name: user_001
Content-Type: application/json

{
    "action_type": "upload",
    "action_desc": "上传文件 error.log",
    "details": {
        "file_name": "error.log",
        "file_size": 10240
    }
}
```

**参数说明**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| action_type | string | 是 | 操作类型：upload/process/download/delete/backup/import |
| action_desc | string | 是 | 操作描述 |
| details | object | 否 | 详细信息 |

**成功响应**
```json
{
    "code": 0,
    "message": "记录成功",
    "data": {
        "id": 1,
        "user_id": "user_001",
        "action_type": "upload",
        "created_at": "2026-06-01T10:00:00"
    }
}
```

### 10.2 获取操作记录列表

**请求**
```http
GET /api/history/actions?page=1&page_size=20&action_type=upload&start_date=2026-06-01
X-User-Id: user_001
X-User_Name: user_001
```

**查询参数**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| page | int | 否 | 1 | 页码 |
| page_size | int | 否 | 20 | 每页数量 |
| action_type | string | 否 | - | 操作类型筛选 |
| start_date | string | 否 | - | 开始日期 |
| end_date | string | 否 | - | 结束日期 |

**成功响应**
```json
{
    "code": 0,
    "message": "获取成功",
    "data": {
        "actions": [
            {
                "id": 1,
                "user_id": "user_001",
                "action_type": "upload",
                "action_desc": "上传文件 error.log",
                "details": {
                    "file_name": "error.log",
                    "file_size": 10240
                },
                "created_at": "2026-06-01T10:00:00"
            }
        ],
        "total": 100,
        "page": 1,
        "page_size": 20
    }
}
```

### 10.3 获取操作类型列表

**请求**
```http
GET /api/history/actions/types
X-User-Id: user_001
X-User_Name: user_001
```

**成功响应**
```json
{
    "code": 0,
    "message": "获取成功",
    "data": {
        "types": [
            {"type": "upload", "name": "文件上传"},
            {"type": "process", "name": "日志处理"},
            {"type": "download", "name": "文件下载"},
            {"type": "delete", "name": "删除操作"},
            {"type": "backup", "name": "数据备份"},
            {"type": "import", "name": "数据导入"}
        ]
    }
}
```

### 10.4 获取操作统计

**请求**
```http
GET /api/history/actions/count?start_date=2026-06-01&end_date=2026-06-30
X-User-Id: user_001
X-User_Name: user_001
```

**查询参数**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| start_date | string | 否 | 开始日期 |
| end_date | string | 否 | 结束日期 |

**成功响应**
```json
{
    "code": 0,
    "message": "获取成功",
    "data": {
        "by_type": {
            "upload": 50,
            "process": 45,
            "download": 30,
            "delete": 5,
            "backup": 10,
            "import": 5
        },
        "by_user": {
            "user_001": 80,
            "user_002": 65
        },
        "total": 145,
        "period": "2026-06-01 ~ 2026-06-30"
    }
}
```

### 10.5 获取单个操作记录

**请求**
```http
GET /api/history/actions/{action_id}
X-User-Id: user_001
X-User_Name: user_001
```

**路径参数**

| 参数 | 类型 | 说明 |
|------|------|------|
| action_id | int | 操作记录ID |

**成功响应**
```json
{
    "code": 0,
    "message": "获取成功",
    "data": {
        "id": 1,
        "user_id": "user_001",
        "action_type": "upload",
        "action_desc": "上传文件 error.log",
        "details": {...},
        "created_at": "2026-06-01T10:00:00"
    }
}
```

### 10.6 删除操作记录

**请求**
```http
DELETE /api/history/actions/{action_id}
X-User-Id: user_001
X-User_Name: user_001
```

**路径参数**

| 参数 | 类型 | 说明 |
|------|------|------|
| action_id | int | 操作记录ID |

**成功响应**
```json
{
    "code": 0,
    "message": "删除成功",
    "data": null
}
```

### 10.7 清理操作记录

**请求**
```http
DELETE /api/history/actions/cleanup
X-User-Id: user_001
X-User_Name: user_001
Content-Type: application/json

{
    "before_date": "2026-01-01",
    "keep_days": 90
}
```

**参数说明**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| before_date | string | 否 | - | 删除指定日期之前的记录（与 keep_days 二选一） |
| keep_days | int | 否 | 90 | 保留最近N天的记录 |

**成功响应**
```json
{
    "code": 0,
    "message": "清理成功",
    "data": {
        "deleted_count": 150,
        "remaining_count": 50
    }
}
```

---

## 10. 系统接口

### 11.1 健康检查

**请求**
```http
GET /api/health
```

**成功响应**
```json
{
    "code": 0,
    "message": "OK",
    "data": {
        "status": "healthy",
        "timestamp": "2026-06-01T10:00:00",
        "version": "2.5.1",
        "uptime": "12:30:00",
        "memory_usage": "150 MB",
        "cpu_usage": "15%"
    }
}
```

### 11.2 获取系统配置

**请求**
```http
GET /api/system/config
X-User-Id: user_001
X-User_Name: user_001
```

**成功响应**
```json
{
    "code": 0,
    "message": "获取成功",
    "data": {
        "max_file_size_mb": 500,
        "max_files_per_request": 10,
        "supported_formats": ["pdf", "word", "md", "html", "json"],
        "allowed_directories": ["/var/log", "/opt/logs", "/tmp", "/home"],
        "default_chunk_size": 50000,
        "parallel_workers": 4
    }
}
```

### 11.3 系统初始化

**请求**
```http
POST /api/initialize
Content-Type: application/json

{
    "reset": false,
    "create_default_user": true
}
```

**参数说明**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| reset | bool | 否 | false | 是否重置所有数据（谨慎使用） |
| create_default_user | bool | 否 | true | 是否创建默认用户 |

**成功响应**
```json
{
    "code": 0,
    "message": "初始化成功",
    "data": {
        "initialized": true,
        "created_at": "2026-06-01T10:00:00",
        "default_user_created": true
    }
}
```

---

## 11. 错误码定义

| 错误码 | HTTP 状态码 | 说明 | 解决方案 |
|--------|------------|------|---------|
| 0 | 200 | 成功 | - |
| 1 | 400 | 请求参数错误 | 检查请求参数是否完整、格式是否正确 |
| 2 | 401 | 未授权 | 确保请求头中包含 X-User-Id |
| 3 | 403 | 权限不足 | 检查用户是否有权限访问该资源 |
| 4 | 404 | 资源不存在 | 确认资源ID或路径是否正确 |
| 5 | 500 | 服务器内部错误 | 查看服务器日志，联系管理员 |
| 100 | 400 | 文件上传失败 | 检查网络连接和文件完整性 |
| 101 | 400 | 文件类型不支持 | 仅支持 .log, .txt, .zip, .pcap |
| 102 | 400 | 文件大小超限 | 单个文件最大500MB，压缩包解压后最大1GB |
| 200 | 404 | 任务不存在 | 确认task_id是否正确 |
| 201 | 409 | 任务已存在 | 使用force_restart参数或等待现有任务完成 |
| 300 | 500 | 报告生成失败 | 检查源文件是否有效，查看服务器日志 |
| 400 | 403 | 路径不在白名单范围内 | 确认路径是否在允许的目录列表中 |
| 401 | 404 | 路径不存在 | 确认路径是否正确 |
| 402 | 403 | 没有读取路径权限 | 联系管理员配置权限或选择其他路径 |

---

## 12. 数据隔离与存储方案

### 12.1 存储结构

```
users/
├── {user_id}/
│   ├── uploads/           # 上传的文件
│   ├── reports/           # 生成的报告
│   ├── checkpoints/       # 断点续传检查点
│   └── data/              # 用户数据
```

### 12.2 隔离机制

- **目录隔离**：每个用户拥有独立的目录
- **文件名隔离**：文件名包含 user_id 前缀
- **数据库隔离**：所有查询都带 user_id 条件

### 12.3 安全措施

- 文件权限：仅应用进程可读写
- 敏感数据：不存储明文密码或密钥
- 日志审计：记录所有操作日志

---

## 13. 接口调用示例

### 13.1 使用 cURL 调用

**上传文件**
```bash
curl -X POST http://localhost:8000/api/upload \
  -H "X-User-Id: user_001" \
  -H "X-User_Name: user_001" \
  -F "file=@error.log"
```

**处理日志文件**
```bash
curl -X POST http://localhost:8000/api/process \
  -H "X-User-Id: user_001" \
  -H "X-User_Name: user_001" \
  -H "Content-Type: application/json" \
  -d '{"file_path": "/users/user_001/uploads/error.log", "use_llm": false}'
```

**获取任务状态**
```bash
curl -X GET http://localhost:8000/api/task/user_001_20260601_100000_123456 \
  -H "X-User-Id: user_001" \
  -H "X-User_Name: user_001"
```

**获取报告列表**
```bash
curl -X GET http://localhost:8000/api/reports \
  -H "X-User-Id: user_001" \
  -H "X-User_Name: user_001"
```

### 13.2 使用 JavaScript 调用

```javascript
// 配置基础URL
const BASE_URL = 'http://localhost:8000';

// 请求封装
async function apiRequest(endpoint, method = 'GET', data = null, headers = {}) {
    const url = `${BASE_URL}${endpoint}`;
    
    const defaultHeaders = {
        'X-User-Id': 'user_001',
        'X-User_Name': 'user_001',
        'Content-Type': 'application/json'
    };
    
    const options = {
        method,
        headers: { ...defaultHeaders, ...headers }
    };
    
    if (data) {
        options.body = JSON.stringify(data);
    }
    
    const response = await fetch(url, options);
    return response.json();
}

// 示例：上传文件
async function uploadFile(file) {
    const formData = new FormData();
    formData.append('file', file);
    
    const response = await fetch(`${BASE_URL}/api/upload`, {
        method: 'POST',
        headers: { 'X-User-Id': 'user_001', 'X-User_Name': 'user_001' },
        body: formData
    });
    
    return response.json();
}

// 示例：处理日志
async function processLog(filePath) {
    return apiRequest('/api/process', 'POST', {
        file_path: filePath,
        use_llm: false
    });
}

// 示例：轮询任务状态
async function pollTask(taskId) {
    let status;
    do {
        const response = await apiRequest(`/api/task/${taskId}`);
        status = response.data.status;
        console.log(`任务状态: ${status}, 进度: ${response.data.progress}%`);
        
        if (status === 'completed') {
            console.log('任务完成！报告:', response.data.reports);
            break;
        }
        
        if (status === 'failed') {
            console.error('任务失败:', response.data.error);
            break;
        }
        
        // 等待1秒后重试
        await new Promise(resolve => setTimeout(resolve, 1000));
    } while (status === 'pending' || status === 'processing');
}
```

### 13.3 使用 Python 调用

```python
import requests

BASE_URL = 'http://localhost:8000'
HEADERS = {'X-User-Id': 'user_001', 'X-User_Name': 'user_001'}

# 上传文件
def upload_file(file_path):
    with open(file_path, 'rb') as f:
        response = requests.post(
            f'{BASE_URL}/api/upload',
            headers={'X-User-Id': 'user_001', 'X-User_Name': 'user_001'},
            files={'file': f}
        )
    return response.json()

# 处理日志
def process_log(file_path, use_llm=True):
    response = requests.post(
        f'{BASE_URL}/api/process',
        headers={**HEADERS, 'Content-Type': 'application/json'},
        json={'file_path': file_path, 'use_llm': use_llm}
    )
    return response.json()

# 获取任务状态
def get_task_status(task_id):
    response = requests.get(
        f'{BASE_URL}/api/task/{task_id}',
        headers=HEADERS
    )
    return response.json()

# 轮询任务
def poll_task(task_id):
    import time
    while True:
        result = get_task_status(task_id)
        status = result['data']['status']
        print(f"任务状态: {status}, 进度: {result['data']['progress']}%")
        
        if status == 'completed':
            print('任务完成！报告:', result['data']['reports'])
            break
        elif status == 'failed':
            print('任务失败:', result['data']['error'])
            break
            
        time.sleep(1)

# 使用示例
if __name__ == '__main__':
    # 上传文件
    upload_result = upload_file('error.log')
    print('上传结果:', upload_result)
    
    # 处理文件
    process_result = process_log(upload_result['data']['file_path'], use_llm=False)
    task_id = process_result['data']['task_id']
    print('任务ID:', task_id)
    
    # 轮询任务状态
    poll_task(task_id)
```

---

## 14. 版本变更记录

### v2.7.1 (2026-07-08)

#### 修复内容

| 问题 | 修复描述 | 影响模块 |
|------|---------|---------|
| 流式输出截断 | 移除 `stream_content` 数组长度限制，确保完整输出所有流式内容 | web/app.py |
| Markdown表格转换（后端） | 优化 `markdown_to_html` 函数，添加 `tables`、`nl2br`、`fenced_code`、`sane_lists`、`toc`、`smarty` 等扩展 | report/generator.py |
| Markdown表格转换（前端-流式输出） | 优化前端 `markdownToHtml` 函数，添加完整的表格转换逻辑和内联样式 | web/static/index.html |
| Markdown表格转换（前端-报告预览） | 修复历史报告预览中 `markdownToHtml` 函数缺少表格转换的问题 | web/static/index.html |
| HTML报告表格样式 | 添加专门的表格CSS样式（`.summary-text table`），设置边框、padding、背景色、hover效果等 | report/generator.py |
| 总体摘要错误 | 修改 `_generate_summary` 方法，提取Markdown内容第一段作为摘要（限制200字符），并在HTML模板中应用Markdown转换 | report/generator.py |
| 流式输出Markdown渲染 | 前端 `markdownToHtml` 函数添加完整的Markdown元素支持（标题、粗体、斜体、列表、代码块、表格、引用、链接、分割线） | web/static/index.html |
| 各section数据缺失 | 当没有JSON解析数据但有 `raw_content` 时，提示用户查看AI分析报告部分 | report/generator.py |

#### 接口变更

| 接口 | 变更类型 | 说明 |
|------|---------|------|
| `/api/stream/{task_id}` | 优化 | 移除流式内容长度限制，支持完整输出 |

#### 内容格式变更

| 格式 | 变更描述 |
|------|---------|
| LLM输出 | 从JSON格式改为Markdown格式 |
| 报告内容 | 支持Markdown表格、代码块、引用等格式 |
| 流式输出 | 返回Markdown格式内容，前端实时渲染 |
| 表格样式 | 统一表格样式，采用苹果风格设计（圆角、阴影、悬停高亮） |
| 前端渲染 | 统一流式输出和报告预览的Markdown渲染效果 |

### v2.7.0 (2026-07-07)

#### 新增功能

| 功能 | 说明 |
|------|------|
| 流式输出 | 新增 `GET /api/stream/{task_id}` SSE端点，实时接收分析结果 |
| Markdown格式支持 | LLM输出改为Markdown格式，报告内容更加丰富 |
| 前端实时渲染 | 添加 `marked.js` 实现ChatGPT风格的实时Markdown渲染 |

#### 接口变更

| 接口 | 变更类型 | 说明 |
|------|---------|------|
| `/api/stream/{task_id}` | 新增 | SSE流式输出接口 |

---

## 15. 常见问题

### Q1: 流式输出不显示内容？

**A:** 检查以下几点：
1. 确认任务正在处理中（状态为 `processing`）
2. 确认使用LLM模式（`use_llm=true`），规则模式不支持流式输出
3. 检查浏览器Console是否有错误
4. 查看服务器日志 `logs/20260708/web_*.log`

### Q2: Markdown表格在报告中显示异常？

**A:** 系统已全面优化表格转换（v2.7.1）：
1. **后端报告生成**：Python端使用 `python-markdown` 库的 `tables` 扩展
2. **HTML报告样式**：添加专门的表格CSS样式（`.summary-text table`），包括圆角、阴影、悬停高亮等苹果风格设计
3. **前端流式输出**：`markdownToHtml` 函数支持完整的表格转换，带内联样式
4. **前端报告预览**：修复历史报告预览中的表格转换问题
5. **支持的表格语法**：标准Markdown表格，包括表头、分隔线和数据行

### Q3: 报告中的总体摘要显示不正确？

**A:** v2.7.1已修复此问题：
1. 从Markdown内容中提取第一段作为摘要
2. 限制摘要长度为200字符
3. 在HTML模板中对摘要应用Markdown转换

### Q4: 流式输出和报告预览的Markdown渲染效果不一致？

**A:** v2.7.1已统一前端Markdown渲染效果：
1. 流式输出和报告预览使用相同的 `markdownToHtml` 函数逻辑
2. 支持完整的Markdown元素：标题、粗体、斜体、列表、代码块、表格、引用、链接、分割线
3. 所有元素采用统一的苹果风格设计，与整体UI保持一致