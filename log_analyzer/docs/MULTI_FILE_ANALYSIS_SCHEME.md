# 多日志文件合并分析方案

## 1. 需求分析

### 1.1 业务背景

当前系统支持上传单个日志文件或包含多个日志文件的压缩包，但处理方式为：
- **单文件**：独立分析，生成独立报告
- **压缩包**：解压后逐个分析，每个文件生成独立报告，最后生成一个简单的综合报告

### 1.2 需求目标

用户上传包含多个日志文件的压缩包时（可能是不同类型的日志如 trace、prod、api 等）：

| 需求点 | 当前状态 | 期望状态 |
|--------|----------|----------|
| 分析方式 | 每个文件独立分析 | **合并一起分析** |
| 关联分析 | 无 | **如果日志间有相互联系，整合有用信息整体分析** |
| 报告输出 | 每个文件一份报告 + 一份综合报告 | **只输出一份综合日志报告**（包含多种格式） |

### 1.3 核心挑战

1. **日志类型识别**：如何识别不同类型的日志（trace、prod、api 等）
2. **关联分析**：如何发现并整合日志间的关联信息（如同一请求在不同日志中的记录）
3. **时间线对齐**：如何将不同日志文件中的事件按时间顺序整合
4. **根因分析**：如何从多源日志中定位根本原因
5. **向后兼容**：不影响现有单文件分析功能

---

## 2. 当前架构分析

### 2.1 现有处理流程

```
用户上传文件
     │
     ▼
┌─────────────────────────┐
│ 1. 文件上传/解压         │
│    - ZIP文件自动解压     │
│    - 提取所有日志文件     │
└─────────────────────────┘
     │
     ▼
┌─────────────────────────┐
│ 2. 逐个文件处理          │
│    - 循环遍历每个文件     │
│    - 独立调用 ChunkProcessor │
│    - 生成独立 ProcessingResult │
└─────────────────────────┘
     │
     ▼
┌─────────────────────────┐
│ 3. 生成报告             │
│    - 每个文件独立报告     │
│    - generate_combined_report │
│    - 简单合并统计数据     │
└─────────────────────────┘
```

### 2.2 关键代码位置

| 文件 | 功能 | 关键方法 |
|------|------|----------|
| `web/app.py` | 上传处理 | `extract_zip()`, `process_log_files()` |
| `processor/chunk_processor.py` | 日志处理 | `process_file_async()`, `ProcessingResult` |
| `report/generator.py` | 报告生成 | `generate_report()`, `generate_combined_report()` |

### 2.3 现有综合报告的局限性

