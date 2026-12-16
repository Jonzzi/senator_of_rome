"""One campaign session: state, commands, RNG, journal and persistence."""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from senator_of_rome.application.campaign_factory import create_campaign
from senator_of_rome.application.commands import (
    AdvancePhaseHandler,
    AnswerMessageHandler,
    ArchiveMessageHandler,
    Command,
    CommandBus,
    CommandResult,
    CompleteObligationHandler,
    EndTurnHandler,
    PerformActionHandler,
    ReadMessageHandler,
    WriteLetterHandler,
    WriteWillHandler,
)
from senator_of_rome.application.journal import JournalEntry
from senator_of_rome.application.ports.content import ContentPort
from senator_of_rome.application.ports.saves import (
    SaveBundle,
    SaveError,
    SaveIncompatible,
    SaveRepository,
    SaveSlot,
    SaveSlotKind,
)
from senator_of_rome.application.simulation import CampaignSimulation
from senator_of_rome.application.turn_engine import TurnEngine
from senator_of_rome.application.view_assembler import (
    assemble_dynasty_options,
    assemble_player_view,
)
from senator_of_rome.application.views.dynasty_view import DynastyChoiceView
from senator_of_rome.application.views.player_view import PlayerView
from senator_of_rome.core.results import ErrorInfo
from senator_of_rome.core.rng import RngService
from senator_of_rome.core.serialization import state_hash as compute_state_hash
from senator_of_rome.domain.campaign.state import CampaignState


