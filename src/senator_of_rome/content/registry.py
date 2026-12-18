"""Immutable content registry assembled at startup."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from senator_of_rome.application.ports.content import (
    ActionDefinition,
    AdjustApEffect,
    CalendarInfo,
    ClaimTemplate,
    CreateFactEffect,
    CreateObligationEffect,
    DynastyDefinition,
    Effect,
    InformationRules,
    LetterTopicDefinition,
    MessageDefinition,
    NamePool,
    ObligationRules,
    QueueMessageEffect,
    ReplyDefinition,
    ScaleRules,
    ScenarioMessageStart,
    ScenarioStart,
    TurnRules,
)
from senator_of_rome.application.views.map_view import MapView
from senator_of_rome.content.loader import (
    ContentError,
    load_actions,
    load_balance,
    load_calendar,
    load_families,
    load_laws,
    load_letters,
    load_localization,
    load_manifest,
    load_map,
    load_messages,
    load_names,
    load_scenario,
    load_traits,
)
from senator_of_rome.content.schema import (
    ActionDocument,
    ActionSpec,
    BalanceDocument,
    CalendarDocument,
    ClaimTemplateSpec,
    DynastySpec,
    EffectSpec,
    FamilyDocument,
    LawDocument,
    LetterDocument,
    LetterTopicSpec,
    ManifestDocument,
    MapDocument,
    MessageDocument,
    MessageSpec,
    NamesDocument,
    ScenarioDocument,
    TraitDocument,
)
from senator_of_rome.core.ids import CharacterId, EntityRef, GensId, ScenarioId
from senator_of_rome.core.time import CampaignCalendar
from senator_of_rome.domain.dynasty.birth import BirthDate
from senator_of_rome.domain.dynasty.character import (
    Attributes,
    Character,
    CharacterStatus,
    Personality,
    Sex,
)
from senator_of_rome.domain.dynasty.gens import Gens, Reputation, SocialClass
from senator_of_rome.domain.dynasty.life_stage import LifeStage, LifeStagePolicy
from senator_of_rome.domain.dynasty.rules import (
    DemographyRules,
    DynastyRules,
    MortalityRules,
    SuccessionRules,
)
from senator_of_rome.domain.information.claims import ClaimDisplay, ClaimTruth
from senator_of_rome.domain.information.facts import Secrecy
from senator_of_rome.domain.information.messages import (
    Channel,
    DeliveryMode,
    MessageCategory,
)
from senator_of_rome.domain.time.turn import Phase


def _effect_from_spec(spec: EffectSpec) -> Effect:
    """Convert one validated effect spec into its application DTO."""
    if spec.type == "create_obligation":
        return CreateObligationEffect(kind=spec.kind, due_in_ticks=spec.due_in_ticks)
    if spec.type == "create_fact":
        return CreateFactEffect(
            kind=spec.kind,
            subjects=tuple(
                EntityRef(kind=subject.kind, entity_id=subject.id) for subject in spec.subjects
            ),
            data=dict(spec.data),
            secrecy=Secrecy(spec.secrecy),
        )
    if spec.type == "queue_message":
        return QueueMessageEffect(
            message_id=spec.message_id,
            delay_ticks=spec.delay_ticks,
            recipient=spec.recipient,
        )
    return AdjustApEffect(delta=spec.delta)


def _claim_from_spec(spec: ClaimTemplateSpec) -> ClaimTemplate:
    """Convert a validated claim template into its application DTO."""
    return ClaimTemplate(
        statement_key=spec.statement_key,
        truth=ClaimTruth(spec.truth),
        secrecy=Secrecy(spec.secrecy),
        display=ClaimDisplay(spec.display),
        subjects=tuple(
            EntityRef(kind=subject.kind, entity_id=subject.id) for subject in spec.subjects
        ),
        data=dict(spec.data),
        fact_kind=spec.fact_kind,
        fact_data=dict(spec.fact_data),
    )


def _message_from_spec(spec: MessageSpec) -> MessageDefinition:
    """Convert a validated message spec into its application DTO."""
    return MessageDefinition(
        id=spec.id,
        category=MessageCategory(spec.category),
        channel=Channel(spec.channel),
        delivery=DeliveryMode(spec.delivery),
        claim=_claim_from_spec(spec.claim),
        replies=tuple(
            ReplyDefinition(
                id=reply.id,
                cost_ap=reply.cost_ap,
                effects=tuple(_effect_from_spec(effect) for effect in reply.effects),
            )
            for reply in spec.replies
        ),
        sender_id=spec.sender,
        urgency=spec.urgency,
        importance=spec.importance,
        reliability=spec.reliability,
    )


def _action_from_spec(spec: ActionSpec) -> ActionDefinition:
    """Convert a validated action spec into its application DTO."""
    return ActionDefinition(
        id=spec.id,
        phase=Phase(spec.phase),
        cost_ap=spec.cost_ap,
        effects=tuple(_effect_from_spec(effect) for effect in spec.effects),
    )


def _letter_from_spec(spec: LetterTopicSpec) -> LetterTopicDefinition:
    """Convert a validated letter topic into its application DTO."""
    return LetterTopicDefinition(
        id=spec.id,
        recipient_id=spec.recipient,
        cost_ap=spec.cost_ap,
        reply_message_id=spec.reply_message,
        reply_delay_ticks=spec.reply_delay_ticks,
    )


def _dynasty_from_spec(spec: DynastySpec) -> DynastyDefinition:
    """Convert a validated dynasty spec into a domain definition."""
    gens = Gens(
        id=GensId(spec.id),
        succession_law=spec.succession_law,
        social_class=SocialClass(spec.social_class),
        reputation=Reputation(
            plebs=spec.reputation.plebs,
            senate=spec.reputation.senate,
            army=spec.reputation.army,
            priests=spec.reputation.priests,
        ),
        relations=dict(spec.relations),
    )
    characters: list[Character] = []
    for member in spec.members:
        characters.append(
            Character(
                id=CharacterId(member.id),
                gens_id=gens.id,
                birth=BirthDate(
                    year=member.birth_year,
                    month=member.birth_month,
                    half=member.birth_half,
                ),
                sex=Sex(member.sex),
                father_id=None if member.father is None else CharacterId(member.father),
                mother_id=None if member.mother is None else CharacterId(member.mother),
                legitimate=member.legitimate,
                traits=member.traits,
                personality=Personality(
                    ambition=member.personality.ambition,
                    loyalty=member.personality.loyalty,
                    bond=member.personality.bond,
                ),
                attributes=Attributes(
                    virtus=member.attributes.virtus,
                    prudentia=member.attributes.prudentia,
                    gratia=member.attributes.gratia,
                    astutia=member.attributes.astutia,
                    fama=member.attributes.fama,
                    pietas=member.attributes.pietas,
                ),
                status=(None if member.status is None else CharacterStatus(member.status)),
                head_of_gens=member.head_of_gens,
                office=member.office,
                former_offices=member.former_offices,
                epithets=member.epithets,
                natal_gens_id=(None if member.natal_gens is None else GensId(member.natal_gens)),
                spouse_id=(None if member.spouse is None else CharacterId(member.spouse)),
            )
        )
    return DynastyDefinition(
        gens=gens,
        characters=tuple(characters),
        start_character_id=spec.start_character,
    )


@dataclass(frozen=True, slots=True)
class ContentRegistry:
    """All static content needed for one session.

    The registry is the infrastructure implementation of
    :class:`~senator_of_rome.application.ports.content.ContentPort`. It exposes
    plain DTOs so the application layer never imports content modules.
    """

    map: MapDocument
    scenario: ScenarioDocument
    localization: Mapping[str, str]
    manifest: ManifestDocument
    calendar: CalendarDocument
    balance: BalanceDocument
    messages: MessageDocument
    actions: ActionDocument
    letters: LetterDocument
    families: FamilyDocument
    names: NamesDocument
    traits: TraitDocument
    laws: LawDocument

    @classmethod
    def from_root(
        cls,
        root: Path,
        *,
        language: str = "ru",
        scenario: str = "start_300bc",
    ) -> ContentRegistry:
        """Load content from a ``content/`` directory."""
        localization = load_localization(root / "localization" / f"{language}.yaml")
        return cls(
            map=load_map(root / "core" / "map.yaml"),
            scenario=load_scenario(root / "scenarios" / f"{scenario}.yaml"),
            localization=MappingProxyType(localization),
            manifest=load_manifest(root / "manifest.yaml"),
            calendar=load_calendar(root / "core" / "calendar.yaml"),
            balance=load_balance(root / "core" / "balance.yaml"),
            messages=load_messages(root / "messages" / "core.yaml"),
            actions=load_actions(root / "actions" / "core.yaml"),
            letters=load_letters(root / "letters" / "core.yaml"),
            families=load_families(root / "core" / "families.yaml"),
            names=load_names(root / "core" / "names.yaml"),
            traits=load_traits(root / "core" / "traits.yaml"),
            laws=load_laws(root / "core" / "laws.yaml"),
        )

    @property
    def content_version(self) -> str:
        """Content version pinned into every campaign save."""
        return self.manifest.content_version

    @property
    def schema_version(self) -> int:
        """Save-schema version the content was authored for."""
        return self.manifest.schema_version

    @property
    def calendar_info(self) -> CalendarInfo:
        """Campaign calendar plus month IDs for presentation."""
        return CalendarInfo(
            calendar=CampaignCalendar(
                start_year=self.calendar.start_year,
                year_count=self.calendar.year_count,
            ),
            month_ids=tuple(month.id for month in self.calendar.months),
        )

    @property
    def turn_rules(self) -> TurnRules:
        """Turn-loop coefficients from ``balance.yaml``."""
        turn = self.balance.turn
        return TurnRules(
            ap_by_life_stage={
                LifeStage.CHILDHOOD: turn.ap.childhood,
                LifeStage.CURSUS: turn.ap.cursus,
                LifeStage.FULL: turn.ap.full,
            },
            span_ticks_by_life_stage={
                LifeStage.CHILDHOOD: turn.span_ticks.childhood,
                LifeStage.CURSUS: turn.span_ticks.cursus,
                LifeStage.FULL: turn.span_ticks.full,
            },
            default_life_stage=LifeStage(turn.default_life_stage),
            skip_personal_stress=turn.skip_personal_stress,
        )

    @property
    def information_rules(self) -> InformationRules:
        """Message queue coefficients from ``balance.yaml``."""
        information = self.balance.information
        return InformationRules(
            queue_limit=information.queue_limit,
            history_limit=information.history_limit,
            priority_urgency_weight=information.priority_urgency_weight,
            priority_importance_weight=information.priority_importance_weight,
            quantity_low_max=information.quantity_low_max,
            quantity_high_min=information.quantity_high_min,
        )

    @property
    def dynasty_rules(self) -> DynastyRules:
        """Life-phase, mortality and succession coefficients."""
        dynasty = self.balance.dynasty
        return DynastyRules(
            life_stage=LifeStagePolicy(
                childhood_max_age=dynasty.life_stage.childhood_max_age,
                cursus_max_age=dynasty.life_stage.cursus_max_age,
            ),
            mortality=MortalityRules(
                child_max_age=dynasty.mortality.child_max_age,
                child_annual_per_10000=dynasty.mortality.child_annual_per_10000,
                adult_annual_per_10000=dynasty.mortality.adult_annual_per_10000,
                senior_age=dynasty.mortality.senior_age,
                senior_step_per_10000=dynasty.mortality.senior_step_per_10000,
                max_age=dynasty.mortality.max_age,
            ),
            succession=SuccessionRules(
                resentment_base=dynasty.succession.resentment_base,
                ambition_weight_percent=dynasty.succession.ambition_weight_percent,
                loyalty_weight_percent=dynasty.succession.loyalty_weight_percent,
                bond_weight_percent=dynasty.succession.bond_weight_percent,
                rivalry_threshold=dynasty.succession.rivalry_threshold,
                will_cost_ap=dynasty.succession.will_cost_ap,
            ),
            demography=DemographyRules(
                male_marriage_age=dynasty.demography.male_marriage_age,
                female_marriage_age=dynasty.demography.female_marriage_age,
                max_fertility_age=dynasty.demography.max_fertility_age,
                max_active_marriages_per_gens=dynasty.demography.max_active_marriages_per_gens,
                marriage_chance_per_10000=dynasty.demography.marriage_chance_per_10000,
                birth_chance_per_10000=dynasty.demography.birth_chance_per_10000,
                max_children_per_marriage=dynasty.demography.max_children_per_marriage,
                min_birth_spacing_years=dynasty.demography.min_birth_spacing_years,
                male_birth_per_10000=dynasty.demography.male_birth_per_10000,
                max_spouse_age_gap=dynasty.demography.max_spouse_age_gap,
                external_bride_min_age=dynasty.demography.external_bride_min_age,
                external_bride_max_age=dynasty.demography.external_bride_max_age,
                trait_count_max=dynasty.demography.trait_count_max,
            ),
        )

    @property
    def obligation_rules(self) -> ObligationRules:
        """Obligation lifecycle coefficients from ``balance.yaml``."""
        return ObligationRules(complete_cost_ap=self.balance.obligations.complete_cost_ap)

    @property
    def scale_rules(self) -> ScaleRules:
        """Verbal-scale thresholds from ``balance.yaml``."""
        return ScaleRules(
            fama=tuple(self.balance.scales.fama),
            pietas=tuple(self.balance.scales.pietas),
            reputation=tuple(self.balance.scales.reputation),
        )

    def dynasty_definitions(self) -> tuple[DynastyDefinition, ...]:
        """All playable dynasties in file order."""
        return tuple(_dynasty_from_spec(spec) for spec in self.families.dynasties)

    def dynasty_definition(self, dynasty_id: str) -> DynastyDefinition:
        """Return one dynasty or raise ``KeyError``."""
        for spec in self.families.dynasties:
            if spec.id == dynasty_id:
                return _dynasty_from_spec(spec)
        raise KeyError(f"unknown dynasty: {dynasty_id!r}")

    def name_pool(self, gens_id: str) -> NamePool:
        """Return the procedural name pool of one gens or raise ``KeyError``."""
        try:
            spec = self.names.pools[gens_id]
        except KeyError as exc:
            raise KeyError(f"unknown name pool: {gens_id!r}") from exc
        return NamePool(gens_id=gens_id, male=spec.male, female=spec.female)

    def trait_ids(self) -> tuple[str, ...]:
        """All authored trait ids in file order."""
        return tuple(spec.id for spec in self.traits.traits)

    def law_ids(self) -> tuple[str, ...]:
        """All authored law ids in file order."""
        return tuple(spec.id for spec in self.laws.laws)

    def message_definitions(self) -> tuple[MessageDefinition, ...]:
        """All message definitions in file order."""
        return tuple(_message_from_spec(spec) for spec in self.messages.messages)

    def message_definition(self, message_id: str) -> MessageDefinition:
        """Return one message definition or raise ``KeyError``."""
        for spec in self.messages.messages:
            if spec.id == message_id:
                return _message_from_spec(spec)
        raise KeyError(f"unknown message definition: {message_id!r}")

    def action_definitions(self) -> tuple[ActionDefinition, ...]:
        """All action definitions in file order."""
        return tuple(_action_from_spec(spec) for spec in self.actions.actions)

    def action_definition(self, action_id: str) -> ActionDefinition:
        """Return one action definition or raise ``KeyError``."""
        for spec in self.actions.actions:
            if spec.id == action_id:
                return _action_from_spec(spec)
        raise KeyError(f"unknown action definition: {action_id!r}")

    def letter_topics(self) -> tuple[LetterTopicDefinition, ...]:
        """All letter topics in file order."""
        return tuple(_letter_from_spec(spec) for spec in self.letters.topics)

    def letter_topic(self, topic_id: str) -> LetterTopicDefinition:
        """Return one letter topic or raise ``KeyError``."""
        for spec in self.letters.topics:
            if spec.id == topic_id:
                return _letter_from_spec(spec)
        raise KeyError(f"unknown letter topic: {topic_id!r}")

    def scenario_start(self) -> ScenarioStart:
        """Convert the scenario document into an application DTO."""
        playable = [power.id for power in self.scenario.powers if power.playable]
        if len(playable) != 1:
            raise ContentError(
                f"scenario {self.scenario.id!r} must have exactly one playable power, "
                f"got {playable}"
            )
        return ScenarioStart(
            id=ScenarioId(self.scenario.id),
            start_tick=self.scenario.start_tick,
            independent_color=self.scenario.independent_color,
            controllers={row.id: row.controller for row in self.scenario.provinces},
            contested=tuple(row.id for row in self.scenario.provinces if row.contested),
            playable_power_id=playable[0],
            messages=tuple(
                ScenarioMessageStart(
                    message_id=item.message,
                    delay_ticks=item.delay_ticks,
                )
                for item in self.scenario.start_messages
            ),
        )

    def text(self, key: str) -> str:
        """Return a localized string or raise a clear error."""
        try:
            return self.localization[key]
        except KeyError as exc:
            raise KeyError(f"missing localization key: {key}") from exc

    def build_map_view(
        self,
        *,
        known_provinces: Collection[str] | None = None,
        owners: Mapping[str, str] | None = None,
        contested: Collection[str] = (),
    ) -> MapView:
        """Build a presentation-safe map view without leaking world state."""
        # Lazy import: view_builder imports ContentRegistry for its type.
        from senator_of_rome.content.view_builder import build_map_view

        return build_map_view(
            self,
            known_provinces=known_provinces,
            owners=owners,
            contested=contested,
        )
