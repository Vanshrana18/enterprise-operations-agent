from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import Field

from app.domain.enums import Criticality, Environment
from app.schemas.common import Response


class ServiceRead(Response):
    id: uuid.UUID
    name: str
    environment: Environment
    owner_team: str
    criticality: Criticality
    attributes: dict[str, Any] = Field(serialization_alias="metadata")
    created_at: datetime
    updated_at: datetime
