# 多日志文件合并分析方案

> 版本: v2.7.2 | 最后更新: 2026-07-10

---

## 1. 需求分析

### 1.1 业务背景

系统支持上传单个日志文件或包含多个日志文件的压缩包，采用优化后的分析策略：

| 场景 | 分析方式 | LLM调用次数 | 报告输出 |
|------|----------|-------------|----------|
| 单个非压缩包文件 | 独立分析 | 1次（直接调用） | 1份独立报告 |
| 压缩包（多文件） | 合并分析 | 1次（综合调用） | 1份综合报告 |
| 多个独立文件 | 合并分析 | 1次（综合调用） | 1份综合报告 |

### 1.2 核心优化目标

1. **减少LLM调用次数**：多个文件只调用一次LLM，降低成本和耗时
2. **综合分析质量**：基于所有文件的统计信息进行综合分析，提供更全面的诊断
3. **流式输出**：整个分析过程实时输出，提升用户体验
4. **向后兼容**：不影响现有单文件分析功能

---

## 2. 实际处理流程

### 2.1 合并分析模式（merged）流程

```
用户上传文件（压缩包或多个文件）
     │
     ▼
┌─────────────────────────────┐
│ 1. 文件上传/解压             │
│    - ZIP文件自动解压         │
│    - 返回压缩包整体信息       │
│    - 包含 contained_files    │
└─────────────────────────────┘
     │
     ▼
┌─────────────────────────────┐
│ 2. 文件解析阶段（skip_llm）  │
│    - 逐个文件解析            │
│    - 提取统计信息            │
│    - 提取样本数据            │
│    - ⚠️ 跳过单文件LLM调用     │
│    - 📡 实时流式输出统计摘要   │
└─────────────────────────────┘
     │
     ▼
┌─────────────────────────────┐
│ 3. LLM综合分析阶段           │
│    - 汇总所有文件统计数据     │
│    - 调用一次LLM综合分析      │
│    - 📡 实时流式输出分析结果   │
└─────────────────────────────┘
     │
     ▼
┌─────────────────────────────┐
│ 4. 报告生成                 │
│    - 生成一份综合报告         │
│    - 提取"综合解决建议"章节   │
│    - 支持多种格式输出         │
└─────────────────────────────┘
```

### 2.2 独立分析模式（separate）流程

```
用户上传文件
     │
     ▼
┌─────────────────────────────┐
│ 1. 文件上传/解压             │
│    - ZIP文件解压展开         │
│    - 返回所有文件列表         │
└─────────────────────────────┘
     │
     ▼
┌─────────────────────────────┐
│ 2. 逐个文件分析             │
│    - 每个文件调用一次LLM      │
│    - 生成独立分析结果         │
│    - 📡 实时流式输出          │
└─────────────────────────────┘
     │
     ▼
┌─────────────────────────────┐
│ 3. 报告生成                 │
│    - 每个文件一份报告         │
│    - 生成综合报告（可选）      │
└─────────────────────────────┘
```

### 2.3 关键代码位置

| 文件 | 功能 | 关键方法 |
|------|------|----------|
| `web/app.py` | API接口 | `/api/upload`, `/api/process`, `/api/stream/{task_id}` |
| `processor/chunk_processor.py` | 日志处理 | `process_file_async()` - 支持skip_llm和content_callback |
| `processor/merged_processor.py` | 合并分析 | `synthesize_with_llm()` - 综合LLM分析，支持流式输出 |
| `report/generator.py` | 报告生成 | `_create_combined_suggestions_section()` - 提取LLM建议 |

---

## 3. 核心实现

### 3.1 文件解析阶段（skip_llm模式）

在 `chunk_processor.py` 的 `process_file_async` 方法中，当 `skip_llm=True` 时：

1. **统计信息收集**：
   - 按级别统计（ERROR、WARN、INFO）
   - 错误类型统计
   - 总行数、分块数、解析耗时

2. **流式输出**：
   ```python
   if content_callback:
       stream_content = f"## 🔍 文件解析完成: {os.path.basename(file_path)}\n\n"
       stream_content += f"- **总行数**: {total_lines:,}\n"
       stream_content += f"- **分块数**: {total_chunks_count}\n"
       stream_content += f"- **解析耗时**: {parse_time:.2f}秒\n\n"
       await content_callback(stream_content)
   ```

### 3.2 LLM综合分析阶段

在 `merged_processor.py` 的 `synthesize_with_llm` 方法中：

