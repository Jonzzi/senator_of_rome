"""Assemble :class:`PlayerView` from campaign state and the active actor's knowledge."""

from __future__ import annotations

from senator_of_rome.application.i18n import format_age
from senator_of_rome.application.perception import render_claim_text
from senator_of_rome.application.ports.content import ContentPort
from senator_of_rome.application.resolvers.availability import action_available
from senator_of_rome.application.views.dynasty_view import (
    CharacterChoiceView,
    DynastyChoiceView,
)
from senator_of_rome.application.views.player_view import (
    ActionView,
    ArchiveEntryView,
    CampaignDateView,
    FamilyMemberView,
    HeirOptionView,
    LetterTopicView,
    LetterView,
    PlayerView,
    ReplyOptionView,
    WillView,
)
from senator_of_rome.core.time import Tick
from senator_of_rome.domain.campaign.state import CampaignState
from senator_of_rome.domain.dynasty.character import Character
from senator_of_rome.domain.information.messages import MessageStatus
from senator_of_rome.domain.time.turn import Phase

_VISIBLE_MESSAGE_STATUSES = frozenset(
    {MessageStatus.QUEUED, MessageStatus.READ, MessageStatus.ANSWERED}
)
_ARCHIVABLE_STATUSES = _VISIBLE_MESSAGE_STATUSES


def _calendar_label(content: ContentPort, tick: Tick) -> str:
    """Render one tick as a localized campaign date."""
    calendar_info = content.calendar_info
    date = calendar_info.calendar.to_date(tick)
    month_id = calendar_info.month_ids[date.month - 1]
    month_name = content.text(f"calendar.month.{month_id}.name")
    era_name = content.text("calendar.era.bc" if date.is_bc else "calendar.era.ad")
    half_name = content.text("calendar.half.first" if date.half == 0 else "calendar.half.second")
    return content.text("calendar.format.date").format(
        month=month_name,
        half=half_name,
        year=date.display_year,
        era=era_name,
    )


def _character_name(content: ContentPort, character: Character) -> str:
    try:
        return content.text(f"character.{character.id}.name")
    except KeyError:
        return character.id


def _age_at(content: ContentPort, character: Character, tick: Tick) -> int:
    year = content.calendar_info.calendar.to_date(tick).historical_year
    try:
        return character.age_at(year)
    except ValueError:
        return 0


def _member_view(
    state: CampaignState,
    content: ContentPort,
    character: Character,
    *,
    active_id: str,
    tick: Tick,
) -> FamilyMemberView:
    age_tick = character.death_tick if character.death_tick is not None else tick
    age = _age_at(content, character, age_tick)
    father = (
        state.dynasty.characters.get(character.father_id)
        if character.father_id is not None
        else None
    )
    mother = (
        state.dynasty.characters.get(character.mother_id)
        if character.mother_id is not None
        else None
    )
    return FamilyMemberView(
        id=character.id,
        name=_character_name(content, character),
        age_label=format_age(content, age),
        sex=content.text(f"sex.{character.sex.value}"),
        alive=character.alive,
        is_active=character.id == active_id,
        traits=tuple(content.text(f"trait.{trait_id}.name") for trait_id in character.traits),
        father_name=None if father is None else _character_name(content, father),
        mother_name=None if mother is None else _character_name(content, mother),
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
        can_archive=(
            not state.endgame.is_finished
            and message.status in _ARCHIVABLE_STATUSES
            and state.information.archive_for_message(message.id) is None
        ),
        archived=state.information.archive_for_message(message.id) is not None,
    )


def _reply_label(content: ContentPort, message_kind: str, reply_id: str) -> str:
    try:
        return content.text(f"message.{message_kind}.reply.{reply_id}")
    except KeyError:
        return content.text("ui.desk.reply")


