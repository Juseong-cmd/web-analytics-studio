from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Identifier = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z_][a-zA-Z0-9_]*$")]
Value = Annotated[str, Field(max_length=512)] | bool | int | float
Kind = Literal["text", "integer", "number", "date", "boolean"]
Aggregate = Literal["sum", "avg", "min", "max", "count", "distinct_count", "count_rows"]


class QueryModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class FilterSpec(QueryModel):
    column: Identifier
    operator: Literal["eq", "gte", "lte", "is_null"]
    value: Value | None = None

    @model_validator(mode="after")
    def check_value(self):
        if (self.value is None) != (self.operator == "is_null"):
            raise ValueError("A value is required except for is_null")
        return self


class QuerySpec(QueryModel):
    dataset_id: Identifier
    group_by: Identifier | None = None
    aggregation: Aggregate
    measure: Identifier | None = None
    filters: list[FilterSpec] = Field(default_factory=list, max_length=16)
    limit: int = Field(default=50, ge=1, le=200)

    @model_validator(mode="after")
    def check_measure(self):
        if (self.measure is None) != (self.aggregation == "count_rows"):
            raise ValueError("A measure is required except for count_rows")
        return self


class ColumnDefinition(QueryModel):
    id: Identifier
    kind: Kind


class DatasetSummary(QueryModel):
    id: Identifier
    title: str
    columns: list[ColumnDefinition]


class ResultRow(QueryModel):
    group: str | int | float | bool | None
    value: str | int | float | bool | None
    row_count: int


class QueryResult(QueryModel):
    rows: list[ResultRow]
    truncated: bool


class QueryResponse(QueryResult):
    cache: Literal["hit", "miss", "joined", "bypass"]


@dataclass(frozen=True)
class Principal:
    issuer: str
    subject: str


@dataclass(frozen=True)
class DatasetGrant:
    summary: DatasetSummary
    table: tuple[str, ...]
    engine: str
    policy_revision: str
    data_revision: str | None = None
    required_filter: str | None = None