当前 `generate_combined_report` 方法（[generator.py#L744](file:///Users/a666/Documents/trae_projects/log/log_analyzer/report/generator.py#L744)）仅做以下工作：

1. 合并统计数据（总行数、错误数、警告数）
2. 创建概览章节
3. 创建各文件摘要章节
4. 创建综合统计章节
5. 创建综合建议章节

**缺少**：
- 日志类型识别和分类
- 跨文件关联分析
- 时间线对齐
- 根因追踪

---

## 3. 改造方案

### 3.1 总体架构设计

```
用户上传文件（单个或ZIP压缩包）
     │
     ▼
┌─────────────────────────────┐
│ 1. 文件预处理               │
│    - ZIP解压                │
│    - 日志类型识别           │
│    - 文件分组               │
└─────────────────────────────┘
     │
     ▼
┌─────────────────────────────┐
│ 2. 并行分析                 │
│    - 每个文件独立分析        │
│    - 生成 ProcessingResult  │
│    - 保留原始日志片段        │
└─────────────────────────────┘
     │
     ▼
┌─────────────────────────────┐
│ 3. 关联分析层（新增）        │
│    - 请求ID追踪             │
│    - 时间线对齐             │
│    - 跨文件事件关联         │
│    - 根因传播分析           │
└─────────────────────────────┘
     │
     ▼
┌─────────────────────────────┐
│ 4. 报告生成                 │
│    - 生成综合报告           │
│    - 包含关联分析内容        │
│    - 支持多种格式输出        │
└─────────────────────────────┘
```

### 3.2 新增模块设计

#### 3.2.1 日志类型识别器 (`LogTypeClassifier`)

**职责**：根据文件名和内容识别日志类型

```python
class LogTypeClassifier:
    """日志类型分类器"""
    
    LOG_TYPES = {
        'trace': ['trace', 'jaeger', 'opentelemetry', 'span'],
        'api': ['api', 'rest', 'http', 'request', 'response'],
        'prod': ['prod', 'production', 'server', 'application'],
        'database': ['db', 'sql', 'mysql', 'postgres', 'mongodb'],
        'nginx': ['nginx', 'access', 'error.log'],
        'system': ['syslog', 'system', 'kernel', 'auth'],
        'unknown': []
    }
    
    @classmethod
    def classify(cls, file_path: str, sample_content: str = "") -> str:
        """根据文件名和内容识别日志类型"""
        file_name = Path(file_path).name.lower()
        
        for log_type, keywords in cls.LOG_TYPES.items():
            if log_type == 'unknown':
                continue
            if any(keyword in file_name for keyword in keywords):
                return log_type
        
        if sample_content:
            for log_type, keywords in cls.LOG_TYPES.items():
                if log_type == 'unknown':
                    continue
                if any(keyword in sample_content.lower() for keyword in keywords):
                    return log_type
        
        return 'unknown'
```

#### 3.2.2 关联分析器 (`CorrelationAnalyzer`)

**职责**：分析多个日志文件之间的关联关系

```python
class CorrelationAnalyzer:
    """多日志文件关联分析器"""
    
    def __init__(self, results: List[ProcessingResult]):
        self.results = results
        self.correlations = {}
    
    def analyze(self) -> Dict[str, Any]:
        """执行关联分析"""
        self._identify_request_ids()
        self._build_timeline()
        self._find_cross_file_events()
        self._analyze_root_cause_propagation()
        return self.correlations
    
    def _identify_request_ids(self):
        """识别跨文件的请求ID"""
        request_id_patterns = [
            r'(?:request_id|trace_id|span_id|correlation_id|transaction_id)\s*[:=]\s*([a-f0-9\-]+)',
            r'(?:X-Request-Id|X-Trace-Id)\s*[:=]\s*([a-f0-9\-]+)',
            r'([a-f0-9]{32})',  # UUID格式
            r'([a-f0-9]{16})',  # 短UUID格式
        ]
        
        request_ids = {}
        for result in self.results:
            file_name = Path(result.file_path).name
            request_ids[file_name] = set()
            
            for analysis in result.analysis_results:
                if analysis.raw_content:
                    for pattern in request_id_patterns:
                        matches = re.findall(pattern, analysis.raw_content, re.IGNORECASE)
                        for match in matches:
                            request_ids[file_name].add(match)
        
        self.correlations['request_ids'] = request_ids
    
    def _build_timeline(self):
        """构建跨文件的时间线"""
        timeline_events = []
        
        for result in self.results:
            file_name = Path(result.file_path).name
            log_type = result.metadata.get('log_type', 'unknown')
            
            for analysis in result.analysis_results:
                if analysis.timeline:
                    for timestamp, event in analysis.timeline.items():
                        timeline_events.append({
                            'timestamp': timestamp,
                            'file': file_name,
                            'log_type': log_type,
                            'event': event
                        })
        
        timeline_events.sort(key=lambda x: x['timestamp'])
        self.correlations['timeline'] = timeline_events
    
    def _find_cross_file_events(self):
        """发现跨文件的关联事件"""
        cross_file_events = []
        request_ids = self.correlations.get('request_ids', {})
        
        for file1, ids1 in request_ids.items():
            for file2, ids2 in request_ids.items():
                if file1 >= file2:
                    continue
                
                common_ids = ids1 & ids2
                if common_ids:
                    cross_file_events.append({
                        'files': [file1, file2],
                        'common_request_ids': list(common_ids)[:10],
                        'count': len(common_ids)
                    })
        
        self.correlations['cross_file_events'] = cross_file_events
    
    def _analyze_root_cause_propagation(self):
        """分析根因传播路径"""
        propagations = []
        
        timeline = self.correlations.get('timeline', [])
        
        for i, event in enumerate(timeline):
            if 'error' in event['event'].lower() or 'exception' in event['event'].lower():
                # 查找后续可能受影响的事件
                affected_events = []
                for j in range(i + 1, min(i + 20, len(timeline))):
                    next_event = timeline[j]
                    if next_event['file'] != event['file']:
                        affected_events.append(next_event)
                
                if affected_events:
                    propagations.append({
                        'source_event': event,
                        'affected_events': affected_events[:5],
                        'propagation_count': len(affected_events)
                    })
        
        self.correlations['root_cause_propagations'] = propagations
```

#### 3.2.3 合并处理器 (`MergedProcessor`)

**职责**：管理多文件合并分析流程

```python
class MergedProcessor:
    """多文件合并处理器"""
    
    def __init__(self, file_paths: List[str], chunk_size: int = 1000000):
        self.file_paths = file_paths
        self.chunk_size = chunk_size
        self.classifier = LogTypeClassifier()
    
    async def process_merged(self, progress_callback=None, content_callback=None) -> ProcessingResult:
        """执行合并分析"""
        # 1. 日志类型识别
        file_info = []
        for file_path in self.file_paths:
            log_type = self.classifier.classify(file_path)
            file_info.append({
                'path': file_path,
                'type': log_type,
                'name': Path(file_path).name
            })
        
        # 2. 并行分析每个文件
        tasks = []
        for file_info_item in file_info:
            processor = ChunkProcessor(
                parser=LogParser(),
                chunk_size=self.chunk_size
            )
            
            async def process_file(fp, ft):
                result = await processor.process_file_async(
                    file_path=fp,
                    resume=True,
                    force_restart=True,
                    progress_callback=progress_callback,
                    content_callback=content_callback
                )
                result.metadata['log_type'] = ft
                return result
            
            tasks.append(process_file(file_info_item['path'], file_info_item['type']))
        
        results = await asyncio.gather(*tasks)
        
        # 3. 关联分析
        correlation_analyzer = CorrelationAnalyzer(results)
        correlations = correlation_analyzer.analyze()
        
        # 4. 创建合并结果
        merged_result = ProcessingResult(
            file_path=f"{len(self.file_paths)} files",
            total_lines=sum(r.total_lines for r in results),
            processed_lines=sum(r.processed_lines for r in results),
            total_chunks=sum(r.total_chunks for r in results),
            completed_chunks=sum(r.completed_chunks for r in results),
            status='completed' if all(r.status == 'completed' for r in results) else 'partial',
            started_at=min(r.started_at for r in results),
            completed_at=max(r.completed_at or datetime.now() for r in results),
            statistics=self._merge_statistics(results),
            analysis_results=self._merge_analysis_results(results),
            metadata={
                'file_info': file_info,
                'correlations': correlations,
                'total_files': len(self.file_paths)
            }
        )
        
        return merged_result
    
    def _merge_statistics(self, results: List[ProcessingResult]) -> Dict[str, Any]:
        """合并统计数据"""
        merged = {
            'by_level': {},
            'error_types': {},
            'top_classes': {}
        }
        
        for result in results:
            stats = result.statistics
            for level, count in stats.get('by_level', {}).items():
                merged['by_level'][level] = merged['by_level'].get(level, 0) + count
            
            for error_type, count in stats.get('error_types', {}).items():
                merged['error_types'][error_type] = merged['error_types'].get(error_type, 0) + count
            
            for class_name, count in stats.get('top_classes', {}).items():
                merged['top_classes'][class_name] = merged['top_classes'].get(class_name, 0) + count
        
        return merged
    
    def _merge_analysis_results(self, results: List[ProcessingResult]) -> List[AnalysisResult]:
        """合并分析结果"""
        merged = []
        
        for result in results:
            for analysis in result.analysis_results:
                merged.append(analysis)
        
        return merged
```

### 3.3 报告生成改造

#### 3.3.1 增强 `generate_combined_report`

```python
def generate_combined_report(self, results: List[ProcessingResult]) -> Report:
    """生成多个文件的综合分析报告（增强版）"""
    total_lines = sum(r.total_lines for r in results)
    total_errors = sum(
        r.statistics.get('by_level', {}).get('ERROR', 0) +
        r.statistics.get('by_level', {}).get('FATAL', 0)
        for r in results
    )
    total_warnings = sum(
        r.statistics.get('by_level', {}).get('WARN', 0)
        for r in results
    )
    processed_files = sum(1 for r in results if r.status == 'completed')

    report = Report(
        title=f"综合日志分析报告 - {len(results)} 个文件",
        generated_at=datetime.now(),
        file_path=f"{processed_files} 个文件",
        file_size=f"{len(results)} 个文件",
        total_lines=total_lines,
        total_errors=total_errors,
        total_warnings=total_warnings,
        metadata={
            'total_files': len(results),
            'processed_files': processed_files,
            'file_names': [os.path.basename(r.file_path) for r in results]
        }
    )

    # 1. 概览
    report.sections.append(self._create_combined_overview_section(results))
    
    # 2. 日志类型分布
    report.sections.append(self._create_log_type_distribution_section(results))
    
    # 3. 综合统计
    report.sections.append(self._create_combined_statistics_section(results))
    
    # 4. 关联分析（新增）
    report.sections.append(self._create_correlation_analysis_section(results))
    
    # 5. 跨文件时间线（新增）
    report.sections.append(self._create_cross_file_timeline_section(results))
    
    # 6. 根因传播分析（新增）
    report.sections.append(self._create_root_cause_propagation_section(results))
    
    # 7. 各文件摘要
    report.sections.append(self._create_file_summaries_section(results))
    
    # 8. 综合建议
    report.sections.append(self._create_combined_suggestions_section(results))

    report.summary = self._generate_combined_summary(results)

    return report
```

#### 3.3.2 新增报告章节

```python
def _create_log_type_distribution_section(self, results: List[ProcessingResult]) -> ReportSection:
    """创建日志类型分布章节"""
    log_type_counts = {}
    for result in results:
        log_type = result.metadata.get('log_type', 'unknown')
        log_type_counts[log_type] = log_type_counts.get(log_type, 0) + 1
    
    content = "### 日志类型分布\n\n"
    for log_type, count in log_type_counts.items():
        content += f"- **{log_type}**: {count} 个文件\n"
    
    return ReportSection(
        title="2. 日志类型分布",
        content=content.strip(),
        section_type="log_type_distribution",
        data=log_type_counts
    )

def _create_correlation_analysis_section(self, results: List[ProcessingResult]) -> ReportSection:
    """创建关联分析章节"""
    correlations = {}
    
    for result in results:
        if 'correlations' in result.metadata:
            correlations.update(result.metadata['correlations'])
    
    cross_file_events = correlations.get('cross_file_events', [])
    
    content = "### 跨文件关联分析\n\n"
    
    if cross_file_events:
        for event in cross_file_events:
            content += f"#### {event['files'][0]} ↔ {event['files'][1]}\n"
            content += f"- **关联请求数**: {event['count']}\n"
            content += f"- **示例请求ID**: {', '.join(event['common_request_ids'])}\n\n"
    else:
        content += "未发现跨文件关联事件\n"
    
    return ReportSection(
        title="4. 关联分析",
        content=content.strip(),
        section_type="correlation",
        data=correlations
    )

def _create_cross_file_timeline_section(self, results: List[ProcessingResult]) -> ReportSection:
    """创建跨文件时间线章节"""
    correlations = {}
    for result in results:
        if 'correlations' in result.metadata:
            correlations.update(result.metadata['correlations'])
    
    timeline = correlations.get('timeline', [])
    
    content = "### 跨文件事件时间线\n\n"
    
    if timeline:
        for event in timeline[:50]:  # 最多显示50个事件
            content += f"- **[{event['timestamp']}]** [{event['log_type']}] {event['event']}\n"
        
        if len(timeline) > 50:
            content += f"\n... 共 {len(timeline)} 个事件（仅显示前50个）\n"
    else:
        content += "无时间线数据\n"
    
    return ReportSection(
        title="5. 事件时间线",
        content=content.strip(),
        section_type="timeline",
        data=timeline
    )

def _create_root_cause_propagation_section(self, results: List[ProcessingResult]) -> ReportSection:
    """创建根因传播分析章节"""
    correlations = {}
    for result in results:
        if 'correlations' in result.metadata:
            correlations.update(result.metadata['correlations'])
    
    propagations = correlations.get('root_cause_propagations', [])
    
    content = "### 根因传播分析\n\n"
    
    if propagations:
        for i, propagation in enumerate(propagations, 1):
            source = propagation['source_event']
            content += f"#### {i}. 根因事件\n"
            content += f"- **时间**: {source['timestamp']}\n"
            content += f"- **来源**: {source['file']} ({source['log_type']})\n"
            content += f"- **事件**: {source['event']}\n"
            
            if propagation['affected_events']:
                content += "- **影响范围**:\n"
                for affected in propagation['affected_events']:
                    content += f"  - [{affected['timestamp']}] {affected['file']}: {affected['event']}\n"
            content += "\n"
    else:
        content += "未发现明显的根因传播路径\n"
    
    return ReportSection(
        title="6. 根因传播分析",
        content=content.strip(),
        section_type="root_cause_propagation",
        data=propagations
    )
```

### 3.4 API 接口改造

#### 3.4.1 `/api/upload` 接口改造

**当前行为**：
- 上传压缩包（ZIP）时，自动解压并返回解压后的文件列表（`extracted_files`）
- 前端将每个解压文件添加到上传列表，后续逐个处理

**改造方案**：
- 新增 `analysis_mode` 参数（`separate` | `merged`）
- 当 `analysis_mode=separate`（默认）时，保持现有行为：解压并返回文件列表
- 当 `analysis_mode=merged` 时，不解压到前端展示，而是将压缩包标记为"待合并分析"，返回压缩包本身的信息

**改造后的 `/api/upload` 接口**：

```python
@app.post("/api/upload")
async def upload_file(
    file: UploadFile = File(...),
    analysis_mode: str = Form("separate"),  # 新增参数
    current_user: Dict = Depends(get_current_user)
):
    """上传文件接口（需要认证）"""
    try:
        if not file.filename.lower().endswith(SUPPORTED_EXTENSIONS):
            return JSONResponse({
                "code": 1,
                "message": f"不支持的文件类型: {file.filename}\n支持的类型: {', '.join(SUPPORTED_EXTENSIONS)}",
                "data": None
            }, status_code=400)

        user_upload_dir = get_user_upload_dir(current_user["user_id"])
        file_path = user_upload_dir / file.filename
        content = await file.read()

        with open(file_path, "wb") as buffer:
            buffer.write(content)

        # 记录文件上传操作日志
        record_file_upload(current_user["user_id"], file.filename, len(content))

        result_files = []
        is_archive = file.filename.lower().endswith('.zip')

        if is_archive and analysis_mode == "merged":
            # 合并分析模式：不解压到前端展示，返回压缩包本身信息
            result_files.append({
                'path': str(file_path),
                'name': file.filename,
                'size': format_bytes(len(content)),
                'size_bytes': len(content),
                'is_archive': True,  # 标记为压缩包
                'analysis_mode': 'merged'  # 标记分析模式
            })
        elif is_archive:
            # 独立分析模式（默认）：解压并返回文件列表
            try:
                extracted_files = extract_zip(file_path, user_upload_dir)
                for extracted in extracted_files:
                    if extracted.lower().endswith(('.log', '.txt')):
                        file_size_bytes = os.path.getsize(extracted) if os.path.exists(extracted) else 0
                        file_name = Path(extracted).name
                        
                        is_valid = not (
                            file_name.startswith('.') or
                            file_name.startswith('_') or
                            file_name.startswith('~$') or
                            file_name.endswith('~') or
                            file_name == 'Thumbs.db' or
                            file_name == '.DS_Store'
                        )
                        
                        if is_valid:
                            result_files.append({
                                'path': extracted,
                                'name': file_name,
                                'size': format_bytes(file_size_bytes),
                                'size_bytes': file_size_bytes,
                                'is_archive': False
                            })
            except Exception as e:
                logging.error(f"ZIP解压失败: {str(e)}")
        else:
            # 非压缩包文件
            result_files.append({
                'path': str(file_path),
                'name': file.filename,
                'size': format_bytes(len(content)),
                'size_bytes': len(content),
                'is_archive': False
            })

        # 清理超出限制的旧上传文件
        cleanup_old_uploads(current_user["user_id"])

        return JSONResponse({
            "code": 0,
            "message": "上传成功",
            "data": {
                "success": True,
                "file_path": str(file_path),
                "file_name": file.filename,
                "file_size": format_bytes(len(content)),
                "extracted_files": result_files,
                "is_archive": is_archive,
                "analysis_mode": analysis_mode
            }
        })
    except Exception as e:
        return JSONResponse({
            "code": 1,
            "message": str(e),
            "data": None
        }, status_code=500)
```

**前端改造**：

```javascript
async function uploadFile(file, analysisMode = 'separate') {
    try {
        const formData = new FormData();
        formData.append('file', file);
        formData.append('analysis_mode', analysisMode);

        const response = await apiRequest('/api/upload', {
            method: 'POST',
            body: formData
        });

        const result = await response.json();

        if (result.code === 0 && result.data) {
            const data = result.data;
            
            // 如果是合并分析模式，直接添加压缩包本身
            if (data.is_archive && data.analysis_mode === 'merged') {
                for (const fileItem of data.extracted_files) {
                    uploadedFiles.push({
                        path: fileItem.path,
                        name: fileItem.name,
                        size: fileItem.size,
                        size_bytes: fileItem.size_bytes,
                        is_archive: true,  // 标记为压缩包
                        analysis_mode: 'merged'
                    });
                }
            } else {
                // 现有逻辑：添加解压后的文件
                if (data.extracted_files && data.extracted_files.length > 0) {
                    for (const extractedFile of data.extracted_files) {
                        // ... 现有逻辑 ...
                    }
                }
            }
        }
    } catch (error) {
        console.error('上传失败:', error);
    }
}
```

#### 3.4.2 `/api/process` 接口改造

在 `/api/process` 和 `/api/process-from-path` 接口中新增 `analysis_mode` 参数，并增强压缩包处理逻辑：

```python
@app.post("/api/process")
async def start_processing(
    request: ProcessRequest,
    background_tasks: BackgroundTasks,
    current_user: Dict = Depends(get_current_user)
):
    """
    开始处理日志文件（统一接口）
    
    参数：
    - files: 上传的文件列表
    - file_paths: 文件路径列表
    - source: 文件来源（upload | server）
    - analysis_mode: 分析模式（separate | merged）
      - separate: 每个文件独立分析，生成独立报告（默认）
      - merged: 合并分析，只生成一份综合报告
    """
    analysis_mode = request.analysis_mode or "separate"
    file_paths = []
    
    # ... 现有文件路径获取逻辑 ...
    
    # 检测是否包含压缩包
    has_archive = any(fp.lower().endswith('.zip') for fp in file_paths)
    
    if analysis_mode == "merged":
        # 合并分析模式
        
        # 如果包含压缩包，先解压
        all_log_files = []
        for fp in file_paths:
            if fp.lower().endswith('.zip'):
                # 解压压缩包
                extracted_files = extract_zip(Path(fp), get_user_upload_dir(current_user["user_id"]))
                for extracted in extracted_files:
                    if extracted.lower().endswith(('.log', '.txt')):
                        file_name = Path(extracted).name
                        is_valid = not (
                            file_name.startswith('.') or
                            file_name.startswith('_') or
                            file_name.startswith('~$') or
                            file_name.endswith('~') or
                            file_name == 'Thumbs.db' or
                            file_name == '.DS_Store'
                        )
                        if is_valid:
                            all_log_files.append(extracted)
            else:
                all_log_files.append(fp)
        
        if len(all_log_files) > 0:
            # 使用合并处理器
            merged_processor = MergedProcessor(all_log_files)
            result = await merged_processor.process_merged(
                progress_callback=progress_callback,
                content_callback=content_callback
            )
            # 只生成一份综合报告
            report = report_generator.generate_report(result)
            saved_files = report_generator.save_report(report, format="html+md+pdf+word", prefix="report_merged")
        else:
            # 没有有效日志文件
            task_info["status"] = "failed"
            task_info["message"] = "未找到有效的日志文件"
    else:
        # 独立分析模式（默认）
        
        # 如果包含压缩包，先解压并展开为独立文件
        expanded_file_paths = []
        for fp in file_paths:
            if fp.lower().endswith('.zip'):
                # 解压压缩包
                extracted_files = extract_zip(Path(fp), get_user_upload_dir(current_user["user_id"]))
                for extracted in extracted_files:
                    if extracted.lower().endswith(('.log', '.txt')):
                        file_name = Path(extracted).name
                        is_valid = not (
                            file_name.startswith('.') or
                            file_name.startswith('_') or
                            file_name.startswith('~$') or
                            file_name.endswith('~') or
                            file_name == 'Thumbs.db' or
                            file_name == '.DS_Store'
                        )
                        if is_valid:
                            expanded_file_paths.append(extracted)
            else:
                expanded_file_paths.append(fp)
        
        # 现有逻辑：逐个文件处理
        for idx, file_path in enumerate(expanded_file_paths):
            # ... 现有处理逻辑 ...
```

#### 3.4.3 请求模型更新

```python
class ProcessRequest(BaseModel):
    """处理请求模型"""
    files: Optional[List[UploadFile]] = None
    file_paths: Optional[List[str]] = None
    source: str = "upload"
    analysis_mode: str = "separate"  # 新增：separate | merged
    chunk_size: int = 1000000
    recursive: bool = False
    file_patterns: List[str] = ["*.log", "*.txt"]
    max_file_size: int = 500 * 1024 * 1024
    selected_files: Optional[List[str]] = None
```

### 3.5 前端改造

#### 3.5.1 新增分析模式选择

在上传界面新增分析模式选择：

```html
<div class="setting-item">
    <label class="setting-label">分析模式</label>
    <select id="analysisMode" class="setting-input">
        <option value="separate">独立分析（每个文件一份报告）</option>
        <option value="merged">合并分析（只生成一份综合报告）</option>
    </select>
</div>
```

#### 3.5.2 请求参数传递

```javascript
async function startProcessing() {
    const analysisMode = document.getElementById('analysisMode').value;
    
    const formData = new FormData();
    // 添加文件...
    
    const response = await fetch('/api/process', {
        method: 'POST',
        body: formData,
        headers: {
            'X-Analysis-Mode': analysisMode
        }
    });
}
```

---

## 4. 向后兼容性

### 4.1 保持现有行为

| 场景 | 现有行为 | 新行为 |
|------|----------|--------|
| 单文件上传 | 生成一份报告 | 生成一份报告（不变） |
| 多文件上传（默认） | 每个文件一份报告 + 综合报告 | 每个文件一份报告 + 综合报告（不变） |
| 多文件上传（merged模式） | N/A | 只生成一份综合报告 |
| ZIP压缩包上传（默认） | 解压后逐个分析，每个文件一份报告 + 综合报告 | 解压后逐个分析，每个文件一份报告 + 综合报告（不变） |
| ZIP压缩包上传（merged模式） | N/A | 作为整体处理，解压后合并分析，只生成一份综合报告 |

### 4.2 API 兼容性

- 现有 API 调用方式不变
- 新增 `analysis_mode` 参数为可选，默认值为 `separate`
- 不影响现有客户端调用

---

## 5. 实施步骤

### 5.1 阶段一：核心模块开发

| 步骤 | 内容 | 预计时间 |
|------|------|----------|
| 1 | 实现 `LogTypeClassifier` | 1天 |
| 2 | 实现 `CorrelationAnalyzer` | 2天 |
| 3 | 实现 `MergedProcessor` | 2天 |

### 5.2 阶段二：报告生成增强

| 步骤 | 内容 | 预计时间 |
|------|------|----------|
| 4 | 增强 `generate_combined_report` | 1天 |
| 5 | 实现新增报告章节方法 | 2天 |

### 5.3 阶段三：API 和前端改造

| 步骤 | 内容 | 预计时间 |
|------|------|----------|
| 6 | `/api/upload` 接口改造：新增 `analysis_mode` 参数，支持合并分析模式 | 0.5天 |
| 7 | `/api/process` 接口改造：新增压缩包检测和合并分析逻辑 | 0.5天 |
| 8 | `/api/process-from-path` 接口改造：同步支持合并分析模式 | 0.5天 |
| 9 | 请求模型更新：新增 `analysis_mode` 字段 | 0.5天 |
| 10 | 前端界面改造：新增分析模式选择器 | 1天 |
| 11 | 前端上传逻辑改造：支持合并分析模式下的压缩包处理 | 1天 |

### 5.4 阶段四：测试验证

| 步骤 | 内容 | 预计时间 |
|------|------|----------|
| 8 | 单元测试 | 2天 |
| 9 | 集成测试 | 2天 |
| 10 | 端到端测试 | 2天 |

---

## 6. 风险评估

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| 关联分析性能 | 大文件可能导致内存不足 | 限制分析的请求ID数量，使用流式处理 |
| 请求ID匹配精度 | 可能误匹配或漏匹配 | 支持多种请求ID格式，可配置正则表达式 |
| 向后兼容 | 修改可能影响现有功能 | 使用可选参数，保持默认行为不变 |
| 报告大小 | 综合报告可能过大 | 限制时间线事件数量，提供摘要视图 |

---

## 7. 总结

本方案通过以下方式满足用户需求：

1. **新增日志类型识别**：自动识别 trace、api、prod 等不同类型的日志
2. **新增关联分析层**：发现跨文件的请求关联和事件传播
3. **增强综合报告**：包含关联分析、时间线、根因传播等章节
4. **提供分析模式选择**：用户可选择独立分析或合并分析
5. **向后兼容**：不影响现有功能和 API 调用

改造完成后，用户上传包含多个日志文件的压缩包时，可以选择合并分析模式，系统将：
- 识别各日志文件类型
- 发现日志间的关联关系（如同一请求在不同日志中的记录）
- 整合有用信息进行整体分析
- 只输出一份综合日志报告（支持 md、html、pdf、word 等格式）
