"""Handlers for the system commands."""

from __future__ import annotations

from typing import Protocol

from senator_of_rome.application.commands.base import Command
from senator_of_rome.application.commands.dynasty import ArchiveMessage, WriteWill
from senator_of_rome.application.commands.information import (
    AnswerMessage,
    PerformAction,
    ReadMessage,
    WriteLetter,
)
from senator_of_rome.application.commands.obligations import CompleteObligation
from senator_of_rome.application.commands.outcome import CommandOutcome
from senator_of_rome.application.commands.system import AdvancePhase, EndTurn
from senator_of_rome.application.ports.content import (
    ContentPort,
    CreateFactEffect,
    InformationRules,
    ObligationRules,
    QueueMessageEffect,
)
from senator_of_rome.application.resolvers.effects import (
    EffectError,
    apply_effects,
    precheck_effects,
)
from senator_of_rome.application.resolvers.information import create_fact
from senator_of_rome.application.turn_engine import TurnEngine
from senator_of_rome.core.ids import EntityKind, EntityRef, GensId
from senator_of_rome.core.results import ErrorInfo
from senator_of_rome.core.rng import RngService
from senator_of_rome.domain.campaign.state import CampaignState
from senator_of_rome.domain.dynasty.rules import SuccessionRules
from senator_of_rome.domain.dynasty.will import Will
from senator_of_rome.domain.endgame.chronicle import ChronicleEntry
from senator_of_rome.domain.information.archive import ArchiveEntry, ArchiveKind
from senator_of_rome.domain.information.messages import MessageStatus
from senator_of_rome.domain.obligations.state import ObligationStatus
from senator_of_rome.domain.time.turn import Phase

_CAMPAIGN_FINISHED = ErrorInfo(
    code="campaign_finished",
    localization_key="command.error.campaign_finished",
)
_PERSONAL_PHASE_LAST = ErrorInfo(
    code="personal_phase_last",
    localization_key="command.error.personal_phase_last",
)
_NOT_ENOUGH_AP = ErrorInfo(
    code="not_enough_ap",
    localization_key="command.error.not_enough_ap",
)
_WRONG_PHASE = ErrorInfo(
    code="wrong_phase",
    localization_key="command.error.wrong_phase",
)
_UNKNOWN_MESSAGE = ErrorInfo(
    code="unknown_message",
    localization_key="command.error.unknown_message",
)
_MESSAGE_NOT_AVAILABLE = ErrorInfo(
    code="message_not_available",
    localization_key="command.error.message_not_available",
)
_ALREADY_ANSWERED = ErrorInfo(
    code="message_already_answered",
    localization_key="command.error.message_already_answered",
)
_UNKNOWN_REPLY = ErrorInfo(
    code="unknown_reply",
    localization_key="command.error.unknown_reply",
)
_UNKNOWN_ACTION = ErrorInfo(
    code="unknown_action",
    localization_key="command.error.unknown_action",
)
_UNKNOWN_TOPIC = ErrorInfo(
    code="unknown_letter_topic",
    localization_key="command.error.unknown_letter_topic",
)
_REPLY_MESSAGE_MISSING = ErrorInfo(
    code="reply_message_missing",
    localization_key="command.error.reply_message_missing",
)
_UNKNOWN_CHARACTER = ErrorInfo(
    code="unknown_character",
    localization_key="command.error.unknown_character",
)
_CANNOT_INHERIT = ErrorInfo(
    code="cannot_inherit",
    localization_key="command.error.cannot_inherit",
)
_WILL_TOO_EXPENSIVE = ErrorInfo(
    code="will_too_expensive",
    localization_key="command.error.will_too_expensive",
)
_MESSAGE_NOT_ARCHIVABLE = ErrorInfo(
    code="message_not_archivable",
    localization_key="command.error.message_not_archivable",
)
_UNKNOWN_OBLIGATION = ErrorInfo(
    code="unknown_obligation",
    localization_key="command.error.unknown_obligation",
)
_OBLIGATION_NOT_OPEN = ErrorInfo(
    code="obligation_not_open",
    localization_key="command.error.obligation_not_open",
)


class CommandHandler(Protocol):
    """One handler per concrete command type."""

    command_type: type[Command]

    def handle(self, state: CampaignState, command: Command) -> CommandOutcome: ...


