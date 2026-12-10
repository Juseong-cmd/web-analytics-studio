from contextlib import contextmanager
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, HTTPException, Query, Response

from .document_access import DocumentForbidden, DocumentMissing, RevisionConflict, ShareGrant, Target, TargetKind
from .documents import AnalysisDocument, AnalysisSpec, AnalysisSummary, LockedVisualization
from .query.models import FilterSpec, Principal, QuerySpec
from .query.planner import InvalidQuery, build_plan, calculated_fields, group_value, identifier as quote


@contextmanager
def document_errors():
    try:
        yield
    except DocumentMissing:
        raise HTTPException(404, "Document unavailable") from None
    except DocumentForbidden:
        raise HTTPException(403, "Document action is not permitted") from None
    except RevisionConflict:
        raise HTTPException(412, "Document changed") from None


def property_filter(prop):
    return FilterSpec(column=prop.column, operator="is_null" if prop.value is None else "eq", value=prop.value)


def validate_query(datasets, query):
    grant = datasets.get(query.dataset_id)
    if grant is None:
        raise HTTPException(404, "Dataset unavailable")
    try:
        build_plan(query, grant, enforce_required_filter=False)
    except InvalidQuery as error:
        raise HTTPException(422, str(error)) from None
    return grant


def validate_relationship(datasets, source_dataset, source_column, target_dataset, target_column):
    source = datasets.get(source_dataset)
    target = datasets.get(target_dataset)
    if source is None or target is None:
        raise HTTPException(404, "Dataset unavailable")
    source_kind = next((column.kind for column in source.summary.columns if column.id == source_column), None)
    target_kind = next((column.kind for column in target.summary.columns if column.id == target_column), None)
    if source_kind is None or source_kind != target_kind:
        raise HTTPException(422, "Relationship requires authorized columns of the same type")
    return source, target_kind


def validate_chart(datasets, chart, schemes, properties):
    if chart.query.selection is not None or chart.query.related_scope is not None or chart.query.empty_scope:
        raise HTTPException(422, "Session scope cannot be saved in a visualization query")
    grant = validate_query(datasets, chart.query)
    scheme = schemes.get(chart.filter_scheme_id)
    prop = properties.get(chart.property_id)
    if (chart.filter_scheme_id and not scheme) or (chart.property_id and not prop):
        raise HTTPException(404, "Dataset unavailable")
    group = chart.query.group_by
    filters = chart.query.filters + (scheme.filters if scheme else []) + ([property_filter(prop)] if prop else [])
    if chart.drill is not None:
        kinds = {column.id: column.kind for column in grant.summary.columns}
        kinds.update({item.name: output.kind for item, output in
                      calculated_fields(chart.query.calculations, kinds, quote, grant.row_id, grant.engine)})
        levels = [group, chart.drill.next_column, *chart.drill.additional_levels]
        if any(level not in kinds for level in levels):
            raise HTTPException(422, "Unknown drill-down column")
        if chart.drill.active:
            for level, raw in zip(levels, [chart.drill.group, *chart.drill.subsequent_groups]):
                try:
                    value = group_value(kinds[level], raw)
                except InvalidQuery as error:
                    raise HTTPException(422, str(error)) from None
                filters.append(FilterSpec(column=level, operator="is_null" if value is None else "eq", value=value))
            group = levels[1 + len(chart.drill.subsequent_groups)]
    validate_query(datasets, chart.query.model_copy(update={"filters": filters, "group_by": group}))


def authorized_analysis(datasets, analysis, *, redact=False):
    restricted = False

    def permitted(validate, *args):
        nonlocal restricted
        try:
            validate(*args)
            return True
        except HTTPException:
            if not redact:
                raise
            restricted = True
            return False

    schemes = {scheme.id: scheme for scheme in analysis.filter_schemes
               if permitted(validate_query, datasets, QuerySpec(dataset_id=scheme.dataset_id,
                            aggregation="count_rows", filters=scheme.filters))}
    properties = {prop.id: prop for prop in analysis.properties
                  if permitted(validate_query, datasets, QuerySpec(dataset_id=prop.dataset_id,
                               aggregation="count_rows", filters=[property_filter(prop)]))}
    def is_visible(chart):
        if chart.id not in allowed:
            return False
        relation = chart.relationship
        if relation is None:
            return True
        source = allowed.get(relation.source_visualization)
        return source is not None and permitted(
            validate_relationship, datasets, source.query.dataset_id, relation.source_column,
            chart.query.dataset_id, relation.target_column,
        )

    allowed = {chart.id: chart for page in analysis.pages for chart in page.visualizations
               if permitted(validate_chart, datasets, chart, schemes, properties)}
    pages, locked = [], []
    for page in analysis.pages:
        charts = []
        for position, chart in enumerate(page.visualizations):
            if is_visible(chart):
                charts.append(chart)
            else:
                locked.append(LockedVisualization(page_id=page.id, position=position))
        pages.append(page.model_copy(update={"visualizations": charts}))
    return analysis.model_copy(update={"pages": pages, "filter_schemes": list(schemes.values()),
                                      "properties": list(properties.values())}), locked, restricted


