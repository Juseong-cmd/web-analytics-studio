"""Versioned, owner-scoped analysis documents."""

import json
import os
from threading import Lock
from typing import Annotated, Literal, Protocol
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb
from pydantic import Field, model_validator

from .query.models import FilterSpec, Identifier, Principal, QueryModel, QuerySpec, Value

Title = Annotated[str, Field(min_length=1, max_length=120)]


class ChartDisplay(QueryModel):
    legend: bool = True
    labels: bool = False
    null_display: Literal["label", "blank"] = "label"
    scale: Literal["linear", "log"] = "linear"
    minimum: float | int | None = None
    maximum: float | int | None = None

    @model_validator(mode="after")
    def validate_range(self):
        if self.minimum is not None and self.maximum is not None and self.minimum >= self.maximum:
            raise ValueError("Axis minimum must be less than maximum")
        if self.scale == "log" and any(value is not None and value <= 0 for value in (self.minimum, self.maximum)):
            raise ValueError("Log scale requires positive bounds")
        return self


class DrillSpec(QueryModel):
    next_column: Identifier
    active: bool = False
    group: Value | None = None


class Visualization(QueryModel):
    id: Annotated[UUID, Field(strict=False)]
    title: Title
    kind: Literal["bar", "stacked", "line", "scatter", "pie", "donut", "kpi", "table", "rows", "pivot"]
    query: QuerySpec
    span: int = Field(default=2, ge=1, le=2)
    height: int = Field(default=270, ge=180, le=500)
    display: ChartDisplay = Field(default_factory=ChartDisplay)
    filter_scheme_id: Annotated[UUID, Field(strict=False)] | None = None
    property_id: Annotated[UUID, Field(strict=False)] | None = None
    drill: DrillSpec | None = None

    @model_validator(mode="after")
    def validate_kind(self):
        if self.kind in {"pivot", "stacked"} and not (self.query.group_by and self.query.split_by):
            raise ValueError("Two group columns are required")
        if self.drill is not None and (
            not self.query.group_by or self.drill.next_column in (self.query.group_by, self.query.split_by, self.query.shape_by)
        ):
            raise ValueError("Drill level requires a different column")
        return self


class AnalysisPage(QueryModel):
    id: Annotated[UUID, Field(strict=False)]
    title: Title
    visualizations: list[Visualization] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def validate_ids(self):
        if len({item.id for item in self.visualizations}) != len(self.visualizations):
            raise ValueError("Duplicate visualization ID")
        return self


class FilterScheme(QueryModel):
    id: Annotated[UUID, Field(strict=False)]
    title: Title
    dataset_id: Identifier
    filters: list[FilterSpec] = Field(max_length=16)


class DocumentProperty(QueryModel):
    id: Annotated[UUID, Field(strict=False)]
    title: Title
    dataset_id: Identifier
    column: Identifier
    value: Value | None


class AnalysisSpec(QueryModel):
    schema_version: Literal[1] = 1
    title: Title
    pages: list[AnalysisPage] = Field(min_length=1, max_length=20)
    filter_schemes: list[FilterScheme] = Field(default_factory=list, max_length=20)
    properties: list[DocumentProperty] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def validate_ids(self):
        if len({item.id for item in self.pages}) != len(self.pages):
            raise ValueError("Duplicate page ID")
        schemes = {scheme.id: scheme for scheme in self.filter_schemes}
        if len(schemes) != len(self.filter_schemes):
            raise ValueError("Duplicate filter scheme ID")
        properties = {item.id: item for item in self.properties}
        if len(properties) != len(self.properties):
            raise ValueError("Duplicate property ID")
        for page in self.pages:
            for chart in page.visualizations:
                scheme = schemes.get(chart.filter_scheme_id)
                prop = properties.get(chart.property_id)
                if chart.filter_scheme_id is not None and (scheme is None or scheme.dataset_id != chart.query.dataset_id):
                    raise ValueError("Filter scheme does not match the visualization dataset")
                if chart.property_id is not None and (prop is None or prop.dataset_id != chart.query.dataset_id):
                    raise ValueError("Property does not match the visualization dataset")
                count = len(chart.query.filters) + (len(scheme.filters) if scheme else 0) + bool(prop)
                if count + bool(chart.drill and chart.drill.active) > 16:
                    raise ValueError("A visualization can use at most 16 filters")
        return self


