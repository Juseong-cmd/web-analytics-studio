"""Owner-local refresh history, independent of the external scheduler."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from .query.models import Identifier, QueryModel


class RefreshRun(QueryModel):
    id: UUID
    source_id: Identifier
    started_at: datetime
    status: Literal["started", "succeeded", "rejected", "failed"] = "started"
    finished_at: datetime | None = None
    snapshot_id: Identifier | None = None


class RefreshHistory(QueryModel):
    current_snapshot_id: Identifier
    published_at: datetime | None = None
    latest_success: RefreshRun | None = None
    runs: list[RefreshRun]
