# 剧本创作工作流

## 整体架构

```
用户输入(灵感/主题)
        │
        ▼
┌───────────────────────────────────────────────────────────┐
│                    Stage 1: 概念设计                       │
│  ┌─────────────────┐      ┌─────────────────┐            │
│  │ConceptualDesigner│ ←──→ │ConceptualReviewer│            │
│  └─────────────────┘      └─────────────────┘            │
│         ↓                                                 │
│  ConceptualDesign (灵感来源/主题/角色/类型)                │
└───────────────────────────────────────────────────────────┘
        │
        ▼
┌───────────────────────────────────────────────────────────┐
│              Stage 2: 剧本结构 [待实现]                    │
│  CharacterDesigner → StructureBuilder → SceneOutliner     │
└───────────────────────────────────────────────────────────┘
        │
        ▼
┌───────────────────────────────────────────────────────────┐
│                    Stage 3: 剧本撰写                       │
│  ┌─────────────────┐      ┌─────────────────┐            │
│  │  ScriptGenerator │ ←──→ │  ScriptReviewer  │            │
│  └─────────────────┘      └─────────────────┘            │
│         ↓                                                 │
│  Script (完整剧本内容)                                     │
└───────────────────────────────────────────────────────────┘
        │
        ▼
    （后续视频生成流程已移除）
```

---

## Stage 1: 概念设计（已实现 ✅）

### 目标

将用户的模糊灵感转化为结构化的概念设计，包括主题、角色和类型定位。

### 组件

| 组件 | 文件 | 功能 |
|------|------|------|
| ConceptualDesigner | `src/script_generator/stage1_conceptual/designer.py` | 生成概念设计 |
| ConceptualReviewer | `src/script_generator/stage1_conceptual/reviewer.py` | 审核概念设计 |

### 输入

用户提供的灵感描述，例如：
```
我想拍一个关于孤独老人的短片。
老人住在养老院，发现一张旧照片，决定寻找照片里的人...
```

### 输出 (ConceptualDesign)

```yaml
# 灵感来源
inspiration_source: "真实事件启发"
inspiration_type: "真实事件"

# 主题发展
core_theme: "孤独与寻找"
theme_statement: "孤独不是老年的宿命，而是等待被打破的沉默"
emotional_goal: "引发观众对老年群体孤独问题的关注和思考"

# 角色初步设定
initial_characters:
  - name: "王大爷"
    role: "主角"
    brief_description: "75岁独居老人，性格倔强但内心渴望陪伴"
    key_traits: ["倔强", "善良", "孤独"]
  - name: "李奶奶"
    role: "配角"
    brief_description: "68岁，丧偶多年，善于倾听"
    key_traits: ["温柔", "理解", "共鸣"]

# 类型确定
genre: "剧情"
tone: "温情治愈"
narrative_style: "线性叙事，穿插回忆"
target_audience: "关注老年群体的中青年观众"

# 审核状态
review_status: "approved"
```

### 工作流程

```
1. 用户输入灵感
       ↓
2. ConceptualDesigner.design(inspiration)
       ↓
3. 生成 ConceptualDesign
       ↓
4. ConceptualReviewer.review(design)
       ↓
   ┌─── approved ───→ 进入Stage 2
   │
   └─── rejected ───→ ConceptualDesigner.refine(design, feedback)
                              ↓
                      返回步骤 4（最多3次）
```

### 使用示例

```python
from src.script_generator import ConceptualDesigner, ConceptualReviewer

# 创建组件
designer = ConceptualDesigner()
reviewer = ConceptualReviewer()

# 用户灵感
inspiration = "我想拍一个关于孤独老人的短片..."

# 生成概念设计
design = designer.design(inspiration)

# 审核
status, feedback = reviewer.review(design)

if status == "rejected":
    design = designer.refine(design, feedback)
```

### 可选：RAG增强

```python
from src.rag import CRAGPipeline

# 使用CRAG检索参考案例
crag = CRAGPipeline("concept", enable_query_rewrite=True)
context, metadata = crag.retrieve(inspiration, top_k=3)

# 将参考案例传入设计器
design = designer.design_with_context(inspiration, context)
```

