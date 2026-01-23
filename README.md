# AI视频生成系统

## 项目概述

本项目是一个基于AI的自动化视频生成系统，使用LangChain框架整合多个AI模型，实现从灵感到视频的全流程生成。

**创作流程：**
```
Stage 1: 概念设计（灵感→主题→角色→类型）
    ↓
Stage 2: 剧本结构（待实现）
    ↓
Stage 3: 剧本撰写
    ↓
关键帧生成 → 运镜选择 → 视频生成
```

## 核心功能

### RAG检索增强生成模块
- **KnowledgeBase**: 向量知识库管理
  - 文档加载和切片
  - 向量索引构建和持久化
  - 相似度检索和分数过滤
- **RAGRetriever**: 高级检索接口
  - 为各阶段提供参考案例
  - 支持概念库、剧本库、角色库、运镜库等
- **DocumentLoader**: 文档加载器
  - 支持Markdown、TXT、PDF格式
- **EmbeddingManager**: 嵌入模型管理
  - 支持OpenAI Embeddings
  - 支持HuggingFace模型

### CRAG (Corrective RAG) 自适应检索
- **CRAGPipeline**: 端到端CRAG流程
  - 自动评估检索质量
  - 动态采取纠正措施
  - 内外部知识融合
- **QueryRewriter**: 查询优化
  - 智能查询重写
  - 同义词扩展
  - 复杂查询分解
- **RetrievalEvaluator**: 检索质量评估
  - 三级质量分类（GOOD/AMBIGUOUS/BAD）
  - 文档相关性判断
  - 智能文档过滤
- **KnowledgeFusion**: 知识融合
  - 多源知识整合
  - 自动去重排序
  - 混合上下文生成

### 概念知识库（哲学思想库）
- **ConceptualKnowledgeLoader**: 智能文档加载器
  - 按语义单元分块（概念、具象化、比较等）
  - 自动提取元数据（哲学家、思想流派、章节类型）
  - 区分理论用途和创作用途
- **ConceptualRetriever**: 智能检索器
  - 自动检测查询意图（概念解释/具象化/对比/创作应用）
  - 根据意图调整检索策略
  - 支持哲学家观点对比检索
  - 提供概念设计专用检索接口
- **已收录思想流派**:
  - 存在主义（克尔凯郭尔、海德格尔、萨特、加缪、波伏娃）
  - 虚无主义（尼采、齐奥朗）
  - 决定论与宿命论（斯宾诺莎、拉普拉斯）
  - 马克思主义 / 结构性压迫（马克思、阿尔都塞）
  - 福柯式权力视角（规训 / 监控）（福柯）
  - 精神分析（弗洛伊德、拉康）
  - 创伤叙事（赫尔曼、卡鲁斯）
  - 荒诞主义（加缪）
  - 斯多葛主义（爱比克泰德、马可·奥勒留）
  - 佛学（释迦牟尼、龙树）
  - 道家（老子、庄子）

### Stage 1: 概念设计阶段
- **ConceptualDesigner**: 基于用户灵感生成结构化概念设计
  - 灵感来源分析
  - 主题发展（核心主题、主题句、情感目标）
  - 角色初步设定（2-3个主要角色）
  - 类型确定（影片类型、基调、叙事方式）
  - 可选：RAG检索相关概念案例
- **ConceptualReviewer**: 审核概念设计质量
  - 主题清晰度、角色合理性、类型匹配度、创新性

### Stage 2: 剧本结构阶段（待实现）
- 角色详细设计
- 叙事结构搭建
- 场景表设计

### Stage 3: 剧本撰写阶段
- **ScriptGenerator**: 基于概念设计生成完整剧本
- **ScriptReviewer**: 审核剧本质量和可视化可行性

### 视频生成阶段

#### 关键帧生成模块
- **KeyframeGenerator**: 使用Stable Diffusion生成关键帧图像
- **KeyframeReviewer**: 审核关键帧一致性

#### 运镜选择模块
- **CameraSelector**: 智能选择运镜方式
- **CameraReviewer**: 审核运镜合理性
- 支持8种运镜方式（推镜头、拉镜头、平移等）

