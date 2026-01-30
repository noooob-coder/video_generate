# 中间产出（Stage 1）

在进入“概念设计/剧本生成”之前，先产出两份可直接驱动冲突与场景化的中间交付物。

## 交付物1：《哲学命题卡》（1页）

- 主张/反主张/困境（三句）
- 戏剧问题（1句）
- 主题关键词（5–10个）
- 禁忌：不要写“我想表达……所以观众应该……”

对应代码：
- `src/script_generator/stage1_conceptual/philosophical_proposition_card.py`

## 交付物2：《冲突与现实切片矩阵》（1页表格）

- 行：命题拆分出的价值冲突（3–6条）
- 列：现实容器（制度场域/关系结构）。默认会从知识库 `data/knowledge_base/conceptual/reality_containers/` 检索候选，并用 `reality_container_selector` prompt 选列；也可手动传入。
- 每格：一个“现实切片（概念层）”一句话——描述机制/关系/规则如何迫使冲突显形；不写具体角色、时间地点、动作镜头与具体事件细节

对应代码：
- `src/script_generator/stage1_conceptual/conflict_reality_matrix.py`

## 用法（示例）

```python
from src.script_generator import (
    InspirationAnalyzer,
    PhilosophicalPropositionCardBuilder,
    ConflictRealitySliceMatrixBuilder,
)

analysis = InspirationAnalyzer().analyze("一个程序员白天写代码，晚上跑外卖，渐渐感到人生被算法与绩效吞噬。")
card = PhilosophicalPropositionCardBuilder().build(analysis)
matrix = ConflictRealitySliceMatrixBuilder().build(analysis, card)
```
