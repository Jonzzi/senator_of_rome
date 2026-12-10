"""Assemble :class:`PlayerView` from campaign state and the active actor's knowledge."""

from __future__ import annotations

from senator_of_rome.application.perception import render_claim_text
from senator_of_rome.application.ports.content import ContentPort
from senator_of_rome.application.resolvers.availability import action_available
from senator_of_rome.application.views.player_view import (
    ActionView,
    CampaignDateView,
    LetterTopicView,
    LetterView,
    PlayerView,
    ReplyOptionView,
)
from senator_of_rome.domain.campaign.state import CampaignState
from senator_of_rome.domain.information.messages import MessageStatus
from senator_of_rome.domain.time.turn import Phase

_VISIBLE_MESSAGE_STATUSES = frozenset(
    {MessageStatus.QUEUED, MessageStatus.READ, MessageStatus.ANSWERED}
)


def _correspondent_name(content: ContentPort, correspondent_id: str) -> str:
    try:
        return content.text(f"correspondent.{correspondent_id}.name")
    except KeyError:
        return content.text("ui.desk.unknown_sender")


def _letter_view(
    state: CampaignState,
    content: ContentPort,
    message_id: str,
) -> LetterView:
    information = state.information
    message = information.message(message_id)
    sender = (
        content.text("ui.desk.unknown_sender")
        if message.sender is None
        else _correspondent_name(content, message.sender.entity_id)
    )
    text = "\n\n".join(
        render_claim_text(information.claims[claim_id], content, content.information_rules)
        for claim_id in message.claim_ids
    )
    try:
        definition = content.message_definition(message.kind)
    except KeyError:
        replies: tuple[ReplyOptionView, ...] = ()
    else:
        actionable = not state.endgame.is_finished and message.status in (
            MessageStatus.QUEUED,
            MessageStatus.READ,
        )
        replies = tuple(
            ReplyOptionView(
                id=reply.id,
                label=_reply_label(content, message.kind, reply.id),
                cost_ap=reply.cost_ap,
                ap_label=content.text("ui.desk.ap_cost").format(cost=reply.cost_ap),
                enabled=actionable and reply.cost_ap <= state.turn.ap_remaining,
            )
            for reply in definition.replies
        )
    return LetterView(
        id=message.id,
        sender=sender,
        category=content.text(f"message_category.{message.category.value}.name"),
        channel=content.text(f"channel.{message.channel.value}.name"),
        text=text,
        status=content.text(f"ui.desk.status.{message.status.value}"),
        unread=message.status is MessageStatus.QUEUED,
        can_read=message.status is MessageStatus.QUEUED,
        replies=replies,
    )


def _reply_label(content: ContentPort, message_kind: str, reply_id: str) -> str:
    try:
        return content.text(f"message.{message_kind}.reply.{reply_id}")
    except KeyError:
        return content.text("ui.desk.reply")


def assemble_player_view(state: CampaignState, content: ContentPort) -> PlayerView:
    """Build the only view model the presentation layer may consume."""
    calendar_info = content.calendar_info
    date = calendar_info.calendar.to_date(state.tick)

    month_id = calendar_info.month_ids[date.month - 1]
    month_name = content.text(f"calendar.month.{month_id}.name")
    era_name = content.text("calendar.era.bc" if date.is_bc else "calendar.era.ad")
    half_name = content.text("calendar.half.first" if date.half == 0 else "calendar.half.second")
    date_label = content.text("calendar.format.date").format(
        month=month_name,
        half=half_name,
        year=date.display_year,
        era=era_name,
    )

    player = state.dynasty.player
    knowledge = state.information.for_actor(player.actor_id)
    map_view = content.build_map_view(
        known_provinces=knowledge.known_provinces,
        owners=knowledge.perceived_owners,
        contested=knowledge.contested,
    )

    letters = tuple(
        _letter_view(state, content, message.id)
        for message in state.information.messages_for(player.actor_id)
        if message.status in _VISIBLE_MESSAGE_STATUSES
    )
    actions = tuple(
        ActionView(
            id=definition.id,
            name=content.text(f"action.{definition.id}.name"),
            description=content.text(f"action.{definition.id}.description"),
            cost_ap=definition.cost_ap,
            ap_label=content.text("ui.desk.ap_cost").format(cost=definition.cost_ap),
            enabled=action_available(state, definition),
        )
        for definition in content.action_definitions()
        if definition.phase is state.turn.phase
    )
    letter_topics = tuple(
        LetterTopicView(
            id=topic.id,
            name=content.text(f"letter_topic.{topic.id}.name"),
            description=content.text(f"letter_topic.{topic.id}.description"),
            recipient=_correspondent_name(content, topic.recipient_id),
            cost_ap=topic.cost_ap,
            ap_label=content.text("ui.desk.ap_cost").format(cost=topic.cost_ap),
            enabled=(not state.endgame.is_finished and topic.cost_ap <= state.turn.ap_remaining),
        )
        for topic in content.letter_topics()
    )

    return PlayerView(
        campaign_id=state.meta.campaign_id,
        # TODO(dynasty): use the active character's name once characters exist.
        player_name=content.text("ui.player.default_name"),
        life_stage_name=content.text(f"life_stage.{player.life_stage.value}.name"),
        date=CampaignDateView(
            year=date.display_year,
            era=era_name,
            month=month_name,
            half=half_name,
            label=date_label,
        ),
        turn_index=state.turn.index,
        phase=state.turn.phase,
        phase_name=content.text(f"phase.{state.turn.phase.value}.name"),
        ap_remaining=state.turn.ap_remaining,
        ap_total=state.turn.ap_total,
        turn_label=content.text("ui.topbar.turn"),
        ap_label=content.text("ui.topbar.ap"),
        campaign_finished=state.endgame.is_finished,
        can_advance_phase=not state.endgame.is_finished and state.turn.phase is not Phase.PERSONAL,
        can_end_turn=not state.endgame.is_finished,
        map=map_view,
        letters=letters,
        actions=actions,
        letter_topics=letter_topics,
        unread_letters=state.information.unread_count(player.actor_id),
    )
