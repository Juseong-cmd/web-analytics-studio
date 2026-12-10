"""Versioned, owner-scoped analysis documents."""

import json
import os
from threading import Lock
from typing import Annotated, Literal, Protocol
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb
from pydantic import Field, model_validator

from .document_access import (
    DocumentAccess, DocumentForbidden, DocumentMissing, RevisionConflict, ShareGrant, access_for,
)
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
    additional_levels: list[Identifier] = Field(default_factory=list, max_length=3)
    subsequent_groups: list[Value | None] = Field(default_factory=list, max_length=3)

    @model_validator(mode="after")
    def check_path(self):
        if (self.subsequent_groups and not self.active) or len(self.subsequent_groups) > len(self.additional_levels):
            raise ValueError("Invalid drill path")
        return self


class FormatRule(QueryModel):
    operator: Literal["gte", "lte", "eq"]
    value: float | int
    tone: Literal["amber", "green", "blue"] = "amber"


class DataRelationship(QueryModel):
    source_visualization: Annotated[UUID, Field(strict=False)]
    source_column: Identifier
    target_column: Identifier


class TextWidget(QueryModel):
    id: Annotated[UUID, Field(strict=False)]
    title: Title
    body: str = Field(max_length=8000)


class Visualization(QueryModel):
    id: Annotated[UUID, Field(strict=False)]
    title: Title
    kind: Literal["bar", "stacked", "line", "scatter", "pie", "donut", "kpi", "table", "rows", "pivot", "histogram", "boxplot", "heatmap", "treemap", "trellis", "combo"]
    query: QuerySpec
    span: int = Field(default=2, ge=1, le=2)
    height: int = Field(default=270, ge=180, le=500)
    display: ChartDisplay = Field(default_factory=ChartDisplay)
    emphasis_threshold: float | int | None = None
    format_rules: list[FormatRule] = Field(default_factory=list, max_length=6)
    filter_scheme_id: Annotated[UUID, Field(strict=False)] | None = None
    property_id: Annotated[UUID, Field(strict=False)] | None = None
    drill: DrillSpec | None = None
    relationship: DataRelationship | None = None

    @model_validator(mode="after")
    def validate_kind(self):
        if self.kind in {"pivot", "stacked", "heatmap", "trellis"} and not (self.query.group_by and self.query.split_by):
            raise ValueError("Two group columns are required")
        if self.query.pivot_totals and self.kind != "pivot":
            raise ValueError("Pivot totals require a cross table")
        expected_distribution = self.kind if self.kind in {"histogram", "boxplot"} else None
        if self.query.distribution != expected_distribution:
            raise ValueError("Distribution settings must match the chart type")
        if self.kind == "combo" and not (self.query.group_by and self.query.comparison_measure):
            raise ValueError("Combination charts require a group and comparison measure")
        if self.drill is not None:
            levels = [self.drill.next_column, *self.drill.additional_levels]
            used = {self.query.group_by, self.query.split_by, self.query.shape_by}
            if not self.query.group_by or len(set(levels)) != len(levels) or used.intersection(levels):
                raise ValueError("Drill levels require distinct columns")
        return self


class AnalysisPage(QueryModel):
    id: Annotated[UUID, Field(strict=False)]
    title: Title
    visualizations: list[Visualization] = Field(default_factory=list, max_length=20)
    text_widgets: list[TextWidget] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def validate_ids(self):
        if len({item.id for item in self.text_widgets}) != len(self.text_widgets):
            raise ValueError("Duplicate text widget ID")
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
        visualizations = [chart for page in self.pages for chart in page.visualizations]
        by_id = {chart.id: chart for chart in visualizations}
        if len(by_id) != len(visualizations):
            raise ValueError("Visualization IDs must be unique in a document")
        for page in self.pages:
            for chart in page.visualizations:
                relationship = chart.relationship
                if relationship:
                    source = by_id.get(relationship.source_visualization)
                    if source is None or source.relationship or source.query.dataset_id == chart.query.dataset_id:
                        raise ValueError("Relationship requires an unlinked visualization on a different dataset")
                scheme = schemes.get(chart.filter_scheme_id)
                prop = properties.get(chart.property_id)
                if chart.filter_scheme_id is not None and (scheme is None or scheme.dataset_id != chart.query.dataset_id):
                    raise ValueError("Filter scheme does not match the visualization dataset")
                if chart.property_id is not None and (prop is None or prop.dataset_id != chart.query.dataset_id):
                    raise ValueError("Property does not match the visualization dataset")
                count = len(chart.query.filters) + (len(scheme.filters) if scheme else 0) + bool(prop)
                if count + (1 + len(chart.drill.subsequent_groups) if chart.drill and chart.drill.active else 0) > 16:
                    raise ValueError("A visualization can use at most 16 filters")
        return self