#### 视频生成模块
- **VideoGenerator**: 生成关键帧间的过渡视频
- **VideoReviewer**: 审核视频质量
- 支持视频片段合并

#### 主流程编排
- **VideoPipeline**: 整合所有模块的端到端流程
- 自动化审核与重试机制

## 项目结构

```
video_generate/
├── README.md                       # 项目说明
├── main.py                         # 主程序入口
├── requirements.txt                # 依赖列表
├── .env.example                    # 环境变量示例
├── config/
│   ├── config.yaml                # 配置文件（支持多API源）
│   └── prompts.yaml               # 提示词配置
├── docs/
│   ├── director_workflow.md       # 导演创作流程
│   ├── agent_workflow_design.md   # Agent实现方案
│   ├── rag_integration.md         # RAG集成设计
│   ├── crag_architecture.md       # CRAG架构设计
│   ├── crag_usage_examples.md     # CRAG使用示例
│   ├── workflow.md                # 工作流程详解
│   └── camera_movements.md        # 运镜方式库
├── scripts/
│   └── build_knowledge_base.py    # 知识库构建脚本
├── src/
│   ├── models.py                  # 数据模型
│   ├── core/                      # 核心模块
│   │   ├── config_manager.py     # 配置管理器（单例）
│   │   ├── llm_provider.py       # LLM提供者
│   │   └── prompt_manager.py     # 提示词管理器
│   ├── interfaces/                # 抽象接口
│   │   ├── llm_provider.py
│   │   ├── generator.py
│   │   └── reviewer.py
│   ├── rag/                       # RAG检索模块
│   │   ├── knowledge_base.py     # 知识库管理
│   │   ├── retriever.py          # RAG检索器
│   │   ├── document_loader.py    # 文档加载器
│   │   ├── embeddings.py         # 嵌入模型管理
│   │   ├── crag_pipeline.py      # CRAG主流程
│   │   ├── query_rewriter.py     # 查询重写器
│   │   ├── retrieval_evaluator.py # 检索质量评估
│   │   ├── knowledge_fusion.py   # 知识融合器
│   │   ├── conceptual_loader.py  # 概念知识库加载器
│   │   └── conceptual_retriever.py # 概念知识库检索器
│   ├── script_generator/          # 剧本生成模块
│   │   ├── stage1_conceptual/    # Stage 1: 概念设计
│   │   │   ├── designer.py       # ConceptualDesigner
│   │   │   └── reviewer.py       # ConceptualReviewer
│   │   ├── stage2_structure/     # Stage 2: 剧本结构（待实现）
│   │   └── stage3_script/        # Stage 3: 剧本撰写
│   │       ├── generator.py      # ScriptGenerator
│   │       ├── reviewer.py       # ScriptReviewer
│   │       └── script_parser.py  # ChineseScriptParser
│   ├── keyframe_generator/        # 关键帧生成
│   │   └── generator.py
│   ├── camera_selector/           # 运镜选择
│   │   └── selector.py
│   ├── video_generator/           # 视频生成
│   │   └── generator.py
│   ├── reviewers/                 # 其他审核模块
│   │   ├── keyframe_reviewer.py
│   │   ├── camera_reviewer.py
│   │   └── video_reviewer.py
│   └── pipeline/                  # 主流程编排
│       └── pipeline.py
├── data/                          # 数据目录
│   ├── knowledge_base/            # 知识库源文档
│   │   ├── conceptual/            # 概念设计知识库（哲学思想）
│   │   │   ├── _templates/        # 文档模板
│   │   │   └── existentialism/    # 存在主义
│   │   │       ├── _overview.md   # 思想流派总览
│   │   │       ├── kierkegaard.md # 克尔凯郭尔
│   │   │       ├── heidegger.md   # 海德格尔
│   │   │       ├── sartre.md      # 萨特
│   │   │       ├── camus.md       # 加缪
│   │   │       └── beauvoir.md    # 波伏娃
│   │   ├── scripts/              # 剧本参考库
│   │   ├── characters/           # 角色原型库
│   │   └── camera_techniques/    # 运镜技术库
│   └── vectorstore/               # 向量数据库（自动生成）
└── outputs/                       # 输出目录
    ├── scripts/                   # 剧本输出
    ├── keyframes/                 # 关键帧输出
    └── videos/                    # 视频输出
```

