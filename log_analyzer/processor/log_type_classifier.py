from pathlib import Path
from typing import Dict, Tuple, Optional
import re


class LogTypeClassifier:
    """日志类型分类器
    
    根据文件名和内容特征识别日志类型，支持多种常见日志格式。
    """
    
    LOG_TYPE_PATTERNS: Dict[str, Tuple[Tuple[str, ...], Tuple[str, ...]]] = {
        "trace": (
            ("trace", "jaeger", "zipkin", "opentelemetry", "span", "trace_id", "span_id"),
            ("traceId", "spanId", "duration", "parentSpanId", "serviceName")
        ),
        "api": (
            ("api", "rest", "http", "endpoint", "request", "response", "controller"),
            ("GET ", "POST ", "PUT ", "DELETE ", "HTTP/1.1", "HTTP/2.0", "statusCode")
        ),
        "prod": (
            ("prod", "production", "app", "application", "server", "service"),
            ("ERROR", "WARN", "INFO", "DEBUG", "FATAL", "\\[main\\]", "Thread-")
        ),
        "syslog": (
            ("syslog", "auth", "kern", "daemon", "cron", "mail", "user"),
            ("localhost", "kernel:", "CRON:", "sshd", "systemd")
        ),
        "database": (
            ("sql", "mysql", "postgresql", "postgres", "oracle", "mongo", "redis"),
            ("SELECT ", "INSERT ", "UPDATE ", "DELETE ", "FROM ", "WHERE ", "QUERY")
        ),
        "network": (
            ("network", "tcp", "udp", "icmp", "packet", "pcap", "flow"),
            ("IP ", "TCP ", "UDP ", "ICMP ", "port", "connection")
        ),
        "access": (
            ("access", "nginx", "apache", "httpd", "web"),
            ('"GET ', '"POST ', '"PUT ', '"DELETE ', 'HTTP/1.0"', 'HTTP/1.1"')
        ),
        "application": (
            ("app", "applog", "application", "service", "microservice"),
            ("ERROR", "WARN", "INFO", "DEBUG", "Exception:", "StackTrace")
        ),
        "security": (
            ("security", "auth", "oauth", "login", "session", "token"),
            ("login", "logout", "authenticate", "token", "JWT", "Bearer")
        ),
        "unknown": (
            (),
            ()
        )
    }
    
    def classify(self, file_path: str, content_sample: Optional[str] = None) -> Dict[str, any]:
        """
        分类日志文件
        
        Args:
            file_path: 文件路径
            content_sample: 文件内容样本（可选），如果不提供会自动读取前1000行
            
        Returns:
            包含类型、置信度和特征的字典
        """
        filename = Path(file_path).name.lower()
        file_stem = Path(file_path).stem.lower()
        
        if content_sample is None:
            content_sample = self._read_sample(file_path)
        
        scores = {}
        for log_type, (name_patterns, content_patterns) in self.LOG_TYPE_PATTERNS.items():
            score = 0
            
            for pattern in name_patterns:
                if pattern in filename or pattern in file_stem:
                    score += 3
            
            if content_sample:
                for pattern in content_patterns:
                    if re.search(pattern, content_sample, re.IGNORECASE):
                        score += 2
            
            scores[log_type] = score
        
        max_score = max(scores.values())
        if max_score == 0:
            log_type = "unknown"
            confidence = 0.0
        else:
            log_type = max(scores, key=scores.get)
            confidence = min(scores[log_type] / 20.0, 1.0)
        
        return {
            "log_type": log_type,
            "confidence": confidence,
            "scores": scores,
            "file_name": Path(file_path).name
        }
    
    def _read_sample(self, file_path: str, max_lines: int = 1000) -> str:
        """读取文件内容样本"""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                lines = []
                for _ in range(max_lines):
                    line = f.readline()
                    if not line:
                        break
                    lines.append(line)
                return ''.join(lines)
        except Exception:
            return ""
    
    def get_type_description(self, log_type: str) -> str:
        """获取日志类型描述"""
        descriptions = {
            "trace": "分布式追踪日志",
            "api": "API访问日志",
            "prod": "生产环境应用日志",
            "syslog": "系统日志",
            "database": "数据库查询日志",
            "network": "网络流量日志",
            "access": "Web服务器访问日志",
            "application": "应用程序日志",
            "security": "安全认证日志",
            "unknown": "未知类型日志"
        }
        return descriptions.get(log_type, "未知类型")