class AdvancePhaseHandler:
    """Move to the next phase; free but never backwards."""

    command_type: type[Command] = AdvancePhase

    __slots__ = ("_engine",)

    def __init__(self, engine: TurnEngine) -> None:
        self._engine = engine

    def handle(self, state: CampaignState, command: Command) -> CommandOutcome:
        if not isinstance(command, AdvancePhase):
            raise TypeError("AdvancePhaseHandler received the wrong command type")
        if state.endgame.is_finished:
            return CommandOutcome.reject(_CAMPAIGN_FINISHED)
        if state.turn.phase is Phase.PERSONAL:
            return CommandOutcome.reject(_PERSONAL_PHASE_LAST)
        self._engine.advance_phase(state)
        return CommandOutcome.ok()


class EndTurnHandler:
    """Burn the current turn's ticks and request an autosave."""

    command_type: type[Command] = EndTurn

    __slots__ = ("_engine", "_rng")

    def __init__(self, engine: TurnEngine, rng: RngService) -> None:
        self._engine = engine
        self._rng = rng

    def handle(self, state: CampaignState, command: Command) -> CommandOutcome:
        if not isinstance(command, EndTurn):
            raise TypeError("EndTurnHandler received the wrong command type")
        if state.endgame.is_finished:
            return CommandOutcome.reject(_CAMPAIGN_FINISHED)
        self._engine.end_turn(state, self._rng)
        return CommandOutcome.ok(autosave=True)


class ReadMessageHandler:
    """Mark one queued message as read."""

    command_type: type[Command] = ReadMessage

    __slots__ = ()

    def handle(self, state: CampaignState, command: Command) -> CommandOutcome:
        if not isinstance(command, ReadMessage):
            raise TypeError("ReadMessageHandler received the wrong command type")
        if state.endgame.is_finished:
            return CommandOutcome.reject(_CAMPAIGN_FINISHED)
        try:
            message = state.information.message(command.message_id)
        except KeyError:
            return CommandOutcome.reject(_UNKNOWN_MESSAGE)
        if message.status is MessageStatus.READ:
            return CommandOutcome.ok()
        if message.status is not MessageStatus.QUEUED:
            return CommandOutcome.reject(_MESSAGE_NOT_AVAILABLE)
        state.information.mark_read(message.id, state.tick)
        return CommandOutcome.ok()


class AnswerMessageHandler:
    """Spend AP and apply one reply option of a delivered message."""

    command_type: type[Command] = AnswerMessage

    __slots__ = ("_content", "_rules")

    def __init__(self, content: ContentPort, rules: InformationRules) -> None:
        self._content = content
        self._rules = rules

    def handle(self, state: CampaignState, command: Command) -> CommandOutcome:
        if not isinstance(command, AnswerMessage):
            raise TypeError("AnswerMessageHandler received the wrong command type")
        if state.endgame.is_finished:
            return CommandOutcome.reject(_CAMPAIGN_FINISHED)
        try:
            message = state.information.message(command.message_id)
        except KeyError:
            return CommandOutcome.reject(_UNKNOWN_MESSAGE)
        if message.status is MessageStatus.ANSWERED:
            return CommandOutcome.reject(_ALREADY_ANSWERED)
        if message.status not in (MessageStatus.QUEUED, MessageStatus.READ):
            return CommandOutcome.reject(_MESSAGE_NOT_AVAILABLE)
        try:
            definition = self._content.message_definition(message.kind)
        except KeyError:
            return CommandOutcome.reject(_REPLY_MESSAGE_MISSING)
        reply = next(
            (option for option in definition.replies if option.id == command.option_id),
            None,
        )
        if reply is None:
            return CommandOutcome.reject(_UNKNOWN_REPLY)
        if reply.cost_ap > state.turn.ap_remaining:
            return CommandOutcome.reject(_NOT_ENOUGH_AP)
        actor_id = state.dynasty.active_character_id
        try:
            precheck_effects(state, reply.effects, self._content, self._rules, actor_id=actor_id)
        except EffectError as exc:
            return CommandOutcome.reject(exc.error)
        state.turn.spend_ap(reply.cost_ap)
        apply_effects(state, reply.effects, self._content, self._rules, actor_id=actor_id)
        state.information.mark_answered(message.id, state.tick)
        return CommandOutcome.ok()