## 快速开始

### 1. 安装依赖

```bash
# 创建conda环境
conda create -n video_generate python=3.10
conda activate video_generate

# 安装依赖
pip install -r requirements.txt
```

### 2. 配置环境变量

复制 `.env.example` 为 `.env` 并填入API密钥：

```bash
cp .env.example .env
```

编辑 `.env` 文件：
```bash
# OpenAI API（或兼容的API）
OPENAI_API_KEY=your_api_key

# 其他API（可选）
DEEPSEEK_API_KEY=your_deepseek_key
LOCAL_API_KEY=ollama

# 图像生成API（可选）
STABILITY_API_KEY=your_stability_key
HUGGINGFACE_TOKEN=your_hf_token
```

### 3. 运行程序

```bash
python main.py
```

## 使用示例

### RAG知识库构建

```bash
# 构建概念设计案例库
python scripts/build_knowledge_base.py --type concept

# 构建剧本参考库
python scripts/build_knowledge_base.py --type script

# 构建所有知识库
python scripts/build_knowledge_base.py --type all
```

### 使用CRAG（推荐）

```python
from src.rag import CRAGPipeline

# 创建CRAG Pipeline
crag = CRAGPipeline(
    kb_name="concept",
    enable_query_rewrite=True,   # 启用查询重写
    enable_web_search=False      # 禁用Web搜索（可选）
)

# 执行智能检索
context, metadata = crag.retrieve(
    query="孤独老人的故事创意",
    top_k=5,
    verbose=True  # 查看详细流程
)

print(f"检索质量: {metadata['retrieval_quality']}")
print(f"内部文档数: {metadata['num_internal_docs']}")
print(f"外部文档数: {metadata['num_external_docs']}")

# 使用检索到的上下文
```

### 使用基础RAG

```python
from src.rag import RAGRetriever

# 创建检索器
retriever = RAGRetriever("concept")

# 检索相关案例
context = retriever.retrieve_and_format(
    query="孤独老人的故事",
    top_k=3,
    max_length=1000
)

# 将context传入生成器的提示词
```

### 使用概念知识库（哲学思想库）

```python
from src.rag import (
    ConceptualKnowledgeLoader,
    ConceptualRetriever,
    build_conceptual_knowledge_base
)

# 1. 构建知识库（首次运行）
build_conceptual_knowledge_base(
    source_path="data/knowledge_base/conceptual",
    kb_name="conceptual_design"
)

# 2. 初始化检索器
retriever = ConceptualRetriever(
    kb_name="conceptual_design",
    use_crag=True  # 使用CRAG增强检索
)

# 3. 为概念设计阶段获取结构化知识
knowledge = retriever.retrieve_for_concept_design(
    theme="孤独与自我认同",
    style="文艺片"
)
print(knowledge["philosophical_concepts"])  # 相关哲学概念
print(knowledge["visual_expressions"])      # 具象化表达
print(knowledge["creative_suggestions"])    # 创作建议

# 4. 特定查询（自动检测意图）
context, docs = retriever.retrieve(
    query="如何用视觉意象表达存在焦虑",
    top_k=5
)

# 5. 哲学家观点对比
comparison = retriever.compare_philosophers(
    philosophers=["萨特", "加缪"],
    dimension="自由观"
)
```

### 概念知识库结构

```
data/knowledge_base/conceptual/
├── _templates/                    # 文档模板
│   ├── thought_overview_template.md   # 思想流派模板
│   └── philosopher_template.md        # 哲学家观点模板
│
└── existentialism/                # 存在主义
    ├── _overview.md               # 思想总览
    ├── kierkegaard.md             # 克尔凯郭尔（焦虑、信仰飞跃）
    ├── heidegger.md               # 海德格尔（此在、向死而在）
    ├── sartre.md                  # 萨特（自由、自欺、凝视）
    ├── camus.md                   # 加缪（荒诞、反抗）
    └── beauvoir.md                # 波伏娃（第二性、处境）
```

