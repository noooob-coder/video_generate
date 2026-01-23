"""
概念设计器

Stage 1: 从灵感到概念设计
遵循SOLID原则：
- 单一职责：只负责概念设计生成
- 依赖反转：依赖接口而非具体实现
"""
from typing import Optional
import json
from langchain_core.messages import SystemMessage, HumanMessage

from ...interfaces import ILLMProvider
from ...models import ConceptualDesign, CharacterConcept, ReviewStatus
from ...core import PromptManager, LangChainLLMProvider


class ConceptualDesigner:
    """概念设计器（Stage1）"""

    def __init__(self, llm_provider: Optional[ILLMProvider] = None):
        """
        初始化概念设计器

        Args:
            llm_provider: LLM提供者（可选，默认使用conceptual_designer配置）
        """
        self._llm_provider = llm_provider or LangChainLLMProvider("conceptual_designer")
        self._prompt_manager = PromptManager()

        print(f"  {self._llm_provider.get_model_info()}")

    def design(self, user_input: str) -> ConceptualDesign:
        """
        基于用户输入生成概念设计

        Args:
            user_input: 用户的灵感/想法描述

        Returns:
            ConceptualDesign对象
        """
        system_prompt = self._prompt_manager.get("conceptual_designer")

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=f"用户灵感/想法：\n{user_input}\n\n请分析并生成概念设计。")
        ]

        response = self._llm_provider.invoke(messages)
        return self._parse_response(response, user_input)

    def refine(self, design: ConceptualDesign, feedback: str) -> ConceptualDesign:
        """
        根据反馈优化概念设计（使用多轮对话）

        Args:
            design: 当前概念设计
            feedback: 审核反馈

        Returns:
            优化后的ConceptualDesign对象
        """
        system_prompt = self._prompt_manager.get("conceptual_designer")

        # 使用多轮对话API
        self._llm_provider.set_system_message(SystemMessage(content=system_prompt))

        # 第一轮：提供当前设计
        current_design_text = self._format_design(design)
        self._llm_provider.chat(
            HumanMessage(content=f"当前概念设计：\n{current_design_text}")
        )

        # 第二轮：根据反馈改进
        response = self._llm_provider.chat(
            HumanMessage(content=f"审核反馈：{feedback}\n\n请根据反馈优化概念设计。")
        )

        # 清空历史
        self._llm_provider.clear_history()

        return self._parse_response(response, design.inspiration_source)

    def _parse_response(self, response: str, original_input: str) -> ConceptualDesign:
        """
        解析LLM响应为ConceptualDesign对象

        Args:
            response: LLM响应
            original_input: 原始用户输入

        Returns:
            ConceptualDesign对象
        """
        try:
            # 尝试解析JSON格式
            data = json.loads(response)

            # 解析角色概念
            characters = []
            for char_data in data.get("initial_characters", []):
                characters.append(CharacterConcept(
                    name=char_data.get("name", "未命名"),
                    role=char_data.get("role", "配角"),
                    brief_description=char_data.get("brief_description", ""),
                    key_traits=char_data.get("key_traits", [])
                ))

            return ConceptualDesign(
                inspiration_source=data.get("inspiration_source", original_input),
                inspiration_type=data.get("inspiration_type", "其他"),
                core_theme=data.get("core_theme", ""),
                theme_statement=data.get("theme_statement", ""),
                emotional_goal=data.get("emotional_goal", ""),
                initial_characters=characters,
                genre=data.get("genre", "剧情"),
                tone=data.get("tone", ""),
                narrative_style=data.get("narrative_style", ""),
                target_audience=data.get("target_audience", ""),
                review_status=ReviewStatus.PENDING
            )

        except json.JSONDecodeError:
            # 如果无法解析JSON，提取关键信息
            return self._fallback_parse(response, original_input)

    def _fallback_parse(self, response: str, original_input: str) -> ConceptualDesign:
        """
        备用解析方法（当JSON解析失败时）

        Args:
            response: LLM响应
            original_input: 原始输入

        Returns:
            ConceptualDesign对象
        """
        # 简单的文本解析逻辑
        lines = response.strip().split('\n')

        return ConceptualDesign(
            inspiration_source=original_input,
            inspiration_type="其他",
            core_theme="待完善",
            theme_statement=response[:200],
            emotional_goal="待完善",
            initial_characters=[],
            genre="剧情",
            tone="待完善",
            narrative_style="待完善",
            target_audience="待完善",
            review_status=ReviewStatus.PENDING
        )

    def _format_design(self, design: ConceptualDesign) -> str:
        """
        将ConceptualDesign格式化为文本

        Args:
            design: 概念设计对象

        Returns:
            格式化的文本
        """
        text = f"""
## 灵感来源
- 来源：{design.inspiration_source}
- 类型：{design.inspiration_type}

## 主题发展
- 核心主题：{design.core_theme}
- 主题句：{design.theme_statement}
- 情感目标：{design.emotional_goal}

## 角色初步设定
"""
        for char in design.initial_characters:
            text += f"\n### {char.name}（{char.role}）\n"
            text += f"- 描述：{char.brief_description}\n"
            text += f"- 特质：{', '.join(char.key_traits)}\n"

        text += f"""
## 类型确定
- 类型：{design.genre}
- 基调：{design.tone}
- 叙事方式：{design.narrative_style}

## 目标定位
- 目标观众：{design.target_audience}
"""
        return text.strip()