@dataclass(slots=True)
class GameSession:
    """A loaded or newly created campaign.

    The session never imports content or persistence implementations; it talks
    to them through ports. It is also the only application object allowed to
    hand a :class:`PlayerView` to the presentation layer.
    """

    content: ContentPort
    state: CampaignState
    saves: SaveRepository | None = None
    _journal: tuple[JournalEntry, ...] = field(default=(), repr=False)
    _rng: RngService = field(init=False, repr=False)
    _bus: CommandBus = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._require_compatible(self.state)
        self._install_runtime(self.state, self._journal)

    @classmethod
    def new(
        cls,
        content: ContentPort,
        *,
        campaign_seed: int,
        dynasty_id: str | None = None,
        character_id: str | None = None,
        saves: SaveRepository | None = None,
    ) -> GameSession:
        """Start a new campaign from a seed."""
        return cls(
            content=content,
            state=create_campaign(
                content,
                campaign_seed=campaign_seed,
                dynasty_id=dynasty_id,
                character_id=character_id,
            ),
            saves=saves,
        )

    @classmethod
    def load(
        cls,
        content: ContentPort,
        saves: SaveRepository,
        slot: SaveSlot,
    ) -> GameSession:
        """Load a campaign from a save slot through the persistence port."""
        bundle = saves.load(slot)
        return cls(
            content=content,
            state=bundle.state,
            saves=saves,
            _journal=bundle.journal,
        )

    @property
    def journal(self) -> tuple[JournalEntry, ...]:
        """Bounded journal of accepted commands, oldest first."""
        return self._bus.journal

    @property
    def broken(self) -> bool:
        """Return whether an unexpected command failure poisoned the session."""
        return self._bus.broken

    def player_view(self) -> PlayerView:
        """Build the presentation-safe view of the current state."""
        return assemble_player_view(self.state, self.content)

    def dynasty_options(self) -> tuple[DynastyChoiceView, ...]:
        """Build the localized dynasty choices for a new campaign."""
        return assemble_dynasty_options(self.content)

    def state_hash(self) -> str:
        """Return the canonical hash of the saved state."""
        return compute_state_hash(self.state)

    def execute(self, command: Command) -> CommandResult:
        """Dispatch a command and autosave when the handler requests it."""
        result = self._bus.execute(self.state, command)
        if result.accepted and result.autosave and self.saves is not None:
            try:
                self.saves.autosave(self._bundle())
            except SaveError as exc:
                result = replace(
                    result,
                    warning=ErrorInfo(
                        code=exc.code,
                        localization_key=exc.localization_key,
                    ),
                )
        return result

    def save(self, slot: SaveSlot) -> None:
        """Write the current state and journal tail to an explicit slot."""
        self._sync_rng()
        self._require_saves().save(self._bundle(), slot)

    def quicksave(self) -> None:
        """Write the single quicksave slot."""
        self.save(SaveSlot(SaveSlotKind.QUICKSAVE))

    def autosave(self) -> SaveSlot:
        """Write the next rotating autosave slot."""
        self._sync_rng()
        return self._require_saves().autosave(self._bundle())

    def load_slot(self, slot: SaveSlot) -> None:
        """Replace the current state and journal with a save from ``slot``."""
        bundle = self._require_saves().load(slot)
        self._require_compatible(bundle.state)
        self._install_runtime(bundle.state, bundle.journal)

    def load_newest(self) -> None:
        """Replace the current state with the most recently written save."""
        bundle = self._require_saves().load_newest()
        self._require_compatible(bundle.state)
        self._install_runtime(bundle.state, bundle.journal)

    def has_any_save(self) -> bool:
        """Return whether a save exists that the player can continue from."""
        return self.saves is not None and self.saves.has_any_save()

    def restart(
        self,
        *,
        campaign_seed: int,
        dynasty_id: str | None = None,
        character_id: str | None = None,
    ) -> None:
        """Start a fresh campaign in this session, keeping the save repository."""
        self._install_runtime(
            create_campaign(
                self.content,
                campaign_seed=campaign_seed,
                dynasty_id=dynasty_id,
                character_id=character_id,
            ),
            (),
        )

    def _bundle(self) -> SaveBundle:
        return SaveBundle(state=self.state, journal=self._bus.journal)

    def _sync_rng(self) -> None:
        self.state.rng_streams = tuple(self._rng.snapshot())

    def _install_runtime(
        self,
        state: CampaignState,
        journal: tuple[JournalEntry, ...],
    ) -> None:
        self.state = state
        self._journal = tuple(journal)
        self._rng = RngService(state.meta.campaign_seed)
        self._rng.restore(state.rng_streams)
        information_rules = self.content.information_rules
        dynasty_rules = self.content.dynasty_rules
        calendar = self.content.calendar_info.calendar
        engine = TurnEngine(
            self.content.turn_rules,
            calendar,
            CampaignSimulation(
                information_rules,
                content=self.content,
                dynasty_rules=dynasty_rules,
                calendar=calendar,
            ),
            information_rules,
            life_stage_policy=dynasty_rules.life_stage,
        )
        self._bus = CommandBus(
            self.content,
            self._rng,
            (
                AdvancePhaseHandler(engine),
                EndTurnHandler(engine, self._rng),
                ReadMessageHandler(),
                AnswerMessageHandler(self.content, information_rules),
                WriteLetterHandler(self.content, information_rules),
                PerformActionHandler(self.content, information_rules),
                CompleteObligationHandler(self.content.obligation_rules),
                WriteWillHandler(dynasty_rules.succession),
                ArchiveMessageHandler(),
            ),
            self._journal,
        )

    def _require_saves(self) -> SaveRepository:
        if self.saves is None:
            raise RuntimeError("this session has no save repository configured")
        return self.saves

    def _require_compatible(self, state: CampaignState) -> None:
        if state.meta.content_version != self.content.content_version:
            raise SaveIncompatible(
                f"save content_version {state.meta.content_version!r} does not match "
                f"current content_version {self.content.content_version!r}"
            )
        if state.meta.schema_version != self.content.schema_version:
            raise SaveIncompatible(
                f"save schema_version {state.meta.schema_version} does not match "
                f"current schema_version {self.content.schema_version}"
            )
        if not self.content.calendar_info.calendar.contains(state.tick):
            raise SaveIncompatible(f"save tick {state.tick} is outside the campaign calendar")
