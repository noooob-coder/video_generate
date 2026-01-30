"""
Shared data models for the script-building pipeline.
"""

from __future__ import annotations

from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class ReviewStatus(str, Enum):
    """Review status for reviewable artifacts."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class CharacterConcept(BaseModel):
    """A lightweight character concept used in Stage 1 output."""

    name: str = Field(..., description="角色名称")
    role: str = Field(..., description="角色定位：主角/反角/配角")
    brief_description: str = Field(..., description="简要描述")
    key_traits: List[str] = Field(default_factory=list, description="关键特质")


class ConceptualDesign(BaseModel):
    """Structured concept design (Stage 1 output)."""

    inspiration_source: str = Field(..., description="灵感来源（原始输入/概述）")
    inspiration_type: str = Field(..., description="灵感类型：个人经历/文学作品/真实事件/新闻/其他")

    core_theme: str = Field(..., description="核心主题")
    theme_statement: str = Field(..., description="主题句（一句话概括）")
    emotional_goal: str = Field(..., description="希望带给观众的情感与思考")

    initial_characters: List[CharacterConcept] = Field(default_factory=list, description="初步角色设定")

    genre: str = Field(..., description="类型：剧情/喜剧/惊悚/科幻/其他")
    tone: str = Field(..., description="基调/风格")
    narrative_style: str = Field(..., description="叙事方式")

    target_audience: str = Field(..., description="目标观众")

    review_status: ReviewStatus = Field(default=ReviewStatus.PENDING, description="审核状态")
    review_feedback: Optional[str] = Field(default=None, description="审核反馈")


class Script(BaseModel):
    """Final script output (Stage 3)."""

    theme: str = Field(..., description="主题")
    content: str = Field(..., description="剧本文本")
    scenes: List[str] = Field(default_factory=list, description="解析得到的场景列表")
    review_status: ReviewStatus = Field(default=ReviewStatus.PENDING, description="审核状态")
    review_feedback: Optional[str] = Field(default=None, description="审核反馈")


class InspirationAnalysis(BaseModel):
    """Stage 1 - Inspiration source analysis output."""

    seed_sources: List[str] = Field(default_factory=list, description="seed 检索命中的 KB 文档相对路径")
    retrieved_sources: List[str] = Field(
        default_factory=list,
        description="改写查询检索命中的 KB 文档相对路径（可能跨多个思想框架）",
    )

    inspiration_source: str = Field(..., description="用户灵感原始输入（或概述）")
    inspiration_type: str = Field(..., description="个人经历/文学作品/真实事件/新闻/其他")
    core_value: str = Field(..., description="灵感的核心价值（可用于驱动主题与冲突）")
    key_themes: List[str] = Field(default_factory=list, description="可检索/可创作的关键词")
    rewritten_queries: List[str] = Field(default_factory=list, description="用于知识库检索的改写查询")
    retrieved_context: str = Field(default="", description="检索到的参考上下文（已截断/合并）")


class PhilosophicalPropositionCard(BaseModel):
    """Deliverable 1: 1-page philosophical proposition card."""

    assertion: str = Field(..., description="主张（1句）")
    counter_assertion: str = Field(..., description="反主张（1句）")
    dilemma: str = Field(..., description="困境（1句）")
    dramatic_question: str = Field(..., description="戏剧问题（1句）")
    theme_keywords: List[str] = Field(..., description="主题关键词（5–10个）")


class ConflictRealitySliceRow(BaseModel):
    """One row in Deliverable 2 matrix."""

    value_conflict: str = Field(..., description="由命题拆分出的价值冲突（1句）")
    scenes_by_container: Dict[str, str] = Field(
        default_factory=dict,
        description="按现实容器分类的“现实切片（概念层）”（每格1句）",
    )


class ConflictRealitySliceMatrix(BaseModel):
    """Deliverable 2: 1-page conflict & reality slice matrix."""

    containers: List[str] = Field(..., description="现实容器列（如 家庭/医院/公司/司法/战争/学校/移民）")
    rows: List[ConflictRealitySliceRow] = Field(..., description="矩阵行（3–6条价值冲突）")
