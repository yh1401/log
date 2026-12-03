from dataclasses import dataclass, field, fields
from typing import List, Optional, Dict, Any
import json
import os

@dataclass
class PathsConfig:
    upload_dir: str = "uploads"
    report_dir: str = "reports"
    checkpoint_dir: str = "checkpoints"
    log_dir: str = "logs"
    task_dir: str = "tasks"
    # config.json 中的实际字段
    error_log_dir: str = ""
    output_dir: str = ""
    user_data_dir: str = ""

@dataclass
class LoggingConfig:
    level: str = "INFO"
    max_size_mb: int = 100
    max_files: int = 10
    retention_days: int = 10
    # config.json 中的实际字段
    log_level: str = "INFO"
    log_format: str = ""
    enable_file_logging: bool = True

@dataclass
class ProcessingConfig:
    chunk_size: int = 10000
    max_retries: int = 3
    retry_delay: float = 1.0
    batch_size: int = 100
    checkpoint_interval: int = 1000
    enable_checkpoint: bool = True
    max_workers: int = 4
    merge_threshold: float = 0.8
    task_timeout_minutes: int = 20
    task_timeout_check_interval: int = 60

@dataclass
class LLMConfig:
    api_url: str = ""
    model_name: str = "gpt-4"
    api_key: str = ""
    backup_model: str = ""
    model: str = "gpt-4"
    max_tokens: int = 4096
    temperature: float = 0.1
    timeout: int = 60
    max_retries: int = 3

@dataclass
class SecurityConfig:
    secret_key: str = "your-secret-key-here"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    # config.json 中的实际字段
    allowed_users: List[str] = field(default_factory=list)
    max_file_size_mb: int = 500
    max_files_per_request: int = 10

@dataclass
class ServerPathConfig:
    root_dir: str = "/var/log"
    allowed_extensions: List[str] = field(default_factory=lambda: [".log", ".txt"])
    # config.json 中的实际字段
    allowed_directories: List[str] = field(default_factory=list)
    max_paths: int = 5

@dataclass
class AppConfig:
    paths: PathsConfig = field(default_factory=PathsConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    processing: ProcessingConfig = field(default_factory=ProcessingConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    server_path: ServerPathConfig = field(default_factory=ServerPathConfig)
    app: Dict[str, Any] = field(default_factory=dict)

_settings: Optional[AppConfig] = None

def get_settings() -> AppConfig:
    global _settings
    if _settings is None:
        _settings = init_settings()
    return _settings

def _build_section(cls, data: Any):
    """按 dataclass 字段过滤配置项，忽略 config.json 中多余字段。"""
    if not isinstance(data, dict):
        return cls()
    names = {f.name for f in fields(cls)}
    return cls(**{k: v for k, v in data.items() if k in names})

def init_settings() -> AppConfig:
    config_path = os.path.join(os.path.dirname(__file__), "config.json")
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                config_data = json.load(f)
            cfg = AppConfig(
                paths=_build_section(PathsConfig, config_data.get("paths")),
                logging=_build_section(LoggingConfig, config_data.get("logging")),
                processing=_build_section(ProcessingConfig, config_data.get("processing")),
                llm=_build_section(LLMConfig, config_data.get("llm")),
                security=_build_section(SecurityConfig, config_data.get("security")),
                server_path=_build_section(ServerPathConfig, config_data.get("server_path")),
                app=config_data.get("app") or {},
            )
            # 兼容旧字段 model
            if not config_data.get("llm", {}).get("model"):
                cfg.llm.model = cfg.llm.model_name
            return cfg
        except Exception as e:
            print(f"Failed to load config: {e}")
    return AppConfig()

def load_llm_config() -> LLMConfig:
    """返回 LLMConfig 对象（LLMClient 依赖 api_url / model_name 属性）。"""
    return get_settings().llm

Settings = AppConfig