1. **统计数据汇总**：
   - 汇总所有文件的统计信息
   - 构建综合分析提示词

2. **流式调用**：
   ```python
   if content_callback:
       response = await llm_client.chat_streaming(
           messages=messages,
           temperature=0.3,
           max_tokens=4096,
           content_callback=content_callback
       )
   ```

### 3.3 综合解决建议提取

在 `report/generator.py` 的 `_create_combined_suggestions_section` 方法中：

1. **从LLM结果提取建议**：
   ```python
   if llm_synthesis:
       import re
       suggestions_match = re.search(
           r'##\s*五、?\s*处置建议[\s\S]*?(?=##\s*(六|七|八|九|十|附录|$))', 
           llm_synthesis
       )
       if suggestions_match:
           content = suggestions_match.group(0).strip()
   ```

2. **回退方案**：若未提取到，汇总各文件建议

### 3.4 API接口设计

#### 3.4.1 `/api/upload` 接口

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| file | UploadFile | - | 上传的文件 |
| analysis_mode | str | separate | separate（独立分析）或 merged（合并分析） |

**merged模式返回**：
```json
{
    "code": 0,
    "data": {
        "success": true,
        "file_name": "logs.zip",
        "is_archive": true,
        "analysis_mode": "merged",
        "contained_files": [
            {"name": "api.log", "size": "10MB"},
            {"name": "trace.log", "size": "5MB"}
        ]
    }
}
```

#### 3.4.2 `/api/process` 接口

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| files | List[UploadFile] | - | 上传的文件列表 |
| file_paths | List[str] | - | 文件路径列表 |
| source | str | upload | upload（上传文件）或 server（服务器路径） |
| analysis_mode | str | merged | 分析模式 |

#### 3.4.3 `/api/stream/{task_id}` 接口（SSE）

**统一流式接口**，输出以下事件类型：

| 事件类型 | 数据内容 |
|----------|----------|
| progress | 任务进度百分比和状态消息 |
| stream_content | 实时分析内容片段 |
| report_ready | 报告生成完成 |
| cancelled / failed | 任务取消或失败 |

---

## 4. 分析模式决策逻辑

```
是否为单个文件？
    │
    ├── 是 → 是否为压缩包？
    │       │
    │       ├── 是 → merged模式（解压后合并分析）
    │       │
    │       └── 否 → 独立分析（直接调用LLM）
    │
    └── 否 → merged模式（合并分析，只调用一次LLM）
```

**代码实现**（`web/app.py`）：
```python
is_single_file = len(all_files) == 1
is_archive_file = any(fp.lower().endswith('.zip') for fp in file_paths)
skip_llm_flag = (analysis_mode == "merged") and (not is_single_file or is_archive_file)
```

---

## 5. 流式输出流程

### 5.1 压缩包合并分析流式输出

```
文件1解析完成 → 统计摘要 → 文件2解析完成 → 统计摘要 → ...
    → 🤖 开始LLM综合分析 → LLM流式输出（逐字）→ 报告生成完成
```

### 5.2 单个文件独立分析流式输出

```
文件解析完成 → LLM分析结果（流式）→ 报告生成完成
```

---

## 6. 向后兼容性

| 场景 | 现有行为 | 新行为 |
|------|----------|--------|
| 单文件上传（非压缩包） | 生成一份报告 | 生成一份报告（不变），调用LLM |
| 单文件上传（压缩包） | 解压后逐个分析 | 合并分析，只生成一份综合报告 |
| 多文件上传（默认） | 每个文件一份报告 + 综合报告 | 合并分析，只生成一份综合报告 |
| API兼容性 | - | 新增参数为可选，默认行为不变 |

---

## 7. 性能优化

| 优化点 | 说明 |
|--------|------|
| LLM调用次数减少 | 多个文件从N次减少到1次 |
| 流式输出 | 实时显示进度，避免用户等待 |
| 统计信息预提取 | 只提取关键统计信息，减少LLM输入量 |
| 内存控制 | 使用mmap和分块处理，内存占用稳定 |

---

## 8. 风险评估

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| 单个文件跳过LLM | 单文件分析质量下降 | 检测单个非压缩包文件时强制调用LLM |
| 综合分析输入量大 | LLM响应变慢或token超限 | 只传递统计信息，不传递原始日志 |
| 流式输出卡顿 | 前端渲染压力大 | 使用增量解析和UI更新节流 |