class LockedVisualization(QueryModel):
    page_id: UUID
    position: int


class AnalysisDocument(QueryModel):
    id: UUID
    revision: int
    analysis: AnalysisSpec
    access: DocumentAccess = Field(default_factory=DocumentAccess)
    locked: list[LockedVisualization] = Field(default_factory=list)


class AnalysisSummary(QueryModel):
    id: UUID
    title: str
    revision: int


class DocumentRepository(Protocol):
    def probe(self) -> None: ...
    def summaries(self, actor: Principal) -> list[AnalysisSummary]: ...
    def get(self, actor: Principal, identifier: UUID) -> AnalysisDocument: ...
    def access(self, actor: Principal, identifier: UUID) -> DocumentAccess: ...
    def create(self, actor: Principal, analysis: AnalysisSpec) -> AnalysisDocument: ...
    def update(self, actor: Principal, identifier: UUID, revision: int,
               analysis: AnalysisSpec, validate_existing=None) -> AnalysisDocument: ...
    def revisions(self, actor: Principal, identifier: UUID) -> list[int]: ...
    def revision(self, actor: Principal, identifier: UUID, revision: int) -> AnalysisDocument: ...
    def shares(self, actor: Principal, identifier: UUID) -> list[ShareGrant]: ...
    def set_share(self, actor: Principal, identifier: UUID, share: ShareGrant) -> None: ...
    def remove_share(self, actor: Principal, identifier: UUID, kind: str, target: str) -> None: ...


class MemoryDocuments:
    def __init__(self):
        self._records = {}
        self._history = {}
        self._shares = {}
        self._share_events = []
        self._lock = Lock()

    def probe(self):
        # The in-memory demo has no external storage dependency.
        return None

    def _access(self, actor, identifier):
        if identifier not in self._records:
            raise DocumentMissing
        owner, _ = self._records[identifier]
        return access_for(actor, owner, self._shares[identifier].values())

    def summaries(self, actor):
        with self._lock:
            summaries = []
            for identifier, (_, record) in self._records.items():
                try:
                    self._access(actor, identifier)
                except DocumentMissing:
                    continue
                summaries.append(AnalysisSummary(id=record.id, title=record.analysis.title,
                                                 revision=record.revision))
            return summaries

    def get(self, actor, identifier):
        with self._lock:
            access = self._access(actor, identifier)
            return self._records[identifier][1].model_copy(update={"access": access})

    def access(self, actor, identifier):
        with self._lock:
            return self._access(actor, identifier)

    def create(self, actor, analysis):
        document = AnalysisDocument(id=uuid4(), revision=1, analysis=analysis)
        with self._lock:
            self._records[document.id] = (actor, document)
            self._history[document.id] = {1: document}
            self._shares[document.id] = {}
        return document

    def update(self, actor, identifier, revision, analysis, validate_existing=None):
        with self._lock:
            access = self._access(actor, identifier)
            if not access.can_edit:
                raise DocumentForbidden
            owner, previous = self._records[identifier]
            if previous.revision != revision:
                raise RevisionConflict
            if validate_existing:
                validate_existing(previous.analysis)
            document = AnalysisDocument(id=identifier, revision=revision + 1, analysis=analysis)
            self._records[identifier] = (owner, document)
            self._history[identifier][document.revision] = document
            return document.model_copy(update={"access": access})

    def revisions(self, actor, identifier):
        with self._lock:
            if not self._access(actor, identifier).can_edit:
                raise DocumentForbidden
            return sorted(self._history[identifier], reverse=True)[:100]

    def revision(self, actor, identifier, revision):
        with self._lock:
            access = self._access(actor, identifier)
            if not access.can_edit:
                raise DocumentForbidden
            try:
                return self._history[identifier][revision].model_copy(update={"access": access})
            except KeyError:
                raise DocumentMissing from None

    def _manage(self, actor, identifier):
        if self._access(actor, identifier).role != "owner":
            raise DocumentForbidden
        return self._shares[identifier]

    def shares(self, actor, identifier):
        with self._lock:
            return list(self._manage(actor, identifier).values())

    def set_share(self, actor, identifier, share):
        with self._lock:
            self._manage(actor, identifier)[share.kind, share.target] = share
            self._share_events.append((actor, identifier, "grant", share.kind, share.target))

    def remove_share(self, actor, identifier, kind, target):
        with self._lock:
            if self._manage(actor, identifier).pop((kind, target), None):
                self._share_events.append((actor, identifier, "revoke", kind, target))