def add_document_routes(app, caller, catalog, repository):
    Caller = Annotated[Principal, Depends(caller)]

    def storage():
        if repository is None:
            raise HTTPException(503, "Document storage is unavailable")
        return repository

    def project(actor, document):
        analysis, locked, restricted = authorized_analysis(catalog(actor), document.analysis, redact=True)
        access = document.access
        if restricted:
            access = access.model_copy(update={"can_edit": False, "can_export": False})
        return document.model_copy(update={"analysis": analysis, "locked": locked, "access": access})

    def response_document(document, response):
        response.headers["ETag"] = f'"{document.revision}"'
        response.headers["Cache-Control"] = "no-store"
        return document

    @app.get("/api/v1/documents", operation_id="listDocuments")
    def list_documents(actor: Caller, response: Response) -> list[AnalysisSummary]:
        response.headers["Cache-Control"] = "no-store"
        return storage().summaries(actor)

    @app.post("/api/v1/documents", operation_id="createDocument", status_code=201)
    def create_document(analysis: AnalysisSpec, actor: Caller, response: Response) -> AnalysisDocument:
        authorized_analysis(catalog(actor), analysis)
        return response_document(storage().create(actor, analysis), response)

    @app.get("/api/v1/documents/{identifier}", operation_id="getDocument")
    def get_document(identifier: UUID, actor: Caller, response: Response) -> AnalysisDocument:
        with document_errors():
            return response_document(project(actor, storage().get(actor, identifier)), response)

    @app.put("/api/v1/documents/{identifier}", operation_id="updateDocument")
    def update_document(
        identifier: UUID, analysis: AnalysisSpec, actor: Caller, response: Response,
        if_match: Annotated[str | None, Header()] = None,
    ) -> AnalysisDocument:
        if if_match is None:
            raise HTTPException(428, "Document revision required")
        if not (if_match.startswith('"') and if_match.endswith('"') and
                if_match[1:-1].isascii() and if_match[1:-1].isdigit() and len(if_match) <= 12):
            raise HTTPException(412, "Invalid document revision")

        def require_full_access(previous):
            _, _, restricted = authorized_analysis(catalog(actor), previous, redact=True)
            if restricted:
                raise DocumentForbidden
            authorized_analysis(catalog(actor), analysis)

        with document_errors():
            document = storage().update(actor, identifier, int(if_match[1:-1]), analysis, require_full_access)
            return response_document(document, response)

    @app.get("/api/v1/documents/{identifier}/revisions", operation_id="listDocumentRevisions")
    def list_revisions(identifier: UUID, actor: Caller, response: Response) -> list[int]:
        response.headers["Cache-Control"] = "no-store"
        with document_errors():
            return storage().revisions(actor, identifier)

    @app.get("/api/v1/documents/{identifier}/revisions/{revision}", operation_id="getDocumentRevision")
    def get_revision(identifier: UUID, revision: int, actor: Caller, response: Response) -> AnalysisDocument:
        with document_errors():
            record = storage().revision(actor, identifier, revision)
            return response_document(project(actor, record), response)

    @app.get("/api/v1/documents/{identifier}/export", operation_id="exportDocument")
    def export_document(identifier: UUID, actor: Caller, response: Response) -> AnalysisSpec:
        response.headers["Cache-Control"] = "no-store"
        with document_errors():
            record = project(actor, storage().get(actor, identifier))
            if not record.access.can_export:
                raise DocumentForbidden
            return record.analysis

    @app.get("/api/v1/documents/{identifier}/shares", operation_id="listShares")
    def list_shares(identifier: UUID, actor: Caller, response: Response) -> list[ShareGrant]:
        response.headers["Cache-Control"] = "no-store"
        with document_errors():
            return storage().shares(actor, identifier)

    @app.put("/api/v1/documents/{identifier}/shares", operation_id="setShare", status_code=204)
    def set_share(identifier: UUID, share: ShareGrant, actor: Caller) -> Response:
        with document_errors():
            storage().set_share(actor, identifier, share)
        return Response(status_code=204, headers={"Cache-Control": "no-store"})

    @app.delete("/api/v1/documents/{identifier}/shares", operation_id="removeShare", status_code=204)
    def remove_share(identifier: UUID, kind: TargetKind, target: Annotated[Target, Query()], actor: Caller) -> Response:
        with document_errors():
            storage().remove_share(actor, identifier, kind, target)
        return Response(status_code=204, headers={"Cache-Control": "no-store"})