### Stage 1: 概念设计

```python
from src.script_generator import ConceptualDesigner, ConceptualReviewer

# 创建设计器
designer = ConceptualDesigner()

# 基于灵感生成概念设计
user_inspiration = """
我想拍一个关于孤独老人的短片。
老人住在养老院，发现一张旧照片，决定寻找照片里的人...
"""

design = designer.design(user_inspiration)

# 审核概念设计
reviewer = ConceptualReviewer()
status, feedback = reviewer.review(design)

if status == "rejected":
    # 根据反馈优化
    design = designer.refine(design, feedback)

print(f"核心主题: {design.core_theme}")
print(f"主题句: {design.theme_statement}")
print(f"角色数量: {len(design.initial_characters)}")
```

### Stage 3: 剧本生成

```python
from src.script_generator import ScriptGenerator, ScriptReviewer

# 创建生成器
generator = ScriptGenerator()

# 生成剧本
script = generator.generate(theme="一个程序员的一天")

# 审核剧本
reviewer = ScriptReviewer()
status, feedback = reviewer.review(script)

if status == "rejected":
    # 根据反馈重新生成
    script = generator.regenerate_with_feedback(script, feedback)

print(f"场景数量: {len(script.scenes)}")
print(script.content)
```

### 完整流程

```python
from src.pipeline import VideoPipeline

# 创建流程
pipeline = VideoPipeline()

# 生成视频
final_video = pipeline.generate_video(
    theme="一个程序员的一天",
    style_prefix="cinematic, high quality, 4k"
)

print(f"视频已生成: {final_video.final_video_path}")
```

## 配置说明

### 多API源配置

编辑 `config/config.yaml`：

```yaml
# API源定义
api_sources:
  openai:
    base_url: "https://api.openai.com/v1"
    api_key_env: "OPENAI_API_KEY"

  deepseek:
    base_url: "https://api.deepseek.com/v1"
    api_key_env: "DEEPSEEK_API_KEY"

  local:
    base_url: "http://localhost:11434/v1"
    api_key_env: "LOCAL_API_KEY"

# 模块配置
modules:
  # Stage 1: 概念设计
  conceptual_designer:
    source: "openai"
    model: "gpt-5.2"
    temperature: 0.8
    max_tokens: 2000

  conceptual_reviewer:
    source: "openai"
    model: "gpt-5.2"
    temperature: 0.3
    max_tokens: 1000

  # Stage 3: 剧本生成
  script_generator:
    source: "openai"
    model: "gpt-5.2"
    temperature: 0.7
    max_tokens: 2000

  script_reviewer:
    source: "openai"
    model: "gpt-5.2"
    temperature: 0.3
    max_tokens: 500

# 审核配置
review:
  auto_approve: false  # 设为true跳过审核
  max_retry: 3

# RAG配置
rag:
  enabled: false              # 是否启用RAG
  embedding_model: "openai"   # openai / huggingface
  vector_store: "chroma"      # chroma / faiss
  chunk_size: 1000
  chunk_overlap: 200
  top_k: 5
  similarity_threshold: 0.7

# CRAG配置
crag:
  enabled: true

  query_rewrite:
    enabled: true
    max_rewrites: 2

  evaluation:
    good_threshold: 0.8       # 优质检索阈值
    bad_threshold: 0.5        # 低质检索阈值

  web_search:
    enabled: false            # Web搜索fallback
    engine: "duckduckgo"

  fusion:
    max_documents: 5
    deduplication: true
```

### 提示词自定义

编辑 `config/prompts.yaml` 自定义各模块的提示词。

## 技术栈

- **框架**: LangChain
- **LLM**: OpenAI GPT-4 / 兼容API（DeepSeek, 本地模型等）
- **RAG**: ChromaDB（向量数据库）+ OpenAI Embeddings
- **图像生成**: Stable Diffusion XL
- **视频处理**: OpenCV, FFmpeg
- **数据验证**: Pydantic
- **配置管理**: YAML + python-dotenv

