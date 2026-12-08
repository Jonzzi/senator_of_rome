"""JSON persistence infrastructure."""

from senator_of_rome.infrastructure.persistence.envelope import SaveEnvelope
from senator_of_rome.infrastructure.persistence.json_save import JsonSaveRepository
from senator_of_rome.infrastructure.persistence.paths import (
    SavePaths,
    default_save_dir,
)
from senator_of_rome.infrastructure.persistence.state_codec import (
    StateDecodeError,
    decode_state,
    encode_state,
)

__all__ = [
    "JsonSaveRepository",
    "SaveEnvelope",
    "SavePaths",
    "StateDecodeError",
    "decode_state",
    "default_save_dir",
    "encode_state",
]