class WriteLetterHandler:
    """Write a letter, record it as a fact and schedule the reply."""

    command_type: type[Command] = WriteLetter

    __slots__ = ("_content", "_rules")

    def __init__(self, content: ContentPort, rules: InformationRules) -> None:
        self._content = content
        self._rules = rules

    def handle(self, state: CampaignState, command: Command) -> CommandOutcome:
        if not isinstance(command, WriteLetter):
            raise TypeError("WriteLetterHandler received the wrong command type")
        if state.endgame.is_finished:
            return CommandOutcome.reject(_CAMPAIGN_FINISHED)
        try:
            topic = self._content.letter_topic(command.topic_id)
        except KeyError:
            return CommandOutcome.reject(_UNKNOWN_TOPIC)
        if topic.cost_ap > state.turn.ap_remaining:
            return CommandOutcome.reject(_NOT_ENOUGH_AP)
        actor_id = state.dynasty.active_character_id
        effects = (
            CreateFactEffect(
                kind="letter_sent",
                subjects=(EntityRef(kind=EntityKind.CHARACTER, entity_id=topic.recipient_id),),
                data={"topic": topic.id},
            ),
            QueueMessageEffect(
                message_id=topic.reply_message_id,
                delay_ticks=topic.reply_delay_ticks,
                recipient=actor_id,
            ),
        )
        try:
            precheck_effects(state, effects, self._content, self._rules, actor_id=actor_id)
        except EffectError as exc:
            return CommandOutcome.reject(exc.error)
        state.turn.spend_ap(topic.cost_ap)
        apply_effects(state, effects, self._content, self._rules, actor_id=actor_id)
        return CommandOutcome.ok()


class WriteWillHandler:
    """Name a living relative as heir and record the will in the archive."""

    command_type: type[Command] = WriteWill

    __slots__ = ("_rules",)

    def __init__(self, rules: SuccessionRules) -> None:
        self._rules = rules

    def handle(self, state: CampaignState, command: Command) -> CommandOutcome:
        if not isinstance(command, WriteWill):
            raise TypeError("WriteWillHandler received the wrong command type")
        if state.endgame.is_finished:
            return CommandOutcome.reject(_CAMPAIGN_FINISHED)
        testator = state.dynasty.active_character
        try:
            heir = state.dynasty.character(command.heir_id)
        except KeyError:
            return CommandOutcome.reject(_UNKNOWN_CHARACTER)
        if heir.id == testator.id or not heir.alive or heir.gens_id != testator.gens_id:
            return CommandOutcome.reject(_CANNOT_INHERIT)
        cost = self._rules.will_cost_ap
        if cost > state.turn.ap_remaining:
            return CommandOutcome.reject(_WILL_TOO_EXPENSIVE)
        state.turn.spend_ap(cost)
        state.dynasty.set_will(
            Will(
                id=f"will_{testator.id}",
                testator_id=testator.id,
                heir_id=heir.id,
                written_tick=state.tick,
            )
        )
        state.information.add_archive(
            ArchiveEntry(
                id=state.information.next_id("archive"),
                gens_id=GensId(testator.gens_id),
                kind=ArchiveKind.WILL,
                created_tick=state.tick,
                title_key="archive.will.title",
                note_key="archive.will.note",
            )
        )
        return CommandOutcome.ok()


class ArchiveMessageHandler:
    """Move one delivered letter into the gens archive without spending AP."""

    command_type: type[Command] = ArchiveMessage

    __slots__ = ()

    def handle(self, state: CampaignState, command: Command) -> CommandOutcome:
        if not isinstance(command, ArchiveMessage):
            raise TypeError("ArchiveMessageHandler received the wrong command type")
        if state.endgame.is_finished:
            return CommandOutcome.reject(_CAMPAIGN_FINISHED)
        try:
            message = state.information.message(command.message_id)
        except KeyError:
            return CommandOutcome.reject(_UNKNOWN_MESSAGE)
        actor = state.dynasty.active_character
        if message.recipient != actor.id:
            return CommandOutcome.reject(_MESSAGE_NOT_ARCHIVABLE)
        if message.status not in (
            MessageStatus.QUEUED,
            MessageStatus.READ,
            MessageStatus.ANSWERED,
        ):
            return CommandOutcome.reject(_MESSAGE_NOT_ARCHIVABLE)
        if state.information.archive_for_message(message.id) is not None:
            return CommandOutcome.ok()
        state.information.add_archive(
            ArchiveEntry(
                id=state.information.next_id("archive"),
                gens_id=GensId(actor.gens_id),
                kind=ArchiveKind.LETTER,
                created_tick=state.tick,
                title_key="archive.letter.title",
                note_key="archive.letter.note",
                source_message_id=message.id,
            )
        )
        return CommandOutcome.ok()