## 工作流程

详细流程请参考：
- [导演创作流程](docs/director_workflow.md)
- [Agent实现方案](docs/agent_workflow_design.md)
- [工作流程详解](docs/workflow.md)
- [RAG使用手册](docs/rag_user_guide.md)
- [CRAG架构设计](docs/crag_architecture.md)

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│ Stage 1:     │     │ Stage 2:     │     │ Stage 3:     │
│ 概念设计     │ ──> │ 剧本结构     │ ──> │ 剧本撰写     │
│ + 审核       │     │ (待实现)     │     │ + 审核       │
└──────────────┘     └──────────────┘     └──────────────┘
        ↓
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│ 关键帧生成   │ ──> │ 运镜选择     │ ──> │ 视频生成     │
│ + 审核       │     │ + 审核       │     │ + 审核       │
└──────────────┘     └──────────────┘     └──────────────┘
```

## 设计原则

### SOLID原则
- **单一职责**: 每个类只负责一个功能
- **开闭原则**: 对扩展开放，对修改封闭
- **依赖反转**: 依赖接口而非具体实现

### 模块化设计
- 所有模块可独立使用
- 统一的接口抽象（IGenerator, IReviewer, ILLMProvider）
- 配置与代码分离

### 可扩展性
- 支持多API源动态切换
- 提示词外部化配置
- 支持自定义审核器和生成器

## 开发规范

### 项目约定

1. **版本控制**: 每次修改代码前从git pull，修改完成后提交到git
2. **框架**: 使用LangChain框架
3. **环境**: conda环境名为 `video_generate`
4. **测试**: 新代码先在 `test_code/` 中测试，验证后再添加到主目录
5. **文档**: 所有文档以Markdown格式保存在 `docs/` 目录
6. **编码**: 所有文件使用UTF-8编码
7. **同步**: 代码修改后及时更新README和相关文档

### SOLID设计原则

| 原则 | 说明 |
|------|------|
| **单一职责 (SRP)** | 一个类只负责一个功能或一组高度相关的功能 |
| **开闭原则 (OCP)** | 对扩展开放，对修改封闭 |
| **里氏替换 (LSP)** | 子类可以替换父类而不影响程序正确性 |
| **接口隔离 (ISP)** | 客户端不应被迫依赖它不使用的方法 |
| **依赖反转 (DIP)** | 依赖接口或抽象，而不是具体实现 |
| **迪米特法则 (LoD)** | 一个对象应尽量少地了解其他对象 |

### 代码编写规范

#### 核心原则

- **可读性优先**: 使用易懂的命名和结构
- **风格统一**: 遵循共同的规范
- **职责单一**: 函数和模块只做一件事
- **安全至上**: 从源头防范安全漏洞

#### 命名规范

```python
# 清晰有意义，避免缩写
user_authentication_service  # ✓
usr_auth_svc                 # ✗

# 接口使用 I 前缀
class IGenerator(ABC):
    pass

# 类名使用 PascalCase
class ConceptualDesigner:
    pass

# 方法和变量使用 snake_case
def generate_script(self):
    max_retry_count = 3
```

#### 代码格式

- **缩进**: 使用4个空格，禁止Tab
- **空行**: 合理使用空行分隔逻辑块
- **括号**: 成对书写，避免遗漏
- **每行**: 只做一件事，语句自占一行

#### 注释规范

```python
# ✓ 解释"为什么"
# 使用递归切片以保持段落完整性
text_splitter = RecursiveCharacterTextSplitter()

