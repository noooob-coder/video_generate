"""
配置管理器

单例模式，统一管理项目配置
支持多API源和模块级配置
"""
import os
import re
from typing import Dict, Any, Optional
from pathlib import Path
import yaml
from dotenv import load_dotenv


class ConfigManager:
    """
    配置管理器（单例模式）

    支持:
    - 多API源定义 (api_sources)
    - 模块级LLM配置 (modules)
    - 环境变量读取
    """

    _instance: Optional['ConfigManager'] = None
    _config: Optional[Dict[str, Any]] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if ConfigManager._config is None:
            self._load_config()

    def _load_config(self) -> None:
        """加载配置文件和环境变量"""
        project_root = self._get_project_root()

        # 加载.env文件
        env_path = project_root / ".env"
        if env_path.exists():
            load_dotenv(env_path)
        else:
            load_dotenv()

        # 加载config.yaml
        config_path = project_root / "config" / "config.yaml"
        if not config_path.exists():
            raise FileNotFoundError(f"配置文件不存在: {config_path}")

        with open(config_path, 'r', encoding='utf-8') as file:
            base_config = yaml.safe_load(file) or {}

        runtime_flags_path = project_root / "config" / "runtime_flags.yaml"
        if runtime_flags_path.exists():
            with open(runtime_flags_path, 'r', encoding='utf-8') as file:
                runtime_flags = yaml.safe_load(file) or {}
            base_config = self._deep_merge_dicts(base_config, runtime_flags)

        ConfigManager._config = base_config

    def _get_project_root(self) -> Path:
        return Path(__file__).parent.parent.parent

    @property
    def config(self) -> Dict[str, Any]:
        return ConfigManager._config

    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置项（支持点号分隔）

        Args:
            key: 配置键，如 'llm.model'
            default: 默认值
        """
        keys = key.split('.')
        value = ConfigManager._config

        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default

        return value

    def get_api_source(self, source_name: str) -> Dict[str, Any]:
        """
        获取指定API源的配置

        Args:
            source_name: API源名称，如 'openai', 'deepseek'

        Returns:
            包含 base_url 和 api_key 的字典
        """
        api_sources = self.get('api_sources', {})
        source_config = api_sources.get(source_name, {})

        if not source_config:
            raise ValueError(f"未找到API源配置: {source_name}")

        # 从环境变量获取API密钥
        api_key_env = source_config.get('api_key_env', '')
        if api_key_env and self._looks_like_api_key(api_key_env):
            raise ValueError(
                f"api_sources.{source_name}.api_key_env looks like an API key value. "
                f"Put the key in `.env` and set api_key_env to an environment variable name "
                f"(e.g., OPENAI_API_KEY)."
            )
        api_key = self.get_env(api_key_env) if api_key_env else None

        return {
            'base_url': source_config.get('base_url'),
            'api_key': api_key
        }

    def get_module_config(self, module_name: str) -> Dict[str, Any]:
        """
        获取模块的完整LLM配置

        Args:
            module_name: 模块名称，如 'script_generator', 'script_reviewer'

        Returns:
            完整的LLM配置字典，包含 model, temperature, max_tokens, base_url, api_key
        """
        modules = self.get('modules', {})
        module_config = modules.get(module_name, {})

        if not module_config:
            raise ValueError(f"未找到模块配置: {module_name}")

        # 获取API源配置
        source_name = module_config.get('source', 'openai')
        source_config = self.get_api_source(source_name)

        return {
            'model': module_config.get('model', 'gpt-4-turbo-preview'),
            'temperature': module_config.get('temperature', 0.7),
            'max_tokens': module_config.get('max_tokens', 2000),
            'base_url': source_config.get('base_url'),
            'api_key': source_config.get('api_key')
        }

    def get_env(self, key: str, default: str = None) -> Optional[str]:
        """获取环境变量"""
        return os.getenv(key, default)

    def _deep_merge_dicts(self, base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
        merged: Dict[str, Any] = dict(base or {})

        for key, value in (override or {}).items():
            current = merged.get(key)
            if isinstance(current, dict) and isinstance(value, dict):
                merged[key] = self._deep_merge_dicts(current, value)
                continue
            merged[key] = value

        return merged

    def _looks_like_api_key(self, value: str) -> bool:
        value = (value or "").strip()
        if not value:
            return False
        # Common OpenAI-style API key prefix.
        if value.startswith("sk-") and len(value) >= 20:
            return True
        # Generic guard: long high-entropy tokens should not be stored in config as env-var names.
        if len(value) >= 40 and re.fullmatch(r"[A-Za-z0-9_\-\.]+", value or ""):
            return True
        return False

    def reload(self) -> None:
        """重新加载配置"""
        ConfigManager._config = None
        self._load_config()