---

## Stage 2: 剧本结构（待实现 ⏳）

### 目标

将概念设计展开为完整的剧本结构，包括详细角色、叙事结构和场景表。

### 规划组件

| 组件 | 功能 | 状态 |
|------|------|------|
| CharacterDesigner | 详细角色设计（目标/困境/弧光） | 待实现 |
| StructureBuilder | 叙事结构搭建（三幕式/节奏点） | 待实现 |
| SceneOutliner | 场景表设计（场景/地点/冲突） | 待实现 |

### 预期输入

Stage 1 输出的 ConceptualDesign

### 预期输出

```yaml
# 详细角色
characters:
  - name: "王大爷"
    external_goal: "找到照片中的人"
    internal_goal: "获得内心平静，不再孤独"
    desire: "被家人认可和陪伴"
    dilemma: "找到真相意味着面对痛苦的过去"
    arc: "从逃避孤独到接受并寻找连接"
    backstory: "退休教师，妻子去世后搬入养老院..."

# 叙事结构
structure:
  type: "三幕式"
  beats:
    - name: "开场"
      description: "王大爷在养老院的日常"
    - name: "诱因事件"
      description: "发现一张神秘照片"
    - name: "第一转折"
      description: "决定追查照片来源"
    # ...

# 场景表
scenes:
  - id: 1
    location: "养老院走廊"
    time: "清晨"
    characters: ["王大爷", "护工"]
    purpose: "建立主角日常状态"
    conflict: "记忆模糊带来的不安"
    mood: "平静中带着忧郁"
```

---

## Stage 3: 剧本撰写（已实现 ✅）

### 目标

生成完整的剧本内容，包括场景描述、对白和动作指示。

### 组件

| 组件 | 文件 | 功能 |
|------|------|------|
| ScriptGenerator | `src/script_generator/stage3_script/generator.py` | 生成剧本 |
| ScriptReviewer | `src/script_generator/stage3_script/reviewer.py` | 审核剧本 |
| ChineseScriptParser | `src/script_generator/stage3_script/script_parser.py` | 剧本解析 |

### 输入

主题或Stage 2的结构化输出

### 输出 (Script)

```yaml
theme: "孤独老人寻找照片中人"
content: |
  场景一：养老院走廊 - 清晨

  【画面】阳光透过走廊的窗户洒进来，王大爷缓步走过。

  王大爷：（自言自语）又是新的一天...

  护工小张从身后走来。

  小张：王大爷，早饭好了，今天有您爱吃的豆浆油条。

  王大爷：（点头）好，这就去。

  场景二：王大爷房间 - 上午
  ...

scenes:
  - "场景一：养老院走廊 - 清晨"
  - "场景二：王大爷房间 - 上午"
  - ...

review_status: "approved"
```

### 工作流程

```
1. 输入主题/结构
       ↓
2. ScriptGenerator.generate(theme)
       ↓
3. 生成 Script
       ↓
4. ScriptReviewer.review(script)
       ↓
   ┌─── approved ───→ 输出剧本
   │
   └─── rejected ───→ ScriptGenerator.regenerate_with_feedback(script, feedback)
                              ↓
                      返回步骤 4（最多3次）
```

### 使用示例

```python
from src.script_generator import ScriptGenerator, ScriptReviewer

# 创建组件
generator = ScriptGenerator()
reviewer = ScriptReviewer()

# 生成剧本
script = generator.generate(theme="孤独老人寻找照片中人")

# 审核
status, feedback = reviewer.review(script)

if status == "rejected":
    script = generator.regenerate_with_feedback(script, feedback)
```

---

## 数据模型

### ConceptualDesign (Stage 1输出)

```python
class ConceptualDesign(BaseModel):
    # 灵感来源
    inspiration_source: str      # 灵感来源
    inspiration_type: str        # 灵感类型

    # 主题发展
    core_theme: str              # 核心主题
    theme_statement: str         # 主题句
    emotional_goal: str          # 情感目标

    # 角色初步设定
    initial_characters: List[CharacterConcept]

    # 类型确定
    genre: str                   # 影片类型
    tone: str                    # 基调/风格
    narrative_style: str         # 叙事方式
    target_audience: str         # 目标观众

    # 审核
    review_status: ReviewStatus
    review_feedback: Optional[str]
```

