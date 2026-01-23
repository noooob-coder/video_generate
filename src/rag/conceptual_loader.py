"""
概念知识库专用文档加载器

针对哲学概念知识库的结构化加载与智能分块
"""
import re
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from langchain_core.documents import Document


@dataclass
class ConceptChunk:
    """概念知识块"""
    content: str
    philosopher: str
    thought: str
    section: str
    concept_name: Optional[str] = None
    use_case: Optional[str] = None  # creative, theoretical, comparison


class ConceptualKnowledgeLoader:
    """概念知识库加载器"""

    # 章节标识符
    SECTION_PATTERNS = {
        "basic_info": r"^## 基本信息",
        "overview": r"^## 思想体系概述",
        "core_concept": r"^### 概念[一二三四五六七八九十\d]+：",
        "visualization": r"^(?:\*\*)?具象化表达",
        "classic_thesis": r"^### (?:命题|论题)[一二三四五六七八九十\d]+",
        "film_application": r"^## 影视化应用",
        "comparison": r"^## 与.+的比较",
        "criticism": r"^## 批评与局限",
        "reading": r"^## 延伸阅读",
        "tags": r"^## 标签"
    }

    def __init__(self, base_path: str):
        """
        初始化加载器

        Args:
            base_path: 知识库根目录路径
        """
        self.base_path = Path(base_path)

    def load_thought(self, thought_name: str) -> List[Document]:
        """
        加载某个思想流派的所有文档

        Args:
            thought_name: 思想流派名称（如 existentialism）

        Returns:
            Document列表
        """
        thought_path = self.base_path / thought_name
        if not thought_path.exists():
            raise ValueError(f"思想流派不存在: {thought_name}")

        documents = []

        # 加载概览文档
        overview_path = thought_path / "_overview.md"
        if overview_path.exists():
            docs = self._load_overview(overview_path, thought_name)
            documents.extend(docs)

        # 加载各哲学家文档
        for file_path in thought_path.glob("*.md"):
            if file_path.name.startswith("_"):
                continue
            philosopher_name = file_path.stem
            docs = self._load_philosopher(file_path, thought_name, philosopher_name)
            documents.extend(docs)

        return documents

    def _load_overview(self, file_path: Path, thought_name: str) -> List[Document]:
        """加载思想概览文档"""
        content = file_path.read_text(encoding="utf-8")
        documents = []

        # 整体概览作为一个文档
        documents.append(Document(
            page_content=content,
            metadata={
                "thought": thought_name,
                "doc_type": "overview",
                "source": str(file_path),
                "use_case": "theoretical"
            }
        ))

        # 提取核心概念表
        concept_table = self._extract_concept_table(content)
        if concept_table:
            documents.append(Document(
                page_content=concept_table,
                metadata={
                    "thought": thought_name,
                    "doc_type": "concept_index",
                    "section": "core_concepts",
                    "source": str(file_path)
                }
            ))

        # 提取具象化总览
        visualization = self._extract_section(content, "具象化总览")
        if visualization:
            documents.append(Document(
                page_content=visualization,
                metadata={
                    "thought": thought_name,
                    "doc_type": "visualization_overview",
                    "use_case": "creative",
                    "source": str(file_path)
                }
            ))

        return documents

    def _load_philosopher(
        self,
        file_path: Path,
        thought_name: str,
        philosopher_name: str
    ) -> List[Document]:
        """加载哲学家文档并智能分块"""
        content = file_path.read_text(encoding="utf-8")
        documents = []

        # 1. 基本信息块
        basic_info = self._extract_section(content, "基本信息")
        if basic_info:
            documents.append(Document(
                page_content=basic_info,
                metadata={
                    "thought": thought_name,
                    "philosopher": philosopher_name,
                    "section": "basic_info",
                    "source": str(file_path)
                }
            ))

        # 2. 思想体系概述块
        overview = self._extract_section(content, "思想体系概述")
        if overview:
            documents.append(Document(
                page_content=overview,
                metadata={
                    "thought": thought_name,
                    "philosopher": philosopher_name,
                    "section": "thought_overview",
                    "use_case": "theoretical",
                    "source": str(file_path)
                }
            ))

        # 3. 核心概念块（每个概念独立）
        concepts = self._extract_concepts(content)
        for concept_name, concept_content in concepts:
            # 概念理论部分
            documents.append(Document(
                page_content=concept_content,
                metadata={
                    "thought": thought_name,
                    "philosopher": philosopher_name,
                    "section": "core_concept",
                    "concept_name": concept_name,
                    "use_case": "theoretical",
                    "source": str(file_path)
                }
            ))

            # 具象化部分单独提取
            visualization = self._extract_visualization_from_concept(concept_content)
            if visualization:
                documents.append(Document(
                    page_content=f"概念「{concept_name}」的具象化表达：\n{visualization}",
                    metadata={
                        "thought": thought_name,
                        "philosopher": philosopher_name,
                        "section": "visualization",
                        "concept_name": concept_name,
                        "use_case": "creative",
                        "source": str(file_path)
                    }
                ))

        # 4. 影视化应用块
        film_app = self._extract_section(content, "影视化应用")
        if film_app:
            documents.append(Document(
                page_content=film_app,
                metadata={
                    "thought": thought_name,
                    "philosopher": philosopher_name,
                    "section": "film_application",
                    "use_case": "creative",
                    "source": str(file_path)
                }
            ))

        # 5. 比较块
        comparison = self._extract_comparison(content)
        if comparison:
            documents.append(Document(
                page_content=comparison,
                metadata={
                    "thought": thought_name,
                    "philosopher": philosopher_name,
                    "section": "comparison",
                    "use_case": "theoretical",
                    "source": str(file_path)
                }
            ))

        return documents

    def _extract_section(self, content: str, section_name: str) -> Optional[str]:
        """提取指定章节内容"""
        pattern = rf"^## {section_name}\s*\n(.*?)(?=^## |\Z)"
        match = re.search(pattern, content, re.MULTILINE | re.DOTALL)
        if match:
            return f"## {section_name}\n{match.group(1).strip()}"
        return None

    def _extract_concepts(self, content: str) -> List[Tuple[str, str]]:
        """提取所有核心概念"""
        concepts = []
        pattern = r"^### 概念[一二三四五六七八九十\d]+：(.+?)\n(.*?)(?=^### 概念|^## |\Z)"

        for match in re.finditer(pattern, content, re.MULTILINE | re.DOTALL):
            concept_name = match.group(1).strip()
            concept_content = f"### {concept_name}\n{match.group(2).strip()}"
            concepts.append((concept_name, concept_content))

        return concepts

    def _extract_visualization_from_concept(self, concept_content: str) -> Optional[str]:
        """从概念内容中提取具象化表达部分"""
        pattern = r"\*\*具象化表达\*\*[：:]\s*\n(.*?)(?=^---|\Z|^\*\*[^具])"
        match = re.search(pattern, concept_content, re.MULTILINE | re.DOTALL)
        if match:
            return match.group(1).strip()

        # 备用模式
        pattern2 = r"具象化表达[：:]?\s*\n(.*?)(?=^---|^##|^\*\*(?!视觉|人物|场景|象征)|\Z)"
        match2 = re.search(pattern2, concept_content, re.MULTILINE | re.DOTALL)
        if match2:
            return match2.group(1).strip()

        return None

    def _extract_concept_table(self, content: str) -> Optional[str]:
        """提取核心概念表格"""
        pattern = r"## 核心概念\s*\n(\|.*?\|[\s\S]*?)(?=^## |\Z)"
        match = re.search(pattern, content, re.MULTILINE)
        if match:
            return f"## 核心概念\n{match.group(1).strip()}"
        return None

    def _extract_comparison(self, content: str) -> Optional[str]:
        """提取比较章节"""
        pattern = r"^## 与.+的比较.*?\n(.*?)(?=^## |\Z)"
        match = re.search(pattern, content, re.MULTILINE | re.DOTALL)
        if match:
            return match.group(0).strip()
        return None

    def load_all(self) -> List[Document]:
        """加载所有思想流派的文档"""
        documents = []

        for thought_dir in self.base_path.iterdir():
            if thought_dir.is_dir() and not thought_dir.name.startswith("_"):
                docs = self.load_thought(thought_dir.name)
                documents.extend(docs)

        return documents


def build_conceptual_knowledge_base(
    source_path: str,
    kb_name: str = "conceptual_design"
) -> None:
    """
    构建概念设计知识库

    Args:
        source_path: 知识库源文件路径
        kb_name: 知识库名称
    """
    from .knowledge_base import KnowledgeBase

    # 加载文档
    loader = ConceptualKnowledgeLoader(source_path)
    documents = loader.load_all()

    print(f"加载了 {len(documents)} 个文档块")

    # 统计各类型文档数量
    stats = {}
    for doc in documents:
        section = doc.metadata.get("section", "unknown")
        stats[section] = stats.get(section, 0) + 1

    print("文档类型分布:")
    for section, count in sorted(stats.items()):
        print(f"  - {section}: {count}")

    # 构建知识库
    kb = KnowledgeBase(kb_name)
    kb.build_index(documents)

    print(f"知识库 '{kb_name}' 构建完成")


if __name__ == "__main__":
    build_conceptual_knowledge_base(
        source_path="data/knowledge_base/conceptual",
        kb_name="conceptual_design"
    )
