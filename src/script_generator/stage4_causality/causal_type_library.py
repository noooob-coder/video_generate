"""
Step 4 causal type library.
"""

from __future__ import annotations

from typing import List

from ...models import CausalType, CausalTypeDefinition


class CausalTypeLibrary:
    def build(self) -> List[CausalTypeDefinition]:
        return [
            CausalTypeDefinition(
                causal_type=CausalType.DECISION,
                definition="因为角色做了某个选择，必须承担后果。",
                usage_rule="用于锁定“角色不能回头”的行动链。",
            ),
            CausalTypeDefinition(
                causal_type=CausalType.RESOURCE,
                definition="资源状态变化（资金/证据/时间/人脉）导致行动空间改变。",
                usage_rule="用于把抽象冲突落到可执行能力变化。",
            ),
            CausalTypeDefinition(
                causal_type=CausalType.INFORMATION,
                definition="秘密曝光/误解修正改变策略与关系。",
                usage_rule="用于制造信息重排与场景逆转。",
            ),
            CausalTypeDefinition(
                causal_type=CausalType.RELATION,
                definition="同盟建立、信任破裂、依赖切断带来站位变化。",
                usage_rule="用于让人物矩阵在每步之后可见变化。",
            ),
            CausalTypeDefinition(
                causal_type=CausalType.INSTITUTIONAL,
                definition="制度、组织、法律流程启动后，事件进入不可逆轨道。",
                usage_rule="用于中段引入不可逆机制，压缩退路。",
            ),
            CausalTypeDefinition(
                causal_type=CausalType.PHYSIOLOGICAL,
                definition="伤病/死亡/生理与灾害等现实事实迫使计划改变。",
                usage_rule="用于外部现实硬约束，不依赖主观意愿。",
            ),
        ]