class AnalysisDocument(QueryModel):
    id: UUID
    revision: int
    analysis: AnalysisSpec


class AnalysisSummary(QueryModel):
    id: UUID
    title: str
    revision: int


class DocumentMissing(Exception):
    pass


class RevisionConflict(Exception):
    pass


class DocumentRepository(Protocol):
    def summaries(self, owner: Principal) -> list[AnalysisSummary]: ...
    def get(self, owner: Principal, identifier: UUID) -> AnalysisDocument: ...
    def create(self, owner: Principal, analysis: AnalysisSpec) -> AnalysisDocument: ...
    def update(self, owner: Principal, identifier: UUID, revision: int,
               analysis: AnalysisSpec) -> AnalysisDocument: ...
    def revisions(self, owner: Principal, identifier: UUID) -> list[int]: ...
    def revision(self, owner: Principal, identifier: UUID, revision: int) -> AnalysisDocument: ...


class MemoryDocuments:
    def __init__(self):
        self._records = {}
        self._history = {}
        self._lock = Lock()

    def summaries(self, owner):
        with self._lock:
            return [AnalysisSummary(id=record.id, title=record.analysis.title, revision=record.revision)
                    for (principal, _), record in self._records.items() if principal == owner]

    def get(self, owner, identifier):
        with self._lock:
            try:
                return self._records[owner, identifier]
            except KeyError:
                raise DocumentMissing from None

    def create(self, owner, analysis):
        document = AnalysisDocument(id=uuid4(), revision=1, analysis=analysis)
        with self._lock:
            self._records[owner, document.id] = document
            self._history[owner, document.id] = {1: document}
        return document

    def update(self, owner, identifier, revision, analysis):
        with self._lock:
            previous = self._records.get((owner, identifier))
            if previous is None:
                raise DocumentMissing
            if previous.revision != revision:
                raise RevisionConflict
            document = AnalysisDocument(id=identifier, revision=revision + 1, analysis=analysis)
            self._records[owner, identifier] = document
            self._history[owner, identifier][document.revision] = document
            return document

    def revisions(self, owner, identifier):
        with self._lock:
            history = self._history.get((owner, identifier))
            if history is None:
                raise DocumentMissing
            return sorted(history, reverse=True)[:100]

    def revision(self, owner, identifier, revision):
        with self._lock:
            try:
                return self._history[owner, identifier][revision]
            except KeyError:
                raise DocumentMissing from None