### Script (Stage 3输出)

```python
class Script(BaseModel):
    theme: str                   # 主题
    content: str                 # 剧本内容
    scenes: List[str]            # 场景列表
    review_status: ReviewStatus
    review_feedback: Optional[str]
```

---

## 完整流程示例

```python
from src.script_generator import (
    ConceptualDesigner, ConceptualReviewer,
    ScriptGenerator, ScriptReviewer
)
from src.rag import CRAGPipeline

# ========== Stage 1: 概念设计 ==========

# 1.1 准备RAG（可选）
crag = CRAGPipeline("concept", enable_query_rewrite=True)

# 1.2 用户输入
user_inspiration = """
我想拍一个关于孤独老人的短片。
老人住在养老院，发现一张旧照片，决定寻找照片里的人...
"""

# 1.3 检索参考案例（可选）
context, _ = crag.retrieve(user_inspiration, top_k=3)

# 1.4 生成概念设计
concept_designer = ConceptualDesigner()
concept = concept_designer.design(user_inspiration)

# 1.5 审核
concept_reviewer = ConceptualReviewer()
status, feedback = concept_reviewer.review(concept)

if status == "rejected":
    concept = concept_designer.refine(concept, feedback)

print(f"Stage 1 完成: {concept.core_theme}")

# ========== Stage 2: 剧本结构 [待实现] ==========

# TODO: CharacterDesigner, StructureBuilder, SceneOutliner

# ========== Stage 3: 剧本撰写 ==========

# 3.1 生成剧本
script_generator = ScriptGenerator()
script = script_generator.generate(theme=concept.theme_statement)

# 3.2 审核
script_reviewer = ScriptReviewer()
status, feedback = script_reviewer.review(script)

if status == "rejected":
    script = script_generator.regenerate_with_feedback(script, feedback)

print(f"Stage 3 完成: {len(script.scenes)} 个场景")
print(script.content)
```

---

## 当前实现状态

| Stage | 组件 | 状态 | 文件位置 |
|-------|------|------|----------|
| **Stage 1** | ConceptualDesigner | ✅ 已实现 | `stage1_conceptual/designer.py` |
|             | ConceptualReviewer | ✅ 已实现 | `stage1_conceptual/reviewer.py` |
| **Stage 2** | CharacterDesigner | ⏳ 待实现 | - |
|             | StructureBuilder | ⏳ 待实现 | - |
|             | SceneOutliner | ⏳ 待实现 | - |
| **Stage 3** | ScriptGenerator | ✅ 已实现 | `stage3_script/generator.py` |
|             | ScriptReviewer | ✅ 已实现 | `stage3_script/reviewer.py` |
|             | ChineseScriptParser | ✅ 已实现 | `stage3_script/script_parser.py` |
| **RAG** | CRAGPipeline | ✅ 已实现 | `src/rag/crag_pipeline.py` |
|         | KnowledgeBase | ✅ 已实现 | `src/rag/knowledge_base.py` |

---

## 下一步开发计划

### 优先级1: Stage 2 核心组件

1. **CharacterDesigner**: 将初步角色扩展为详细角色设计
2. **StructureBuilder**: 构建叙事结构和节奏点
3. **SceneOutliner**: 生成场景表

### 优先级2: 流程串联

1. Stage 1 → Stage 2 的数据传递
2. Stage 2 → Stage 3 的数据传递
3. 端到端测试

### 优先级3: RAG集成

1. 为Stage 2组件添加RAG支持
2. 构建更多知识库（角色原型库、叙事结构库等）

---

## 相关文档

- [导演创作流程](director_workflow.md)
- [Agent实现方案](agent_workflow_design.md)
- [RAG使用手册](rag_user_guide.md)
- [CRAG架构设计](crag_architecture.md)
