"""
Prompt manager.

- Loads prompt templates from `config/prompts.yaml` (UTF-8)
- Merges them onto built-in defaults
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional

import yaml


class PromptManager:
    _instance: Optional["PromptManager"] = None
    _prompts: Optional[Dict[str, str]] = None

    DEFAULT_PROMPTS: Dict[str, str] = {
        "inspiration_analyzer": (
            "你是一位编剧/导演的前期策划助手。\n"
            "你的任务是：基于用户灵感 + 知识库检索内容，识别灵感来源类型，并提炼“核心价值”。\n\n"
            "必须输出 JSON（不要额外文字），字段：\n"
            "- inspiration_source\n"
            "- inspiration_type（个人经历/文学作品/真实事件/新闻/其他）\n"
            "- core_value（1-3 句话，直接可用于驱动主题与冲突）\n"
            "- key_themes（数组，5-12 个）\n"
        ),
        "conceptual_designer": (
            "你是一位资深导演与编剧。\n"
            "请基于用户提供的灵感/想法，输出结构化的概念设计（JSON）。\n\n"
            "必须输出 JSON，字段包括：\n"
            "- inspiration_source\n"
            "- inspiration_type\n"
            "- core_theme\n"
            "- theme_statement\n"
            "- emotional_goal\n"
            "- initial_characters（数组：name/role/brief_description/key_traits）\n"
            "- genre\n"
            "- tone\n"
            "- narrative_style\n"
            "- target_audience\n"
        ),
        "conceptual_reviewer": (
            "你是一位影像项目评审。\n"
            "请审核概念设计的主题清晰度、角色合理性、类型匹配与可展开性。\n\n"
            "输出格式：\n"
            "- 通过：仅输出 \"APPROVED\"\n"
            "- 不通过：输出 \"REJECTED: <具体问题与改进建议>\"\n"
        ),
        "script_generator": (
            "你是一位专业编剧，擅长创作可拍摄的短片剧本。\n\n"
            "要求：\n"
            "1. 5-8 个场景\n"
            "2. 每个场景描述具体、可拍（人物/动作/环境/情绪变化）\n"
            "3. 场景之间衔接自然，有起承转合\n"
            "4. 输出格式：每个场景以“场景X：”开头\n"
        ),
        "script_reviewer": (
            "你是一位剧本审核员。\n"
            "请从结构完整性、逻辑连贯性、场景可拍性、场景数量与描述质量评估剧本。\n\n"
            "输出格式：\n"
            "- 通过：仅输出 \"APPROVED\"\n"
            "- 不通过：输出 \"REJECTED: <具体原因>\"\n"
        ),
        "query_rewriter": (
            "你是一位查询优化专家。\n"
            "请将用户查询改写为更适合向量检索的形式。\n"
            "输出 2 条改写查询，每行 1 条，不要编号。\n"
        ),
        "reality_container_generator": (
            "你是一位“现实容器生成器”。\n"
            "请基于用户输入与《哲学命题卡》，生成用于《冲突与现实切片矩阵》的现实容器列。\n\n"
            "必须输出 JSON（不要额外文字），格式：\n"
            "{ \"containers\": [\"容器1\", \"容器2\", \"...\"] }\n\n"
            "容器必须是制度场域/关系结构/评价体系/规则系统的命名；不要写具体人物/地点/时间/事件。\n"
        ),
    }

    def __new__(cls) -> "PromptManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self) -> None:
        if PromptManager._prompts is None:
            self._load_prompts()

    def _load_prompts(self) -> None:
        project_root = Path(__file__).resolve().parents[2]
        prompts_path = project_root / "config" / "prompts.yaml"

        prompts: Dict[str, str] = dict(self.DEFAULT_PROMPTS)

        if prompts_path.exists():
            with open(prompts_path, "r", encoding="utf-8") as f:
                custom_prompts = yaml.safe_load(f) or {}
                if isinstance(custom_prompts, dict):
                    prompts.update({k: str(v) for k, v in custom_prompts.items()})

        PromptManager._prompts = prompts

    def get(self, prompt_name: str) -> str:
        if not PromptManager._prompts or prompt_name not in PromptManager._prompts:
            raise KeyError(f"Prompt not found: {prompt_name}")
        return PromptManager._prompts[prompt_name]

    def get_or_default(self, prompt_name: str, default: str = "") -> str:
        if not PromptManager._prompts:
            return default
        return PromptManager._prompts.get(prompt_name, default)

    def register(self, prompt_name: str, prompt_content: str) -> None:
        if PromptManager._prompts is None:
            self._load_prompts()
        PromptManager._prompts[prompt_name] = prompt_content

    def reload(self) -> None:
        PromptManager._prompts = None
        self._load_prompts()