class PostgresDocuments:
    def __init__(self, dsn):
        self._dsn = dsn

    def _connect(self):
        return psycopg.connect(self._dsn, connect_timeout=5, options="-c statement_timeout=5000")

    def initialize(self):
        with self._connect() as connection:
            connection.execute("SELECT pg_advisory_xact_lock(87493062)")
            connection.execute("""
                CREATE TABLE IF NOT EXISTS analysis_documents (
                    id uuid PRIMARY KEY,
                    issuer text NOT NULL,
                    subject text NOT NULL,
                    revision integer NOT NULL CHECK (revision > 0),
                    analysis jsonb NOT NULL
                )
            """)
            connection.execute("""
                CREATE INDEX IF NOT EXISTS analysis_documents_owner
                ON analysis_documents (issuer, subject, id)
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS analysis_document_revisions (
                    id uuid NOT NULL REFERENCES analysis_documents (id),
                    revision integer NOT NULL CHECK (revision > 0),
                    analysis jsonb NOT NULL,
                    PRIMARY KEY (id, revision)
                )
            """)
            connection.execute("""
                INSERT INTO analysis_document_revisions (id, revision, analysis)
                SELECT id, revision, analysis FROM analysis_documents
                ON CONFLICT DO NOTHING
            """)

    def summaries(self, owner):
        with self._connect() as connection:
            fetched = connection.execute("""
                SELECT id, analysis->>'title', revision FROM analysis_documents
                WHERE issuer = %s AND subject = %s ORDER BY id
            """, (owner.issuer, owner.subject)).fetchall()
        return [AnalysisSummary(id=identifier, title=title, revision=revision)
                for identifier, title, revision in fetched]

    def get(self, owner, identifier):
        with self._connect() as connection:
            row = connection.execute("""
                SELECT id, revision, analysis FROM analysis_documents
                WHERE issuer = %s AND subject = %s AND id = %s
            """, (owner.issuer, owner.subject, identifier)).fetchone()
        if row is None:
            raise DocumentMissing
        return self._document(row)

    def create(self, owner, analysis):
        with self._connect() as connection:
            row = connection.execute("""
                INSERT INTO analysis_documents (id, issuer, subject, revision, analysis)
                VALUES (%s, %s, %s, 1, %s) RETURNING id, revision, analysis
            """, (uuid4(), owner.issuer, owner.subject, Jsonb(analysis.model_dump(mode="json")))).fetchone()
            self._snapshot(connection, row)
        return self._document(row)

    def update(self, owner, identifier, revision, analysis):
        with self._connect() as connection:
            row = connection.execute("""
                UPDATE analysis_documents SET analysis = %s, revision = revision + 1
                WHERE issuer = %s AND subject = %s AND id = %s AND revision = %s
                RETURNING id, revision, analysis
            """, (Jsonb(analysis.model_dump(mode="json")), owner.issuer, owner.subject,
                  identifier, revision)).fetchone()
            if row is None:
                owned = connection.execute("""
                    SELECT 1 FROM analysis_documents WHERE issuer = %s AND subject = %s AND id = %s
                """, (owner.issuer, owner.subject, identifier)).fetchone()
                if owned is None:
                    raise DocumentMissing
                raise RevisionConflict
            self._snapshot(connection, row)
        return self._document(row)

    @staticmethod
    def _snapshot(connection, row):
        identifier, revision, analysis = row
        connection.execute("""
            INSERT INTO analysis_document_revisions (id, revision, analysis) VALUES (%s, %s, %s)
        """, (identifier, revision, Jsonb(analysis)))

    def revisions(self, owner, identifier):
        with self._connect() as connection:
            rows = connection.execute("""
                SELECT versions.revision FROM analysis_document_revisions versions
                JOIN analysis_documents documents ON documents.id = versions.id
                WHERE documents.issuer = %s AND documents.subject = %s AND versions.id = %s
                ORDER BY versions.revision DESC LIMIT 100
            """, (owner.issuer, owner.subject, identifier)).fetchall()
        if not rows:
            raise DocumentMissing
        return [row[0] for row in rows]

    def revision(self, owner, identifier, revision):
        with self._connect() as connection:
            row = connection.execute("""
                SELECT versions.id, versions.revision, versions.analysis
                FROM analysis_document_revisions versions
                JOIN analysis_documents documents ON documents.id = versions.id
                WHERE documents.issuer = %s AND documents.subject = %s
                AND versions.id = %s AND versions.revision = %s
            """, (owner.issuer, owner.subject, identifier, revision)).fetchone()
        if row is None:
            raise DocumentMissing
        return self._document(row)

    @staticmethod
    def _document(row):
        identifier, revision, analysis = row
        return AnalysisDocument(id=identifier, revision=revision,
                                analysis=AnalysisSpec.model_validate_json(json.dumps(analysis)))


def configured_documents():
    dsn = os.environ.get("WAS_POSTGRES_DSN")
    if not dsn:
        return None
    repository = PostgresDocuments(dsn)
    repository.initialize()
    return repository