class PostgresDocuments:
    def __init__(self, dsn):
        self._dsn = dsn

    def _connect(self):
        return psycopg.connect(self._dsn, connect_timeout=5, options="-c statement_timeout=5000")

    def probe(self):
        with psycopg.connect(self._dsn, connect_timeout=2, options="-c statement_timeout=1500") as connection:
            connection.execute("SELECT 1 FROM analysis_documents LIMIT 1")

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
                CREATE TABLE IF NOT EXISTS analysis_document_shares (
                    id uuid NOT NULL REFERENCES analysis_documents (id),
                    kind text NOT NULL CHECK (kind IN ('user', 'group')),
                    target text NOT NULL,
                    role text NOT NULL CHECK (role IN ('viewer', 'editor')),
                    allow_export boolean NOT NULL DEFAULT false,
                    PRIMARY KEY (id, kind, target)
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS analysis_share_audit (
                    sequence bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    id uuid NOT NULL REFERENCES analysis_documents (id),
                    issuer text NOT NULL,
                    actor text NOT NULL,
                    action text NOT NULL,
                    kind text NOT NULL,
                    target text NOT NULL,
                    details jsonb NOT NULL,
                    recorded_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            connection.execute("""
                CREATE INDEX IF NOT EXISTS analysis_share_audit_issuer_sequence
                ON analysis_share_audit (issuer, sequence DESC)
            """)
            connection.execute("""
                INSERT INTO analysis_document_revisions (id, revision, analysis)
                SELECT id, revision, analysis FROM analysis_documents
                ON CONFLICT DO NOTHING
            """)

    def _load(self, connection, actor, identifier, *, lock=False):
        suffix = " FOR UPDATE" if lock else ""
        row = connection.execute("""
            SELECT id, revision, analysis, issuer, subject FROM analysis_documents
            WHERE issuer = %s AND id = %s
        """ + suffix, (actor.issuer, identifier)).fetchone()
        if row is None:
            raise DocumentMissing
        owner = Principal(row[3], row[4])
        shares = self._listed_shares(connection, identifier) if actor != owner else ()
        return row[:3], access_for(actor, owner, shares)

    def summaries(self, actor):
        with self._connect() as connection:
            fetched = connection.execute("""
                SELECT d.id, d.analysis->>'title', d.revision FROM analysis_documents d
                WHERE d.issuer = %s AND (d.subject = %s OR EXISTS (
                    SELECT 1 FROM analysis_document_shares s WHERE s.id = d.id AND
                    ((s.kind = 'user' AND s.target = %s) OR (s.kind = 'group' AND s.target = ANY(%s)))
                )) ORDER BY d.id
            """, (actor.issuer, actor.subject, actor.subject, list(actor.groups))).fetchall()
        return [AnalysisSummary(id=identifier, title=title, revision=revision)
                for identifier, title, revision in fetched]

    def get(self, actor, identifier):
        with self._connect() as connection:
            row, access = self._load(connection, actor, identifier)
        return self._document(row, access)

    def access(self, actor, identifier):
        with self._connect() as connection:
            _, access = self._load(connection, actor, identifier)
        return access

    def create(self, actor, analysis):
        with self._connect() as connection:
            row = connection.execute("""
                INSERT INTO analysis_documents (id, issuer, subject, revision, analysis)
                VALUES (%s, %s, %s, 1, %s) RETURNING id, revision, analysis
            """, (uuid4(), actor.issuer, actor.subject, Jsonb(analysis.model_dump(mode="json")))).fetchone()
            self._snapshot(connection, row)
        return self._document(row)

    def update(self, actor, identifier, revision, analysis, validate_existing=None):
        with self._connect() as connection:
            previous, access = self._load(connection, actor, identifier, lock=True)
            if not access.can_edit:
                raise DocumentForbidden
            if previous[1] != revision:
                raise RevisionConflict
            if validate_existing:
                validate_existing(self._document(previous).analysis)
            row = connection.execute("""
                UPDATE analysis_documents SET analysis = %s, revision = revision + 1
                WHERE id = %s RETURNING id, revision, analysis
            """, (Jsonb(analysis.model_dump(mode="json")), identifier)).fetchone()
            self._snapshot(connection, row)
        return self._document(row, access)

    @staticmethod
    def _snapshot(connection, row):
        identifier, revision, analysis = row
        connection.execute("""
            INSERT INTO analysis_document_revisions (id, revision, analysis) VALUES (%s, %s, %s)
        """, (identifier, revision, Jsonb(analysis)))

    def revisions(self, actor, identifier):
        with self._connect() as connection:
            _, access = self._load(connection, actor, identifier)
            if not access.can_edit:
                raise DocumentForbidden
            rows = connection.execute("""
                SELECT revision FROM analysis_document_revisions WHERE id = %s
                ORDER BY revision DESC LIMIT 100
            """, (identifier,)).fetchall()
        return [row[0] for row in rows]

    def revision(self, actor, identifier, revision):
        with self._connect() as connection:
            _, access = self._load(connection, actor, identifier)
            if not access.can_edit:
                raise DocumentForbidden
            row = connection.execute("""
                SELECT id, revision, analysis FROM analysis_document_revisions
                WHERE id = %s AND revision = %s
            """, (identifier, revision)).fetchone()
        if row is None:
            raise DocumentMissing
        return self._document(row, access)

    def _manage(self, connection, actor, identifier, *, lock=False):
        _, access = self._load(connection, actor, identifier, lock=lock)
        if access.role != "owner":
            raise DocumentForbidden

    @staticmethod
    def _listed_shares(connection, identifier):
        rows = connection.execute("""
            SELECT kind, target, role, allow_export FROM analysis_document_shares
            WHERE id = %s ORDER BY kind, target
        """, (identifier,)).fetchall()
        return [ShareGrant(kind=kind, target=target, role=role, allow_export=allow_export)
                for kind, target, role, allow_export in rows]

    def shares(self, actor, identifier):
        with self._connect() as connection:
            self._manage(connection, actor, identifier)
            return self._listed_shares(connection, identifier)

    def set_share(self, actor, identifier, share):
        with self._connect() as connection:
            self._manage(connection, actor, identifier, lock=True)
            connection.execute("""
                INSERT INTO analysis_document_shares (id, kind, target, role, allow_export)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (id, kind, target)
                DO UPDATE SET role = EXCLUDED.role, allow_export = EXCLUDED.allow_export
            """, (identifier, share.kind, share.target, share.role, share.allow_export))
            self._audit(connection, actor, identifier, "grant", share.kind, share.target,
                        {"role": share.role, "allow_export": share.allow_export})

    def remove_share(self, actor, identifier, kind, target):
        with self._connect() as connection:
            self._manage(connection, actor, identifier, lock=True)
            deleted = connection.execute("""
                DELETE FROM analysis_document_shares WHERE id = %s AND kind = %s AND target = %s
            """, (identifier, kind, target))
            if deleted.rowcount:
                self._audit(connection, actor, identifier, "revoke", kind, target, {})

    @staticmethod
    def _managed_row(connection, actor, identifier, *, write=False):
        lock = " FOR UPDATE" if write else " FOR SHARE"
        row = connection.execute("""
            SELECT subject, revision FROM analysis_documents
            WHERE issuer = %s AND id = %s
        """ + lock, (actor.issuer, identifier)).fetchone()
        if row is None:
            raise DocumentMissing
        return row

    def managed_document(self, actor, identifier):
        with self._connect() as connection:
            owner, revision = self._managed_row(connection, actor, identifier)
            return owner, revision, self._listed_shares(connection, identifier)

    def transfer_document(self, actor, identifier, request, validate_recipient):
        with self._connect() as connection:
            owner, revision = self._managed_row(connection, actor, identifier, write=True)
            if owner != request.expected_owner or revision != request.expected_revision:
                raise RevisionConflict
            row = connection.execute(
                "SELECT id, revision, analysis FROM analysis_documents WHERE id = %s", (identifier,)
            ).fetchone()
            recipient = Principal(actor.issuer, request.new_owner)
            has_datasets = validate_recipient(recipient, self._document(row).analysis)
            if not has_datasets and connection.execute("""
                SELECT 1 FROM analysis_documents
                WHERE issuer = %s AND subject = %s LIMIT 1
            """, (recipient.issuer, recipient.subject)).fetchone() is None:
                raise DocumentForbidden
            updated = connection.execute("""
                UPDATE analysis_documents SET subject = %s, revision = revision + 1
                WHERE id = %s RETURNING id, revision, analysis
            """, (recipient.subject, identifier)).fetchone()
            self._snapshot(connection, updated)
            self._audit(connection, actor, identifier, "transfer", "owner", recipient.subject,
                        {"previous_owner": owner, "reason": request.reason})

    def revoke_managed_share(self, actor, identifier, request):
        with self._connect() as connection:
            self._managed_row(connection, actor, identifier, write=True)
            deleted = connection.execute("""
                DELETE FROM analysis_document_shares WHERE id = %s AND kind = %s AND target = %s
            """, (identifier, request.kind, request.target))
            if deleted.rowcount:
                self._audit(connection, actor, identifier, "revoke", request.kind, request.target,
                            {"reason": request.reason})

    def document_events(self, actor, limit, before):
        query = """
            SELECT sequence, id, actor, action, kind, target, recorded_at, details
            FROM analysis_share_audit WHERE issuer = %s
        """
        parameters = [actor.issuer]
        if before is not None:
            query += " AND sequence < %s"
            parameters.append(before)
        with self._connect() as connection:
            return connection.execute(query + " ORDER BY sequence DESC LIMIT %s", (*parameters, limit)).fetchall()

    @staticmethod
    def _audit(connection, actor, identifier, action, kind, target, details):
        connection.execute("""
            INSERT INTO analysis_share_audit (id, issuer, actor, action, kind, target, details)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (identifier, actor.issuer, actor.subject, action, kind, target, Jsonb(details)))

    @staticmethod
    def _document(row, access=None):
        identifier, revision, analysis = row
        return AnalysisDocument(id=identifier, revision=revision, access=access or DocumentAccess(),
                                analysis=AnalysisSpec.model_validate_json(json.dumps(analysis)))


def configured_documents():
    dsn = os.environ.get("WAS_POSTGRES_DSN")
    if not dsn:
        return None
    repository = PostgresDocuments(dsn)
    repository.initialize()
    return repository
