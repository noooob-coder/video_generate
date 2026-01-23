# Agent实现方案：导演创作流程自动化

## 流程概览

```
用户输入(主题/灵感)
    ↓
[Phase 1] 主题分析 → 故事梗概
    ↓
[Phase 2] 角色设计 → 叙事结构 → 场景表
    ↓
[Phase 3] 剧本生成 → 剧本审核 → 修改优化
    ↓
[Phase 4] 视觉化设计 → 分镜脚本
```

---

## Phase 1: 前期策划（主题到故事）

### Step 1: 主题分析Agent (ThemeAnalyzer)

**输入：** 用户提供的灵感/主题/一句话描述

**Agent任务：**
- 提炼核心主题句
- 确定基调（写实/黑色幽默/诗性等）
- 明确核心冲突方向
- 定义目标观众情绪

**输出：**
```yaml
theme:
  core_statement: "孤独是无法逃离的人生状态"
  tone: "诗性现实主义"
  conflict_direction: "内心挣扎与外部压力"
  audience_takeaway: "共鸣与反思"
```

**审核点：** 主题是否清晰、是否有表达价值

---

### Step 2: 素材研究Agent (ResearchAgent)

**输入：** 主题分析结果

**Agent任务：**
- 搜索相关背景资料（可接入WebSearch）
- 收集类似题材的参考作品
- 提取可用的真实细节
- 建立故事的现实依据

**输出：**
```yaml
research:
  background_info: [...]
  reference_works: [...]
  real_details: [...]
  credibility_notes: [...]
```

**审核点：** 素材是否支撑主题、是否有深度

---

### Step 3: 故事梗概Agent (StoryPremiseGenerator)

**输入：** 主题分析 + 素材研究

**Agent任务：**
- 生成一句话故事
- 建立故事世界观
- 确定时空背景
- 选择叙事视角

**输出：**
```yaml
premise:
  one_liner: "一个失去记忆的老人，因为一张照片，不得不面对被遗忘的过去，最终与自己和解。"
  world_setting: "现代都市，养老院"
  time_span: "一周"
  narrative_pov: "第三人称限制视角"
```

**审核点：** 故事是否完整、是否有吸引力

---

## Phase 2: 剧本结构设计

### Step 4: 角色设计Agent (CharacterDesigner)

**输入：** 故事梗概

**Agent任务：**
- 设计主角/反角/配角
- 定义人物目标（外部+内部）
- 设计欲望与困境
- 规划角色弧光

**输出：**
```yaml
characters:
  - name: "李明"
    role: "主角"
    external_goal: "找回记忆"
    internal_goal: "获得内心平静"
    desire: "被家人认可"
    dilemma: "记忆恢复意味着面对痛苦"
    arc: "从逃避到接受"
    backstory: "..."
```

**审核点：** 角色是否立体、弧光是否合理

---

### Step 5: 叙事结构Agent (StructureBuilder)

**输入：** 故事梗概 + 角色设计

**Agent任务：**
- 选择叙事结构（三幕式/五幕式/多线等）
- 设计关键节奏节点
- 安排情节转折

**输出：**
```yaml
structure:
  type: "三幕式"
  beats:
    - name: "开场"
      description: "李明在养老院的日常"
    - name: "诱因事件"
      description: "发现一张神秘照片"
    - name: "第一转折"
      description: "决定追查照片来源"
    - name: "中点"
      description: "发现照片中的人是自己的女儿"
    - name: "第二转折"
      description: "记忆开始恢复，伴随痛苦"
    - name: "高潮"
      description: "与女儿重逢，面对过去"
    - name: "结局"
      description: "选择接受，获得平静"
```

**审核点：** 结构是否稳固、节奏是否合理

---

### Step 6: 场景表Agent (SceneOutliner)

**输入：** 叙事结构 + 角色设计

**Agent任务：**
- 将结构拆解为具体场景
- 为每个场景定义：编号、地点、时间、人物、目的、冲突、情绪

**输出：**
```yaml
scenes:
  - id: 1
    location: "养老院走廊"
    time: "清晨"
    characters: ["李明", "护工小张"]
    purpose: "建立主角日常状态"
    conflict: "记忆模糊带来的不安"
    mood: "平静中带着忧郁"
  - id: 2
    location: "李明房间"
    time: "上午"
    characters: ["李明"]
    purpose: "发现照片，引发故事"
    conflict: "陌生又熟悉的感觉"
    mood: "好奇与困惑"
  # ...更多场景
```

**审核点：** 场景逻辑是否通顺、是否服务主题

---

## Phase 3: 剧本创作与优化

### Step 7: 剧本生成Agent (ScriptWriter)

**输入：** 场景表 + 角色设计

