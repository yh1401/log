from typing import List, Dict, Any, Optional
from datetime import datetime
from collections import defaultdict
import json

from .log_type_classifier import LogTypeClassifier
from .correlation_analyzer import CorrelationAnalyzer


class MergedProcessor:
    """合并处理器
    
    将多个日志文件的分析结果进行合并，生成统一的合并分析结果。
    
    优化策略：先提取每个文件的关键信息摘要，然后汇总所有摘要，最后只调用一次
    LLM 进行跨文件综合分析，避免每个文件都单独调用 LLM。
    """
    
    def __init__(self):
        self.classifier = LogTypeClassifier()
        self.correlator = CorrelationAnalyzer()
        self._llm_client = None
    
    def merge_results(self, results: List[Dict[str, Any]], file_paths: List[str]) -> Dict[str, Any]:
        """
        合并多个分析结果
        
        Args:
            results: 多个文件的分析结果列表
            file_paths: 文件路径列表
            
        Returns:
            合并后的分析结果
        """
        merged = {
            "file_count": len(results),
            "file_paths": file_paths,
            "file_types": [],
            "total_lines": 0,
            "total_errors": 0,
            "total_warnings": 0,
            "error_categories": defaultdict(int),
            "key_errors": [],
            "frequency_stats": [],
            "severity_stats": {},
            "correlation_analysis": {},
            "timeline": [],
            "causal_analysis": {},
            "summary": "",
            "raw_content": "",
            "llm_response": ""
        }
        
        all_key_errors = []
        all_frequency_stats = []
        all_timestamps = []
        all_analysis_results = []
        
        for idx, result in enumerate(results):
            merged["total_lines"] += result.get("total_lines", 0)
            merged["total_errors"] += result.get("error_count", 0)
            merged["total_warnings"] += result.get("warning_count", 0)
            
            file_type_info = self.classifier.classify(file_paths[idx])
            merged["file_types"].append(file_type_info)
            
            if isinstance(result.get("analysis_result"), dict):
                ar = result["analysis_result"]
                all_analysis_results.append({
                    "analysis_result": ar,
                    "raw_content": result.get("raw_content", ""),
                    "llm_response": result.get("llm_response", "")
                })
                
                all_key_errors.extend(ar.get("key_errors", []))
                all_frequency_stats.extend(ar.get("frequency_stats", []))
                
                categories = ar.get("error_categories", {})
                for cat, count in categories.items():
                    merged["error_categories"][cat] += count
                
                severity = ar.get("severity_stats", {})
                for level, count in severity.items():
                    merged["severity_stats"][level] = merged["severity_stats"].get(level, 0) + count
                
                merged["raw_content"] += f"\n\n{'='*80}\n[文件{idx+1}: {file_paths[idx]}]\n{'='*80}\n"
                merged["raw_content"] += result.get("raw_content", "") or ar.get("raw_content", "") or ""
                
                merged["llm_response"] += f"\n\n{'='*80}\n[文件{idx+1}分析结果]\n{'='*80}\n"
                merged["llm_response"] += ar.get("summary", "") or ""
        
        merged["key_errors"] = self._deduplicate_errors(all_key_errors)[:30]
        merged["frequency_stats"] = self._aggregate_frequency_stats(all_frequency_stats)[:20]
        
        merged["correlation_analysis"] = self.correlator.analyze(all_analysis_results)
        
        merged["timeline"] = self._build_timeline(all_analysis_results)
        
        merged["causal_analysis"] = self._analyze_causality(all_analysis_results)
        
        merged["summary"] = self._generate_summary(merged)
        
        return merged
    
    def _deduplicate_errors(self, errors: List[Any]) -> List[Dict[str, Any]]:
        """去重错误列表"""
        seen = set()
        unique = []
        for error in errors:
            if isinstance(error, dict):
                key = error.get("message", str(error))
            else:
                key = str(error)
            
            key_hash = key[:200]
            if key_hash not in seen:
                seen.add(key_hash)
                if isinstance(error, dict):
                    unique.append(error)
                else:
                    unique.append({"message": str(error)})
        
        return sorted(unique, key=lambda x: str(x), reverse=True)
    
    def _aggregate_frequency_stats(self, stats: List[Any]) -> List[Dict[str, Any]]:
        """聚合频率统计"""
        aggregated = defaultdict(lambda: {"count": 0, "files": set()})
        
        for stat in stats:
            if isinstance(stat, dict):
                pattern = stat.get("pattern", stat.get("error", ""))
                count = stat.get("count", 1)
            else:
                pattern = str(stat)
                count = 1
            
            aggregated[pattern]["count"] += count
            aggregated[pattern]["files"].add(stat.get("file", "unknown"))
        
        result = []
        for pattern, data in aggregated.items():
            result.append({
                "pattern": pattern,
                "count": data["count"],
                "files": list(data["files"])
            })
        
        return sorted(result, key=lambda x: x["count"], reverse=True)
    
    def _build_timeline(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """构建事件时间线"""
        timeline = []
        
        for idx, result in enumerate(results):
            ar = result.get("analysis_result", {})
            raw_content = result.get("raw_content", "") or ar.get("raw_content", "") or ""
            
            import re
            for match in re.finditer(r'(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(?:\.\d{3})?)', raw_content):
                try:
                    dt = datetime.strptime(match.group(1), "%Y-%m-%d %H:%M:%S")
                    timestamp = dt.timestamp()
                except ValueError:
                    try:
                        dt = datetime.strptime(match.group(1), "%Y-%m-%d %H:%M:%S.%f")
                        timestamp = dt.timestamp()
                    except ValueError:
                        continue
                
                line_content = raw_content[max(0, match.start()-200):match.end()+200]
                is_error = any(kw in line_content for kw in ["ERROR", "Error", "error", "EXCEPTION", "Exception", "exception"])
                
                timeline.append({
                    "file": f"文件{idx+1}",
                    "timestamp": match.group(1),
                    "unix_timestamp": timestamp,
                    "is_error": is_error,
                    "content_preview": line_content[:100]
                })
        
        return sorted(timeline, key=lambda x: x["unix_timestamp"])[:50]
    
    def _analyze_causality(self, results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """分析因果关系"""
        causal_chains = []
        root_causes = []
        propagation_paths = []
        
        keywords = {
            "root_cause": ["根因", "根本原因", "根本问题", "根源", "源头"],
            "cause": ["导致", "引起", "造成", "由于", "因为"],
            "effect": ["导致", "引起", "造成", "结果", "影响"]
        }
        
        for idx, result in enumerate(results):
            ar = result.get("analysis_result", {})
            summary = ar.get("summary", "") or result.get("raw_content", "") or ""
            
            for kw in keywords["root_cause"]:
                if kw in summary:
                    root_causes.append({
                        "file": f"文件{idx+1}",
                        "description": summary[:200]
                    })
            
            for cause_kw in keywords["cause"]:
                for effect_kw in keywords["effect"]:
                    if cause_kw in summary and effect_kw in summary:
                        causal_chains.append({
                            "file": f"文件{idx+1}",
                            "description": summary[:200]
                        })
        
        for i in range(len(results)):
            for j in range(i + 1, len(results)):
                ar_i = results[i].get("analysis_result", {})
                ar_j = results[j].get("analysis_result", {})
                
                summary_i = ar_i.get("summary", "") or ""
                summary_j = ar_j.get("summary", "") or ""
                
                if "连接失败" in summary_i and ("超时" in summary_j or "服务不可用" in summary_j):
                    propagation_paths.append({
                        "from": f"文件{i+1}",
                        "to": f"文件{j+1}",
                        "description": "网络连接问题可能导致下游服务超时"
                    })
                elif "数据库错误" in summary_i and "API失败" in summary_j:
                    propagation_paths.append({
                        "from": f"文件{i+1}",
                        "to": f"文件{j+1}",
                        "description": "数据库问题可能导致API调用失败"
                    })
        
        return {
            "causal_chains": causal_chains[:10],
            "root_causes": root_causes[:10],
            "propagation_paths": propagation_paths[:10]
        }
    
    def _generate_summary(self, merged: Dict[str, Any]) -> str:
        """生成合并摘要"""
        parts = []
        
        parts.append(f"共分析 {merged['file_count']} 个日志文件")
        parts.append(f"总行数: {merged['total_lines']:,}")
        parts.append(f"总错误数: {merged['total_errors']:,}")
        parts.append(f"总警告数: {merged['total_warnings']:,}")
        
        if merged["error_categories"]:
            top_categories = sorted(merged["error_categories"].items(), key=lambda x: x[1], reverse=True)[:3]
            parts.append(f"主要错误类别: {', '.join([f'{k}({v})' for k, v in top_categories])}")
        
        if merged["correlation_analysis"].get("summary"):
            parts.append(merged["correlation_analysis"]["summary"])
        
        if merged["causal_analysis"].get("root_causes"):
            parts.append(f"识别出 {len(merged['causal_analysis']['root_causes'])} 个潜在根因")
        
        return "\n".join(parts)
    
    def _extract_file_summary(self, result: Dict[str, Any], file_path: str) -> Dict[str, Any]:
        """
        从单个文件的分析结果中提取关键信息摘要
        
        当 skip_llm=True 时，没有 LLM 分析结果，直接从 raw 统计数据中提取。
        """
        ar = result.get("analysis_result", {})
        stats = result.get("statistics", {})
        by_level = stats.get("by_level", {})
        error_types = stats.get("error_types", {})
        top_classes = stats.get("top_classes", {})
        
        # 从统计信息中构建关键信息
        key_errors = []
        for error_type, count in sorted(error_types.items(), key=lambda x: x[1], reverse=True)[:10]:
            key_errors.append({"message": error_type, "count": count})
        
        return {
            "file_name": file_path,
            "log_type": self.classifier.classify(file_path),
            "total_lines": result.get("total_lines", 0),
            "error_count": by_level.get("ERROR", 0) + by_level.get("FATAL", 0),
            "warning_count": by_level.get("WARN", 0),
            "info_count": by_level.get("INFO", 0),
            "summary": ar.get("summary", "") or result.get("summary", "") or "",
            "key_errors": key_errors[:10],
            "top_error_types": [t for t, _ in sorted(error_types.items(), key=lambda x: x[1], reverse=True)[:5]],
            "top_classes": [f"{c}({n})" for c, n in sorted(top_classes.items(), key=lambda x: x[1], reverse=True)[:5]],
            "error_type_distribution": dict(sorted(error_types.items(), key=lambda x: x[1], reverse=True)[:15])
        }
    
    async def synthesize_with_llm(self, merged_data: Dict[str, Any], llm_client, content_callback=None) -> Dict[str, Any]:
        """
        使用 LLM 对合并后的所有文件进行综合分析（优化策略的最后一步）
        
        所有文件只提取统计信息（不单独调LLM），汇总后只调这一次 LLM，
        由 LLM 一次性生成完整的综合分析报告。
        
        Args:
            content_callback: 流式内容回调函数，用于实时输出LLM分析结果
        """
        if not llm_client:
            return {
                "success": False,
                "error": "LLM client not provided",
                "synthesis": {}
            }
        
        all_summaries = []
        for idx, result in enumerate(merged_data.get("analysis_results", [])):
            file_path = merged_data["file_paths"][idx] if idx < len(merged_data["file_paths"]) else f"文件{idx+1}"
            summary = self._extract_file_summary(result, file_path)
            all_summaries.append(summary)
        
        if not all_summaries:
            for idx, fp in enumerate(merged_data.get("file_paths", [])):
                all_summaries.append({
                    "file_name": fp,
                    "log_type": self.classifier.classify(fp),
                    "total_lines": 0,
                    "error_count": 0,
                    "warning_count": 0,
                    "summary": "暂无分析结果",
                    "key_errors": [],
                    "top_error_types": [],
                    "error_type_distribution": {}
                })
        
        system_prompt = """你是一个资深的专业日志分析工程师和故障排查专家。你的任务是基于多个日志文件的**原始统计信息**，进行一次全面的综合分析，并生成一份完整的故障分析报告。

## 输入数据说明

你收到的是每个文件的**统计摘要**，包括：
- 日志行数、错误/警告/INFO数量
- 错误类型分布
- 高频错误类
- 日志类型（api/trace/prod等）

**这些文件可能来自同一个系统的不同组件（API网关、后端服务、调用链追踪等），它们之间可能存在关联关系。**

## 分析要求

请基于以上统计信息生成一份完整的故障分析报告，包含以下内容：

### 一、综合概览
- 分析范围内共有多少个文件，各是什么类型
- 总体错误/警告/INFO统计
- 整体健康状况评估

### 二、逐文件统计分析
对每个文件给出：
- 该文件的日志类型和规模
- 主要错误类型及其数量
- 错误分布特征（是否集中在某类错误）
- 对该文件健康状况的评估

### 三、跨文件关联分析
- 根据各文件的错误类型和时间特征，分析可能存在的关联关系
- 哪些错误类型可能在不同文件间传播
- 从错误模式推断可能的系统链路

### 四、综合根因分析
- 整合所有文件的统计信息，推断最可能的根本原因
- 如果某些文件无错误但有异常特征（如INFO量大），也纳入分析
- 评估根因推断的置信度

### 五、综合处置建议
- 基于跨文件分析结果，给出针对性处置建议
- 区分紧急处置、短期修复、长期改进
- 建议应具体、可操作

## 输出格式

请使用 Markdown 格式输出，结构清晰、逻辑严谨。

## 重要提示
- 这是唯一一次 LLM 调用，请基于所有文件的统计信息进行全面分析
- 不要因为缺少某些文件的分析结果就避重就轻，请基于现有数据做出合理推断
- 如果数据不足以做出确定结论，请明确标注置信度并说明需要哪些额外信息"""
        
        total_errors = sum(s["error_count"] for s in all_summaries)
        total_warnings = sum(s["warning_count"] for s in all_summaries)
        total_lines = sum(s["total_lines"] for s in all_summaries)
        
        user_content = f"""# 多文件日志综合统计分析

## 总体概览
- **文件总数**: {len(all_summaries)}
- **总行数**: {total_lines:,}
- **总错误数**: {total_errors:,}
- **总警告数**: {total_warnings:,}

## 文件详情

"""
        
        for i, s in enumerate(all_summaries):
            user_content += f"""---

### 文件 {i+1}: {s['file_name']}
- **日志类型**: {s['log_type']}
- **总行数**: {s['total_lines']:,}
- **错误数**: {s['error_count']:,}
- **警告数**: {s['warning_count']:,}
- **INFO数**: {s.get('info_count', 0):,}

**已有摘要**:
{s['summary'][:300] if s['summary'] else '无'}

**主要错误类型**:
{json.dumps(s['top_error_types'], ensure_ascii=False, indent=2)}

**高频错误类**:
{json.dumps(s.get('top_classes', []), ensure_ascii=False, indent=2)}

**错误类型分布详情**:
{json.dumps(s['error_type_distribution'], ensure_ascii=False, indent=2)}

"""
        
        user_content += """
---

请基于以上所有原始统计数据，生成一份完整的故障分析报告（Markdown格式）。"""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content}
        ]
        
        if content_callback:
            response = await llm_client.chat_streaming(
                messages=messages,
                temperature=0.3,
                max_tokens=4096,
                content_callback=content_callback
            )
        else:
            response = await llm_client.chat(
                messages=messages,
                temperature=0.3,
                max_tokens=4096
            )
        
        if response.is_success() and response.content:
            return {
                "success": True,
                "synthesis": response.content,
                "token_usage": {
                    "prompt_tokens": response.prompt_tokens,
                    "completion_tokens": response.completion_tokens,
                    "total_tokens": response.tokens_used
                },
                "latency_ms": response.latency_ms
            }
        else:
            return {
                "success": False,
                "error": response.error or "LLM response empty",
                "synthesis": ""
            }
