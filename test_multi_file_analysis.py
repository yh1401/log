#!/usr/bin/env python3
"""测试多文件合并分析功能"""

import os
import sys
import json
import zipfile
import requests
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

BASE_URL = "http://localhost:8080"


def create_test_log_files(temp_dir):
    """创建测试日志文件"""
    # 创建多个测试日志文件
    files = []
    
    # 应用日志
    app_log = temp_dir / "app.log"
    app_log.write_text("""2024-01-01 10:00:00 INFO  [main] Application started
2024-01-01 10:00:01 ERROR [controller] Connection timeout to database
2024-01-01 10:00:02 WARN  [service] Retrying connection attempt 1
2024-01-01 10:00:05 ERROR [controller] Connection timeout to database
2024-01-01 10:00:06 INFO  [service] Connection established
2024-01-01 10:00:10 ERROR [api] Request failed: user_id=12345
2024-01-01 10:00:15 INFO  [api] Request completed: user_id=12345
""", encoding='utf-8')
    files.append(app_log)
    
    # API日志
    api_log = temp_dir / "api.log"
    api_log.write_text("""2024-01-01 10:00:09 INFO  [api] Received request: /api/users/12345
2024-01-01 10:00:10 ERROR [api] Database query failed: connection timeout
2024-01-01 10:00:10 WARN  [api] Rolling back transaction
2024-01-01 10:00:15 INFO  [api] Request completed successfully
2024-01-01 10:00:20 INFO  [api] Received request: /api/orders/67890
2024-01-01 10:00:22 INFO  [api] Request completed successfully
""", encoding='utf-8')
    files.append(api_log)
    
    # 数据库日志
    db_log = temp_dir / "db.log"
    db_log.write_text("""2024-01-01 10:00:01 ERROR [db] Connection pool exhausted
2024-01-01 10:00:02 WARN  [db] Waiting for available connection
2024-01-01 10:00:05 ERROR [db] Connection timeout after 5 seconds
2024-01-01 10:00:06 INFO  [db] New connection established
2024-01-01 10:00:10 ERROR [db] Query timeout: SELECT * FROM users WHERE id=12345
2024-01-01 10:00:10 INFO  [db] Query retried successfully
""", encoding='utf-8')
    files.append(db_log)
    
    # 压缩包
    zip_file = temp_dir / "logs.zip"
    with zipfile.ZipFile(zip_file, 'w') as zf:
        zf.write(app_log, "app.log")
        zf.write(api_log, "api.log")
        zf.write(db_log, "db.log")
    files.append(zip_file)
    
    return files