def _archive_text(
    state: CampaignState,
    content: ContentPort,
    message_id: str | None,
) -> str:
    if message_id is None:
        return ""
    try:
        message = state.information.message(message_id)
    except KeyError:
        return ""
    return "\n\n".join(
        render_claim_text(information_claim, content, content.information_rules)
        for information_claim in (
            state.information.claims[claim_id]
            for claim_id in message.claim_ids
            if claim_id in state.information.claims
        )
    )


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

    dynasty = state.dynasty
    active = dynasty.active_character
    gens = dynasty.active_gens
    actor_id = active.id
    age = active.age_at(date.historical_year)
    stage = content.dynasty_rules.life_stage.stage_for_age(age)
    knowledge = state.information.for_actor(actor_id)
    map_view = content.build_map_view(
        known_provinces=knowledge.known_provinces,
        owners=knowledge.perceived_owners,
        contested=knowledge.contested,
    )

    letters = tuple(
        _letter_view(state, content, message.id)
        for message in state.information.messages_for(actor_id)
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

    members = sorted(
        dynasty.members_of(gens.id),
        key=lambda character: (
            not character.alive,
            character.id != actor_id,
            character.birth.chronological_key(),
            character.id,
        ),
    )
    family = tuple(
        _member_view(state, content, character, active_id=actor_id, tick=state.tick)
        for character in members
    )
    heir_options = tuple(
        HeirOptionView(
            id=character.id,
            name=_character_name(content, character),
            age_label=format_age(content, _age_at(content, character, state.tick)),
        )
        for character in sorted(
            (
                character
                for character in dynasty.living_members_of(gens.id)
                if character.id != actor_id
            ),
            key=lambda character: (character.birth.chronological_key(), character.id),
        )
    )

    will = dynasty.will_of(actor_id)
    will_cost_ap = content.dynasty_rules.succession.will_cost_ap
    will_ap_label = content.text("ui.desk.ap_cost").format(cost=will_cost_ap)
    will_view = None
    if will is not None:
        heir = dynasty.characters[will.heir_id]
        will_view = WillView(
            heir_id=heir.id,
            heir_name=_character_name(content, heir),
            written_label=_calendar_label(content, will.written_tick),
            cost_ap=will_cost_ap,
            ap_label=will_ap_label,
            enabled=not state.endgame.is_finished and will_cost_ap <= state.turn.ap_remaining,
        )

    archive = tuple(
        ArchiveEntryView(
            id=entry.id,
            kind_name=content.text(f"archive.{entry.kind.value}.title"),
            title=content.text(entry.title_key),
            note=content.text(entry.note_key),
            date_label=_calendar_label(content, entry.created_tick),
            text=_archive_text(state, content, entry.source_message_id),
        )
        for entry in state.information.archives_for(gens.id)
    )

    endgame_reason = None
    if state.endgame.is_finished:
        key = (
            "ui.finished.reason_gens_extinct"
            if state.endgame.is_extinct
            else "ui.finished.reason_campaign_end"
        )
        endgame_reason = content.text(key)

    return PlayerView(
        campaign_id=state.meta.campaign_id,
        player_name=_character_name(content, active),
        life_stage_name=content.text(f"life_stage.{stage.value}.name"),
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
        unread_letters=state.information.unread_count(actor_id),
        gens_name=content.text(f"gens.{gens.id}.name"),
        player_age=age,
        player_age_label=format_age(content, age),
        family=family,
        archive=archive,
        will=will_view,
        heir_options=heir_options,
        will_cost_ap=will_cost_ap,
        will_ap_label=will_ap_label,
        can_write_will=(
            not state.endgame.is_finished
            and bool(heir_options)
            and will_cost_ap <= state.turn.ap_remaining
        ),
        endgame_reason=endgame_reason,
    )


def assemble_dynasty_options(content: ContentPort) -> tuple[DynastyChoiceView, ...]:
    """Build the localized choices for the new-campaign screen.

    Ages are measured at the scenario's first tick, the same instant the
    campaign factory uses, so the screen never disagrees with the started game.
    """
    calendar_info = content.calendar_info
    start_tick = calendar_info.calendar.require_tick(content.scenario_start().start_tick)
    start_year = calendar_info.calendar.to_date(start_tick).historical_year
    life_stage = content.dynasty_rules.life_stage

    options: list[DynastyChoiceView] = []
    for definition in content.dynasty_definitions():
        default = definition.start_character()
        characters = tuple(
            CharacterChoiceView(
                id=character.id,
                name=_character_name(content, character),
                age_label=format_age(
                    content,
                    character.age_at(start_year),
                    scope="ui.dynasty_select",
                ),
                stage_name=content.text(
                    f"life_stage.{life_stage.stage_for_age(character.age_at(start_year)).value}.name"
                ),
                sex=content.text(f"sex.{character.sex.value}"),
                is_default=character.id == default.id,
            )
            for character in sorted(
                (character for character in definition.characters if character.alive),
                key=lambda character: (
                    character.id != default.id,
                    character.birth.chronological_key(),
                    character.id,
                ),
            )
        )
        options.append(
            DynastyChoiceView(
                id=definition.id,
                name=content.text(f"gens.{definition.id}.name"),
                law_name=content.text(f"law.{definition.gens.succession_law}.name"),
                characters=characters,
                default_character_id=default.id,
            )
        )
    return tuple(options)