class PerformActionHandler:
    """Perform a content-defined action in its phase, spending AP."""

    command_type: type[Command] = PerformAction

    __slots__ = ("_content", "_rules")

    def __init__(self, content: ContentPort, rules: InformationRules) -> None:
        self._content = content
        self._rules = rules

    def handle(self, state: CampaignState, command: Command) -> CommandOutcome:
        if not isinstance(command, PerformAction):
            raise TypeError("PerformActionHandler received the wrong command type")
        if state.endgame.is_finished:
            return CommandOutcome.reject(_CAMPAIGN_FINISHED)
        try:
            definition = self._content.action_definition(command.action_id)
        except KeyError:
            return CommandOutcome.reject(_UNKNOWN_ACTION)
        if definition.phase is not state.turn.phase:
            return CommandOutcome.reject(_WRONG_PHASE)
        if definition.cost_ap > state.turn.ap_remaining:
            return CommandOutcome.reject(_NOT_ENOUGH_AP)
        actor_id = state.dynasty.active_character_id
        try:
            precheck_effects(
                state,
                definition.effects,
                self._content,
                self._rules,
                actor_id=actor_id,
            )
        except EffectError as exc:
            return CommandOutcome.reject(exc.error)
        state.turn.spend_ap(definition.cost_ap)
        apply_effects(
            state,
            definition.effects,
            self._content,
            self._rules,
            actor_id=actor_id,
        )
        state.chronicle.add(
            ChronicleEntry(
                tick=state.tick,
                event_type="action_performed",
                summary_key=f"chronicle.action.{definition.id}",
                data={"action_id": definition.id, "character_id": actor_id},
            )
        )
        return CommandOutcome.ok()


class CompleteObligationHandler:
    """Fulfil one open obligation, spending AP and recording the outcome."""

    command_type: type[Command] = CompleteObligation

    __slots__ = ("_rules",)

    def __init__(self, rules: ObligationRules) -> None:
        self._rules = rules

    def handle(self, state: CampaignState, command: Command) -> CommandOutcome:
        if not isinstance(command, CompleteObligation):
            raise TypeError("CompleteObligationHandler received the wrong command type")
        if state.endgame.is_finished:
            return CommandOutcome.reject(_CAMPAIGN_FINISHED)
        try:
            obligation = state.obligations.obligation(command.obligation_id)
        except KeyError:
            return CommandOutcome.reject(_UNKNOWN_OBLIGATION)
        if obligation.status is not ObligationStatus.OPEN or obligation.due_tick < state.tick:
            return CommandOutcome.reject(_OBLIGATION_NOT_OPEN)
        cost = self._rules.complete_cost_ap
        if cost > state.turn.ap_remaining:
            return CommandOutcome.reject(_NOT_ENOUGH_AP)
        actor_id = state.dynasty.active_character_id
        state.turn.spend_ap(cost)
        state.obligations.complete(obligation.id, state.tick)
        create_fact(
            state,
            kind="obligation_fulfilled",
            tick=state.tick,
            subjects=(EntityRef(kind=EntityKind.OBLIGATION, entity_id=obligation.id),),
            data={"obligation_kind": obligation.kind},
        )
        state.chronicle.add(
            ChronicleEntry(
                tick=state.tick,
                event_type="obligation_fulfilled",
                summary_key="chronicle.obligation_fulfilled",
                data={
                    "obligation_kind": obligation.kind,
                    "obligation_id": obligation.id,
                    "character_id": actor_id,
                },
            )
        )
        return CommandOutcome.ok()
