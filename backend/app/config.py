import os
from pathlib import Path
from typing import Annotated, Literal

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, field_validator


ROOT = Path(__file__).resolve().parents[2]
SEATS = ("A", "B", "C")
ROUND_COUNT = 2
MAX_MESSAGE_LENGTH = 500

Role = Literal["human", "ai"]
Seconds = Annotated[int, Field(strict=True, gt=0)]


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    participants: tuple[Role, Role, Role]
    discussion_seconds: Seconds
    voting_seconds: Seconds

    @field_validator("participants")
    @classmethod
    def require_human(cls, participants):
        if "human" not in participants:
            raise ValueError("At least one participant must be human")
        return participants

    @classmethod
    def load(cls) -> "Settings":
        load_dotenv(ROOT / ".env")
        path = Path(os.getenv("EXPERIMENT_CONFIG", ROOT / "config.yml"))
        with path.open(encoding="utf-8") as config:
            return cls.model_validate(yaml.safe_load(config))