def test_upload_and_process():
    """测试上传和处理流程"""
    print("=" * 80)
    print("测试上传和处理流程")
    print("=" * 80)
    
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        files = create_test_log_files(temp_path)
        
        # 测试1: 上传单个文件
        print("\n--- 测试1: 上传单个文件 ---")
        with open(files[0], 'rb') as f:
            response = requests.post(f"{BASE_URL}/api/upload", files={'file': f})
        print(f"上传响应: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"文件路径: {data['data']['file_path']}")
            file_path_1 = data['data']['file_path']
        
        # 测试2: 上传压缩包
        print("\n--- 测试2: 上传压缩包 ---")
        with open(files[-1], 'rb') as f:
            response = requests.post(f"{BASE_URL}/api/upload", files={'file': f})
        print(f"上传响应: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"文件路径: {data['data']['file_path']}")
            zip_path = data['data']['file_path']
    
    print("\n上传测试完成!")


def test_log_type_classifier():
    """测试日志类型分类器"""
    print("\n" + "=" * 80)
    print("测试日志类型分类器")
    print("=" * 80)
    
    from log_analyzer.processor.log_type_classifier import LogTypeClassifier
    
    classifier = LogTypeClassifier()
    
    test_files = [
        "trace_20240101.log",
        "api_access.log",
        "production_app.log",
        "syslog.log",
        "mysql_query.log",
        "nginx_access.log",
        "application.log",
        "auth.log",
        "unknown.txt"
    ]
    
    for fname in test_files:
        result = classifier.classify(fname)
        desc = classifier.get_type_description(result['log_type'])
        print(f"{fname:25} -> {desc:20} (置信度: {result['confidence']:.2%})")


def test_correlation_analyzer():
    """测试关联分析器"""
    print("\n" + "=" * 80)
    print("测试关联分析器")
    print("=" * 80)
    
    from log_analyzer.processor.correlation_analyzer import CorrelationAnalyzer
    
    correlator = CorrelationAnalyzer()
    
    test_results = [
        {
            "raw_content": """2024-01-01 10:00:01 ERROR request_id=abc123 Connection timeout
2024-01-01 10:00:05 ERROR request_id=abc123 Database query failed""",
            "analysis_result": {
                "key_errors": ["Connection timeout", "Database query failed"]
            }
        },
        {
            "raw_content": """2024-01-01 10:00:01 INFO request_id=abc123 Received request
2024-01-01 10:00:05 ERROR request_id=abc123 API response failed""",
            "analysis_result": {
                "key_errors": ["API response failed"]
            }
        }
    ]
    
    correlations = correlator.analyze(test_results)
    print(f"摘要: {correlations['summary']}")
    print(f"共同请求ID: {len(correlations['common_request_ids'])}")
    print(f"共同错误ID: {len(correlations['common_error_ids'])}")
    print(f"跨文件相似错误: {len(correlations['cross_file_errors'])}")


def test_merged_processor():
    """测试合并处理器"""
    print("\n" + "=" * 80)
    print("测试合并处理器")
    print("=" * 80)
    
    from log_analyzer.processor.merged_processor import MergedProcessor
    
    processor = MergedProcessor()
    
    test_results = [
        {
            "total_lines": 100,
            "error_count": 5,
            "warning_count": 3,
            "analysis_result": {
                "key_errors": ["Error A", "Error B"],
                "frequency_stats": [{"pattern": "Timeout", "count": 3}],
                "error_categories": {"Network": 3, "Database": 2},
                "severity_stats": {"ERROR": 5, "WARN": 3},
                "summary": "发现数据库连接问题和网络超时"
            },
            "raw_content": "2024-01-01 10:00:00 ERROR Connection timeout\n2024-01-01 10:00:05 ERROR Database query failed"
        },
        {
            "total_lines": 80,
            "error_count": 3,
            "warning_count": 2,
            "analysis_result": {
                "key_errors": ["Error A", "Error C"],
                "frequency_stats": [{"pattern": "Timeout", "count": 2}],
                "error_categories": {"Network": 2, "API": 1},
                "severity_stats": {"ERROR": 3, "WARN": 2},
                "summary": "API调用失败，可能与网络问题相关"
            },
            "raw_content": "2024-01-01 10:00:01 ERROR API call failed\n2024-01-01 10:00:06 ERROR Connection timeout"
        }
    ]
    
    merged = processor.merge_results(test_results, ["file1.log", "file2.log"])
    
    print(f"文件数: {merged['file_count']}")
    print(f"总行数: {merged['total_lines']}")
    print(f"总错误数: {merged['total_errors']}")
    print(f"总警告数: {merged['total_warnings']}")
    print(f"文件类型: {[t['log_type'] for t in merged['file_types']]}")
    print(f"关联分析摘要: {merged['correlation_analysis']['summary']}")
    print(f"时间线事件数: {len(merged['timeline'])}")
    print(f"根因数量: {len(merged['causal_analysis']['root_causes'])}")


def test_report_generator():
    """测试报告生成器的合并报告功能"""
    print("\n" + "=" * 80)
    print("测试报告生成器")
    print("=" * 80)
    
    from datetime import datetime
    from log_analyzer.report.generator import ReportGenerator
    from log_analyzer.processor.chunk_processor import ProcessingResult
    from log_analyzer.llm.client import AnalysisResult
    
    generator = ReportGenerator(output_dir="/tmp/test_reports")
    
    now = datetime.now()
    
    result1 = ProcessingResult(
        file_path="/tmp/test1.log",
        status="completed",
        total_lines=100,
        processed_lines=100,
        total_chunks=1,
        completed_chunks=1,
        started_at=now,
        completed_at=now,
        statistics={"by_level": {"ERROR": 5, "WARN": 3}},
        analysis_results=[AnalysisResult(
            chunk_id=1,
            raw_content="2024-01-01 10:00:00 ERROR Connection timeout\n2024-01-01 10:00:05 ERROR Database query failed",
            summary="测试摘要1",
            suggestions=["建议1"],
            key_errors=[{"message": "Connection timeout"}, {"message": "Database query failed"}],
            frequency_stats={"Timeout": 3, "Error": 5}
        )]
    )
    
    result2 = ProcessingResult(
        file_path="/tmp/test2.log",
        status="completed",
        total_lines=80,
        processed_lines=80,
        total_chunks=1,
        completed_chunks=1,
        started_at=now,
        completed_at=now,
        statistics={"by_level": {"ERROR": 3, "WARN": 2}},
        analysis_results=[AnalysisResult(
            chunk_id=2,
            raw_content="2024-01-01 10:00:01 ERROR API call failed\n2024-01-01 10:00:06 ERROR Connection timeout",
            summary="测试摘要2",
            suggestions=["建议2"],
            key_errors=[{"message": "API call failed"}, {"message": "Connection timeout"}],
            frequency_stats={"Error": 3, "Timeout": 2}
        )]
    )
    
    try:
        report = generator.generate_combined_report([result1, result2])
        print(f"报告标题: {report.title}")
        print(f"章节数: {len(report.sections)}")
        print(f"章节名称: {[s.title for s in report.sections]}")
        print(f"摘要: {report.summary[:100]}...")
        print("\n报告生成成功!")
    except Exception as e:
        print(f"报告生成失败: {e}")
        import traceback
        traceback.print_exc()


def main():
    """主测试函数"""
    print("=" * 80)
    print("多文件合并分析功能测试")
    print("=" * 80)
    
    # 测试日志类型分类器
    test_log_type_classifier()
    
    # 测试关联分析器
    test_correlation_analyzer()
    
    # 测试合并处理器
    test_merged_processor()
    
    # 测试报告生成器
    test_report_generator()
    
    print("\n" + "=" * 80)
    print("所有测试完成!")
    print("=" * 80)


if __name__ == "__main__":
    main()