# ✗ 解释"做什么"（代码已经说明）
# 创建文本切片器
text_splitter = RecursiveCharacterTextSplitter()
```

#### 函数设计

- 参数不宜过多（< 5个）
- 避免布尔标志控制逻辑
- 保持小且单一职责
- 减少深层嵌套

### 设计原则

| 原则 | 说明 |
|------|------|
| **DRY** | 不要重复自己，使用抽象提取公共代码 |
| **封装变化** | 将可能变化的部分封装起来 |
| **组合优于继承** | 优先使用组合而非继承 |
| **面向接口编程** | 依赖接口而非具体实现 |
| **委托原则** | 将任务委托给专门的类处理 |

### 最小可用功能原则

1. 每次交付能解决一个具体问题的最小单元
2. 小步快跑，不断发布，依据反馈调整
3. 关注交付的价值，而非代码行数
4. 将大需求拆解为可独立测试的功能模块
5. 优先实现价值最大、风险最小的增量
6. 每个增量都应保持高质量

## 扩展功能

### 添加新的运镜方式

编辑 `docs/camera_movements.md`，添加新的运镜定义。

### 添加新的API源

在 `config/config.yaml` 的 `api_sources` 中添加：

```yaml
api_sources:
  custom_api:
    base_url: "https://your-api.com/v1"
    api_key_env: "CUSTOM_API_KEY"
```

### 集成专业视频生成API

在 `src/video_generator/generator.py` 的 `_generate_with_api` 方法中集成Runway, Pika Labs等API。

### 添加新的Stage

1. 在 `src/script_generator/` 创建 `stage2_structure/` 目录
2. 实现对应的Generator和Reviewer
3. 在主 `__init__.py` 中导出

## 开发指南

### 创建新的生成器

```python
from src.interfaces import IGenerator, ILLMProvider
from src.core import LangChainLLMProvider

class MyGenerator(IGenerator):
    def __init__(self, llm_provider: Optional[ILLMProvider] = None):
        self._llm_provider = llm_provider or LangChainLLMProvider("my_module")

    def generate(self, input_data):
        # 实现生成逻辑
        pass
```

### 创建新的审核器

```python
from src.interfaces import IReviewer
from src.models import ReviewStatus

class MyReviewer(IReviewer):
    def review(self, data) -> Tuple[ReviewStatus, str]:
        # 实现审核逻辑
        return ReviewStatus.APPROVED, "审核通过"
```

## 测试

```bash
# 测试Stage 1
python test_code/test_stage1.py

# 测试OpenAI配置
python test_code/test_openai_config.py
```

## 注意事项

1. **GPU需求**: 关键帧生成需要GPU支持（Stable Diffusion）
2. **API费用**: 使用OpenAI和Stability API会产生费用
3. **存储空间**: 生成的图像和视频会占用较大空间
4. **test_code目录**: 该目录不会提交到Git（已在.gitignore中）

## 当前进度

- [x] **RAG检索增强生成模块**
  - [x] KnowledgeBase（向量知识库）
  - [x] RAGRetriever（检索器）
  - [x] DocumentLoader（文档加载）
  - [x] EmbeddingManager（嵌入模型）
- [x] **CRAG (Corrective RAG)**
  - [x] CRAGPipeline（自适应检索流程）
  - [x] QueryRewriter（查询优化）
  - [x] RetrievalEvaluator（质量评估）
  - [x] KnowledgeFusion（知识融合）
- [x] **概念知识库（哲学思想库）**
  - [x] ConceptualKnowledgeLoader（智能分块加载器）
  - [x] ConceptualRetriever（意图感知检索器）
  - [x] 存在主义知识库
    - [x] 思想总览
    - [x] 克尔凯郭尔（焦虑、信仰飞跃、存在阶段）
    - [x] 海德格尔（此在、向死而在、技术座架）
    - [x] 萨特（自由、自欺、凝视）
    - [x] 加缪（荒诞、反抗、西西弗）
    - [x] 波伏娃（第二性、处境、模糊性）
- [x] **Stage 1: 概念设计阶段**
  - [x] ConceptualDesigner
  - [x] ConceptualReviewer
- [ ] **Stage 2: 剧本结构阶段**（待实现）
  - [ ] CharacterDesigner
  - [ ] StructureBuilder
  - [ ] SceneOutliner
- [x] **Stage 3: 剧本撰写阶段**
  - [x] ScriptGenerator
  - [x] ScriptReviewer
- [ ] **Stage 4-6: 视频生成阶段**（基础实现）
  - [ ] KeyframeGenerator
  - [ ] CameraSelector
  - [ ] VideoGenerator

## License

MIT License

## 贡献

欢迎提交Issue和Pull Request！
