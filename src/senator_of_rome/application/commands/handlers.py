"""Handlers for the system commands."""

from __future__ import annotations

from typing import Protocol

from senator_of_rome.application.commands.base import Command
from senator_of_rome.application.commands.information import (
    AnswerMessage,
    PerformAction,
    ReadMessage,
    WriteLetter,
)
from senator_of_rome.application.commands.outcome import CommandOutcome
from senator_of_rome.application.commands.system import AdvancePhase, EndTurn
from senator_of_rome.application.ports.content import (
    ContentPort,
    CreateFactEffect,
    InformationRules,
    QueueMessageEffect,
)
from senator_of_rome.application.resolvers.effects import (
    EffectError,
    apply_effects,
    precheck_effects,
)
from senator_of_rome.application.turn_engine import TurnEngine
from senator_of_rome.core.ids import EntityKind, EntityRef
from senator_of_rome.core.results import ErrorInfo
from senator_of_rome.core.rng import RngService
from senator_of_rome.domain.campaign.state import CampaignState
from senator_of_rome.domain.information.messages import MessageStatus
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
        actor_id = state.dynasty.player.actor_id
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
        actor_id = state.dynasty.player.actor_id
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
        actor_id = state.dynasty.player.actor_id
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
        return CommandOutcome.ok()
