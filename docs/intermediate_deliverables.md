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
- 列：可能的现实容器（家庭/医院/公司/司法/战争/学校/移民…）
- 每格：一个“可拍的场景原型”一句话（越具体越好）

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

