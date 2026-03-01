"""
Stage 4 pipeline: scene matrix -> causal chain.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

from ...models import (
    CausalChainNodeTable,
    CausalEdge,
    CausalTypeDefinition,
    CharacterMatrixRole,
    ConflictRealitySliceMatrix,
    DependencyArrow,
    InspirationAnalysis,
    PhilosophicalPropositionCard,
    SceneCausalCard,
    SceneConflictAxis,
    SceneConsequenceHook,
    SceneMatrixRow,
    Step4SelfCheck,
    SublineReflow,
)
from .card_builder import SceneCausalCardBuilder
from .causal_type_library import CausalTypeLibrary
from .chain_selector import CausalChainSelector
from .edge_builder import CausalEdgeBuilder
from .hook_generator import SceneHookGenerator
from .self_checker import CausalChainSelfChecker


@dataclass(frozen=True)
class Step4Artifacts:
    user_input: str
    analysis: InspirationAnalysis
    card: PhilosophicalPropositionCard
    conflict_matrix: ConflictRealitySliceMatrix
    character_matrix: list[CharacterMatrixRole]
    dependency_arrows: list[DependencyArrow]
    axes: list[SceneConflictAxis]
    scenes: list[SceneMatrixRow]
    causal_cards: list[SceneCausalCard]
    causal_type_table: list[CausalTypeDefinition]
    hooks: list[SceneConsequenceHook]
    candidate_edges: list[CausalEdge]
    weak_edges: list[CausalEdge]
    main_chain: list[str]
    subline_reflows: list[SublineReflow]
    node_table: CausalChainNodeTable
    self_check: Step4SelfCheck


class Stage4CausalityPipeline:
    def __init__(
        self,
        *,
        card_builder: Optional[SceneCausalCardBuilder] = None,
        type_library: Optional[CausalTypeLibrary] = None,
        hook_generator: Optional[SceneHookGenerator] = None,
        edge_builder: Optional[CausalEdgeBuilder] = None,
        chain_selector: Optional[CausalChainSelector] = None,
        self_checker: Optional[CausalChainSelfChecker] = None,
    ):
        self._card_builder = card_builder or SceneCausalCardBuilder()
        self._type_library = type_library or CausalTypeLibrary()
        self._hook_generator = hook_generator or SceneHookGenerator()
        self._edge_builder = edge_builder or CausalEdgeBuilder()
        self._chain_selector = chain_selector or CausalChainSelector()
        self._self_checker = self_checker or CausalChainSelfChecker()

    def run(
        self,
        user_input: str,
        *,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        conflict_matrix: ConflictRealitySliceMatrix,
        character_matrix: Sequence[CharacterMatrixRole],
        dependency_arrows: Sequence[DependencyArrow],
        axes: Sequence[SceneConflictAxis],
        scenes: Sequence[SceneMatrixRow],
        revision_notes: Optional[Sequence[str]] = None,
    ) -> Step4Artifacts:
        user_input = (user_input or "").strip()
        if not user_input:
            raise ValueError("user_input cannot be empty")

        causal_cards = self._card_builder.build(scenes)
        causal_type_table = self._type_library.build()
        hooks = self._hook_generator.build(causal_cards, revision_notes=revision_notes)
        candidate_edges = self._edge_builder.build(causal_cards, hooks, revision_notes=revision_notes)
        weak_edges = self._edge_builder.weak_edges(candidate_edges)

        main_chain = self._chain_selector.select_main_chain(causal_cards, candidate_edges, scenes)
        subline_reflows = self._chain_selector.build_subline_reflows(candidate_edges, main_chain)
        node_table = self._chain_selector.build_node_table(main_chain, candidate_edges, scenes)

        self_check = self._self_checker.evaluate(
            cards=causal_cards,
            hooks=hooks,
            edges=candidate_edges,
            main_chain=main_chain,
            subline_reflows=subline_reflows,
            weak_edges=weak_edges,
        )

        return Step4Artifacts(
            user_input=user_input,
            analysis=analysis,
            card=card,
            conflict_matrix=conflict_matrix,
            character_matrix=list(character_matrix),
            dependency_arrows=list(dependency_arrows),
            axes=list(axes),
            scenes=list(scenes),
            causal_cards=causal_cards,
            causal_type_table=causal_type_table,
            hooks=hooks,
            candidate_edges=candidate_edges,
            weak_edges=weak_edges,
            main_chain=main_chain,
            subline_reflows=subline_reflows,
            node_table=node_table,
            self_check=self_check,
        )