**Agent任务：**
- 为每个场景撰写对白
- 添加场景细节描述
- 植入潜台词
- 设计视觉/听觉暗示

**输出：** 完整剧本文本（含场景描述、对白、动作指示）

**审核点：** 对白是否自然、情感是否到位

---

### Step 8: 剧本审核与修改Agent (ScriptReviewer + ScriptRefiner)

**输入：** 剧本初稿

**Agent任务：**
- 审核剧本质量
- 检查冲突强度
- 验证结构稳固性
- 确保主题一致性
- 根据反馈修改

**循环：** 生成 → 审核 → 修改 → 再审核（直到通过）

**审核点：** 整体质量评分

---

## Phase 4: 导演化视觉设计

### Step 9: 视觉设计Agent (VisualDesigner)

**输入：** 完整剧本

**Agent任务：**
- 为每个场景设计镜头语言
- 确定颜色体系
- 规划灯光方案
- 选择音乐风格
- 设计象征元素

**输出：**
```yaml
visual_design:
  color_palette: ["冷灰", "暖黄", "淡蓝"]
  lighting_style: "自然光为主，侧逆光强调孤独感"
  music_style: "钢琴为主，弦乐点缀"
  symbols:
    - element: "照片"
      meaning: "记忆的载体"
    - element: "窗户"
      meaning: "内外世界的分隔"
```

---

### Step 10: 分镜脚本Agent (StoryboardGenerator)

**输入：** 剧本 + 视觉设计

**Agent任务：**
- 将场景转化为分镜
- 设计景别（远/中/近/特写）
- 规划镜头运动
- 预设剪辑节奏

**输出：**
```yaml
storyboard:
  - scene_id: 1
    shots:
      - id: "1-1"
        type: "远景"
        description: "养老院外景，清晨阳光"
        camera_movement: "固定"
        duration: "3s"
      - id: "1-2"
        type: "中景"
        description: "李明缓步走过走廊"
        camera_movement: "跟拍"
        duration: "5s"
```

---

## 完整Agent列表

| # | Agent名称 | 职责 | 自动化程度 |
|---|-----------|------|-----------|
| 1 | ThemeAnalyzer | 主题分析 | 全自动 |
| 2 | ResearchAgent | 素材研究 | 半自动（可接入搜索） |
| 3 | StoryPremiseGenerator | 故事梗概 | 全自动 |
| 4 | CharacterDesigner | 角色设计 | 全自动 |
| 5 | StructureBuilder | 叙事结构 | 全自动 |
| 6 | SceneOutliner | 场景表设计 | 全自动 |
| 7 | ScriptWriter | 剧本撰写 | 全自动 |
| 8 | ScriptReviewer | 剧本审核 | 全自动 |
| 9 | VisualDesigner | 视觉设计 | 全自动 |
| 10 | StoryboardGenerator | 分镜生成 | 全自动 |

---

## 数据流图

```
用户输入(灵感)
    │
    ▼
┌─────────────────┐
│ ThemeAnalyzer   │ ──→ ThemeAnalysis
└─────────────────┘
    │
    ▼
┌─────────────────┐
│ ResearchAgent   │ ──→ ResearchData
└─────────────────┘
    │
    ▼
┌─────────────────┐
│ StoryPremise    │ ──→ Premise
│ Generator       │
└─────────────────┘
    │
    ▼
┌─────────────────┐
│ CharacterDesigner│ ──→ Characters
└─────────────────┘
    │
    ▼
┌─────────────────┐
│ StructureBuilder│ ──→ Structure
└─────────────────┘
    │
    ▼
┌─────────────────┐
│ SceneOutliner   │ ──→ SceneList
└─────────────────┘
    │
    ▼
┌─────────────────┐     ┌─────────────────┐
│ ScriptWriter    │ ←─→ │ ScriptReviewer  │
└─────────────────┘     └─────────────────┘
    │
    ▼
┌─────────────────┐
│ VisualDesigner  │ ──→ VisualDesign
└─────────────────┘
    │
    ▼
┌─────────────────┐
│ Storyboard      │ ──→ Storyboard
│ Generator       │
└─────────────────┘
    │
    ▼
分镜脚本输出（后续视频生成流程已移除）
```

---

## 实现优先级

### 第一阶段（当前）
- [x] ScriptGenerator（已实现）
- [x] ScriptReviewer（已实现）

### 第二阶段（推荐）
- [ ] ThemeAnalyzer
- [ ] StoryPremiseGenerator
- [ ] CharacterDesigner
- [ ] StructureBuilder
- [ ] SceneOutliner

### 第三阶段
- [ ] VisualDesigner
- [ ] StoryboardGenerator
