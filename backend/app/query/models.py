from dataclasses import dataclass, field
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

Identifier = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z_][a-zA-Z0-9_]*$")]
Value = Annotated[str, Field(max_length=512)] | bool | int | float
Kind = Literal["text", "integer", "number", "date", "boolean"]
Aggregate = Literal["sum", "avg", "min", "max", "count", "distinct_count", "count_rows"]


class QueryModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class FilterSpec(QueryModel):
    column: Identifier
    operator: Literal["eq", "gte", "lte", "is_null", "in", "contains"]
    value: Value | None = None
    values: list[Value] | None = Field(default=None, min_length=1, max_length=50)

    @model_validator(mode="after")
    def check_value(self):
        if self.operator == "in":
            if self.values is None or self.value is not None:
                raise ValueError("Select one or more values")
        elif self.values is not None or (self.value is None) != (self.operator == "is_null"):
            raise ValueError("A value is required except for is_null")
        return self


class Selection(QueryModel):
    revision: Annotated[str, Field(min_length=1, max_length=120)]
    rows: list[Annotated[int, Field(ge=1, le=2**53 - 1)]] = Field(max_length=1000)


class CalculatedColumn(QueryModel):
    name: Identifier
    formula: str = Field(min_length=1, max_length=1024)
    kind: Kind | None = None


class RelatedScope(QueryModel):
    source_dataset: Identifier
    source_column: Identifier
    target_column: Identifier
    filters: list[FilterSpec] = Field(default_factory=list, max_length=16)
    calculations: list[CalculatedColumn] = Field(default_factory=list, max_length=8)
    selection: Selection | None = None


class QuerySpec(QueryModel):
    dataset_id: Identifier
    group_by: Identifier | None = None
    split_by: Identifier | None = None
    shape_by: Identifier | None = None
    size_by: Identifier | None = None
    aggregation: Aggregate
    measure: Identifier | None = None
    calculations: list[CalculatedColumn] = Field(default_factory=list, max_length=8)
    expression: str | None = Field(default=None, min_length=1, max_length=1024)
    related_scope: RelatedScope | None = None
    empty_scope: bool = False
    pivot_totals: bool = False
    comparison_measure: Identifier | None = None
    distribution: Literal["histogram", "boxplot"] | None = None
    bins: int = Field(default=10, ge=2, le=40)
    filters: list[FilterSpec] = Field(default_factory=list, max_length=16)
    limit: int = Field(default=50, ge=1, le=200)
    selection: Selection | None = None
    sort: Literal["group_asc", "group_desc", "value_asc", "value_desc"] = "group_asc"

    @model_validator(mode="after")
    def check_measure(self):
        if not self.expression and (self.measure is None) != (self.aggregation == "count_rows"):
            raise ValueError("A measure is required except for count_rows")
        dimensions = [value for value in (self.group_by, self.split_by, self.shape_by) if value]
        if (self.split_by or self.shape_by) and (not self.group_by or len(set(dimensions)) != len(dimensions)):
            raise ValueError("Color and shape need distinct group columns")
        return self


class ColumnDefinition(QueryModel):
    id: Identifier
    kind: Kind


class DatasetLineage(QueryModel):
    operation: Literal["convert", "inner", "left", "union_all", "refresh", "filter", "project", "data_function"]
    inputs: list[Identifier] = Field(min_length=1, max_length=2)
    function_id: Identifier | None = Field(default=None, exclude_if=lambda value: value is None)
    function_version: str | None = Field(default=None, exclude_if=lambda value: value is None)


class DatasetSummary(QueryModel):
    id: Identifier
    title: str
    columns: list[ColumnDefinition]
    marking_available: bool = False
    type_editable: bool = False
    lineage: DatasetLineage | None = None
    published_at: datetime | None = None
    source_as_of: datetime | None = None
    refresh_family_id: Identifier | None = None
    refresh_run_id: UUID | None = None


class ResultRow(QueryModel):
    group: str | int | float | bool | None
    value: str | int | float | bool | None
    split: str | int | float | bool | None = None
    shape: str | int | float | bool | None = None
    size: str | int | float | None = None
    row_count: int
    comparison: str | int | float | None = None
    upper: float | None = None
    bin_index: int | None = None
    box: list[float] | None = None
    outliers: int | None = None


class PivotTotals(QueryModel):
    rows: list[ResultRow]
    columns: list[ResultRow]
    grand: ResultRow | None
    truncated: bool


class QueryResult(QueryModel):
    rows: list[ResultRow]
    truncated: bool
    totals: PivotTotals | None = None


class QueryResponse(QueryResult):
    cache: Literal["hit", "miss", "joined", "bypass"]
    source_revision: str | None = None


@dataclass(frozen=True)
class Principal:
    issuer: str
    subject: str
    groups: frozenset[str] = field(default_factory=frozenset, compare=False)


@dataclass(frozen=True)
class DatasetGrant:
    summary: DatasetSummary
    table: tuple[str, ...]
    engine: str
    policy_revision: str
    data_revision: str | None = None
    required_filter: str | None = None
    row_id: str | None = None
    parquet_path: str | None = None


class RowQuery(QueryModel):
    query: QuerySpec
    columns: list[Identifier] | None = Field(default=None, min_length=1, max_length=100)
    group_selected: bool = False
    histogram_bin: int | None = Field(default=None, ge=0, le=39)
    expected_revision: str | None = Field(default=None, max_length=120)
    group: Value | None = None
    split: Value | None = None
    shape: Value | None = None
    offset: int = Field(default=0, ge=0, le=100_000)
    limit: int = Field(default=50, ge=1, le=1000)


class SourceRow(QueryModel):
    id: int
    values: dict[str, Value | None]


class RowResult(QueryModel):
    revision: str
    rows: list[SourceRow]
    truncated: bool


class ExpressionCheck(QueryModel):
    dataset_id: Identifier
    formula: str = Field(min_length=1, max_length=1024)
    grouped: bool = False
    group_by: Identifier | None = None
    split_by: Identifier | None = None
    shape_by: Identifier | None = None
    size_by: Identifier | None = None
    comparison_measure: Identifier | None = None
    calculations: list[CalculatedColumn] = Field(default_factory=list, max_length=8)


class ExpressionAdvice(QueryModel):
    columns: list[str]
    functions: list[str]
    kind: Kind | None = None
    error: str | None = None
    line: int | None = None
    column: int | None = None
