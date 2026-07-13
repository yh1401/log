from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
import re
from collections import defaultdict


class CorrelationAnalyzer:
    """关联分析器
    
    分析多个日志文件之间的关联关系，识别共同的错误ID、请求ID、时间窗口内的事件等。
    """
    
    def analyze(self, analysis_results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        执行关联分析
        
        Args:
            analysis_results: 多个文件的分析结果列表
            
        Returns:
            关联分析结果
        """
        correlations = {
            "common_error_ids": [],
            "common_request_ids": [],
            "time_window_events": [],
            "cross_file_errors": [],
            "related_patterns": [],
            "causal_links": [],
            "summary": ""
        }
        
        if len(analysis_results) < 2:
            correlations["summary"] = "关联分析需要至少2个文件的分析结果"
            return correlations
        
        error_ids = self._extract_error_ids(analysis_results)
        request_ids = self._extract_request_ids(analysis_results)
        timestamps = self._extract_timestamps(analysis_results)
        patterns = self._extract_patterns(analysis_results)
        
        correlations["common_error_ids"] = self._find_common_items(error_ids)
        correlations["common_request_ids"] = self._find_common_items(request_ids)
        correlations["time_window_events"] = self._find_time_window_events(timestamps)
        correlations["cross_file_errors"] = self._find_cross_file_errors(analysis_results)
        correlations["related_patterns"] = self._find_related_patterns(patterns)
        correlations["causal_links"] = self._find_causal_links(analysis_results)
        
        correlations["summary"] = self._generate_summary(correlations)
        
        return correlations
    
    def _extract_error_ids(self, results: List[Dict[str, Any]]) -> Dict[str, List[str]]:
        """从分析结果中提取错误ID"""
        error_ids = defaultdict(list)
        for idx, result in enumerate(results):
            raw_content = result.get("raw_content", "") or result.get("llm_response", "") or ""
            if isinstance(result.get("analysis_result"), dict):
                key_errors = result["analysis_result"].get("key_errors", [])
                for error in key_errors:
                    error_id = self._extract_identifier(str(error))
                    if error_id:
                        error_ids[error_id].append(f"文件{idx+1}")
            for match in re.finditer(r'(?i)(error_id|errorId|err_id|fault_id|exception_id)\s*[:=]\s*["\']?([a-zA-Z0-9-]+)["\']?', raw_content):
                error_ids[match.group(2)].append(f"文件{idx+1}")
        return error_ids
    
    def _extract_request_ids(self, results: List[Dict[str, Any]]) -> Dict[str, List[str]]:
        """从分析结果中提取请求ID"""
        request_ids = defaultdict(list)
        for idx, result in enumerate(results):
            raw_content = result.get("raw_content", "") or result.get("llm_response", "") or ""
            for match in re.finditer(r'(?i)(request_id|requestId|req_id|trace_id|traceId|span_id|spanId|correlation_id)\s*[:=]\s*["\']?([a-zA-Z0-9-]+)["\']?', raw_content):
                request_ids[match.group(2)].append(f"文件{idx+1}")
        return request_ids
    
    def _extract_timestamps(self, results: List[Dict[str, Any]]) -> List[Tuple[int, str, str]]:
        """从分析结果中提取时间戳"""
        timestamps = []
        for idx, result in enumerate(results):
            raw_content = result.get("raw_content", "") or result.get("llm_response", "") or ""
            for match in re.finditer(r'(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(?:\.\d{3})?)', raw_content):
                try:
                    dt = datetime.strptime(match.group(1), "%Y-%m-%d %H:%M:%S")
                    timestamps.append((idx, match.group(1), dt.timestamp()))
                except ValueError:
                    try:
                        dt = datetime.strptime(match.group(1), "%Y-%m-%d %H:%M:%S.%f")
                        timestamps.append((idx, match.group(1), dt.timestamp()))
                    except ValueError:
                        continue
        return timestamps
    
    def _extract_patterns(self, results: List[Dict[str, Any]]) -> Dict[str, List[str]]:
        """从分析结果中提取错误模式"""
        patterns = defaultdict(list)
        for idx, result in enumerate(results):
            if isinstance(result.get("analysis_result"), dict):
                frequency_stats = result["analysis_result"].get("frequency_stats", [])
                for stat in frequency_stats:
                    pattern = str(stat.get("pattern", stat.get("error", "")))
                    if pattern:
                        patterns[pattern].append(f"文件{idx+1}")
        return patterns
    
    def _find_common_items(self, items: Dict[str, List[str]]) -> List[Dict[str, Any]]:
        """找出在多个文件中出现的共同项"""
        common = []
        for item_id, files in items.items():
            if len(files) > 1:
                common.append({
                    "id": item_id,
                    "files": files,
                    "occurrences": len(files)
                })
        return sorted(common, key=lambda x: x["occurrences"], reverse=True)[:20]
    
    def _find_time_window_events(self, timestamps: List[Tuple[int, str, str]]) -> List[Dict[str, Any]]:
        """找出时间窗口内的关联事件"""
        if not timestamps:
            return []
        
        timestamps.sort(key=lambda x: x[2])
        windows = []
        window_size = 60
        
        for i in range(len(timestamps)):
            file_idx1, time_str1, ts1 = timestamps[i]
            for j in range(i + 1, len(timestamps)):
                file_idx2, time_str2, ts2 = timestamps[j]
                if ts2 - ts1 <= window_size and file_idx1 != file_idx2:
                    windows.append({
                        "file1": f"文件{file_idx1+1}",
                        "file2": f"文件{file_idx2+1}",
                        "time1": time_str1,
                        "time2": time_str2,
                        "time_diff": round(ts2 - ts1, 2)
                    })
        
        return windows[:30]
    
    def _find_cross_file_errors(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """找出跨文件的错误关联"""
        cross_errors = []
        error_messages = []
        
        for idx, result in enumerate(results):
            if isinstance(result.get("analysis_result"), dict):
                key_errors = result["analysis_result"].get("key_errors", [])
                for error in key_errors:
                    error_messages.append({
                        "file": f"文件{idx+1}",
                        "message": str(error)
                    })
        
        for i in range(len(error_messages)):
            for j in range(i + 1, len(error_messages)):
                msg1 = error_messages[i]["message"]
                msg2 = error_messages[j]["message"]
                if error_messages[i]["file"] != error_messages[j]["file"]:
                    similarity = self._text_similarity(msg1, msg2)
                    if similarity > 0.5:
                        cross_errors.append({
                            "file1": error_messages[i]["file"],
                            "file2": error_messages[j]["file"],
                            "message1": msg1[:100] if len(msg1) > 100 else msg1,
                            "message2": msg2[:100] if len(msg2) > 100 else msg2,
                            "similarity": round(similarity, 2)
                        })
        
        return sorted(cross_errors, key=lambda x: x["similarity"], reverse=True)[:15]
    
    def _find_related_patterns(self, patterns: Dict[str, List[str]]) -> List[Dict[str, Any]]:
        """找出相关的错误模式"""
        related = []
        pattern_list = list(patterns.items())
        
        for i in range(len(pattern_list)):
            pattern1, files1 = pattern_list[i]
            for j in range(i + 1, len(pattern_list)):
                pattern2, files2 = pattern_list[j]
                common_files = set(files1) & set(files2)
                if common_files:
                    related.append({
                        "pattern1": pattern1[:80] if len(pattern1) > 80 else pattern1,
                        "pattern2": pattern2[:80] if len(pattern2) > 80 else pattern2,
                        "common_files": list(common_files)
                    })
        
        return related[:10]
    
    def _find_causal_links(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """找出因果关系链"""
        links = []
        keywords = [
            ("连接超时", "无法连接"),
            ("认证失败", "未授权"),
            ("数据库错误", "查询失败"),
            ("API调用失败", "服务不可用"),
            ("网络错误", "超时"),
            ("内存不足", "OOM"),
            ("线程池满", "拒绝请求"),
            ("缓存失效", "查询变慢"),
        ]
        
        for idx, result in enumerate(results):
            raw_content = result.get("raw_content", "") or result.get("llm_response", "") or ""
            for cause, effect in keywords:
                if cause in raw_content:
                    for other_idx, other_result in enumerate(results):
                        if other_idx != idx:
                            other_content = other_result.get("raw_content", "") or other_result.get("llm_response", "") or ""
                            if effect in other_content:
                                links.append({
                                    "cause_file": f"文件{idx+1}",
                                    "effect_file": f"文件{other_idx+1}",
                                    "cause": cause,
                                    "effect": effect
                                })
        
        return links[:10]
    
    def _extract_identifier(self, text: str) -> Optional[str]:
        """从文本中提取标识符"""
        match = re.search(r'[a-zA-Z0-9-]{8,}', text)
        return match.group(0) if match else None
    
    def _text_similarity(self, text1: str, text2: str) -> float:
        """计算文本相似度"""
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        if not words1 or not words2:
            return 0.0
        return len(words1 & words2) / len(words1 | words2)
    
    def _generate_summary(self, correlations: Dict[str, Any]) -> str:
        """生成关联分析摘要"""
        parts = []
        
        if correlations["common_error_ids"]:
            parts.append(f"发现 {len(correlations['common_error_ids'])} 个跨文件的共同错误ID")
        
        if correlations["common_request_ids"]:
            parts.append(f"发现 {len(correlations['common_request_ids'])} 个跨文件的共同请求ID")
        
        if correlations["time_window_events"]:
            parts.append(f"发现 {len(correlations['time_window_events'])} 个时间窗口内的关联事件")
        
        if correlations["cross_file_errors"]:
            parts.append(f"发现 {len(correlations['cross_file_errors'])} 个跨文件相似错误")
        
        if correlations["causal_links"]:
            parts.append(f"发现 {len(correlations['causal_links'])} 个潜在的因果关系链")
        
        if not parts:
            return "未发现明显的跨文件关联关系"
        
        return "; ".join(parts)
