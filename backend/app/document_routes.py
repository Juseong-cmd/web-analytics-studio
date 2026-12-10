from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, HTTPException, Response

from .documents import AnalysisDocument, AnalysisSpec, AnalysisSummary, DocumentMissing, RevisionConflict
from .query.models import FilterSpec, Principal, QuerySpec
from .query.planner import InvalidQuery, build_plan, group_value


def add_document_routes(app, caller, catalog, repository):
    Caller = Annotated[Principal, Depends(caller)]

    def storage():
        if repository is None:
            raise HTTPException(503, "Document storage is unavailable")
        return repository

    def property_filter(prop):
        return FilterSpec(column=prop.column, operator="is_null" if prop.value is None else "eq", value=prop.value)

    def validate_references(owner, analysis):
        datasets = catalog(owner)
        schemes = {scheme.id: scheme for scheme in analysis.filter_schemes}
        for scheme in schemes.values():
            grant = datasets.get(scheme.dataset_id)
            if grant is None:
                raise HTTPException(404, "Dataset unavailable")
            try:
                build_plan(QuerySpec(dataset_id=scheme.dataset_id, aggregation="count_rows",
                                    filters=scheme.filters), grant, enforce_required_filter=False)
            except InvalidQuery as error:
                raise HTTPException(422, str(error)) from None
        properties = {item.id: item for item in analysis.properties}
        for prop in properties.values():
            grant = datasets.get(prop.dataset_id)
            if grant is None:
                raise HTTPException(404, "Dataset unavailable")
            try:
                build_plan(QuerySpec(dataset_id=prop.dataset_id, aggregation="count_rows",
                                     filters=[property_filter(prop)]), grant, enforce_required_filter=False)
            except InvalidQuery as error:
                raise HTTPException(422, str(error)) from None
        for page in analysis.pages:
            for chart in page.visualizations:
                grant = datasets.get(chart.query.dataset_id)
                if grant is None:
                    raise HTTPException(404, "Dataset unavailable")
                if chart.query.selection is not None:
                    raise HTTPException(422, "Marking is session state")
                preset = schemes.get(chart.filter_scheme_id)
                prop = properties.get(chart.property_id)
                filters = chart.query.filters + (preset.filters if preset else []) + ([property_filter(prop)] if prop else [])
                try:
                    build_plan(chart.query, grant, enforce_required_filter=False)
                    group = chart.query.group_by
                    if chart.drill is not None:
                        if chart.drill.active:
                            kind = next(column.kind for column in grant.summary.columns if column.id == group)
                            value = group_value(kind, chart.drill.group)
                            filters.append(FilterSpec(column=group, operator="is_null" if value is None else "eq", value=value))
                        group = chart.drill.next_column
                    query = chart.query.model_copy(update={"filters": filters, "group_by": group})
                    build_plan(query, grant, enforce_required_filter=False)
                except InvalidQuery as error:
                    raise HTTPException(422, str(error)) from None

    def response_document(document, response):
        response.headers["ETag"] = f'"{document.revision}"'
        response.headers["Cache-Control"] = "no-store"
        return document

    @app.get("/api/v1/documents", operation_id="listDocuments")
    def list_documents(owner: Caller, response: Response) -> list[AnalysisSummary]:
        response.headers["Cache-Control"] = "no-store"
        return storage().summaries(owner)

    @app.post("/api/v1/documents", operation_id="createDocument", status_code=201)
    def create_document(analysis: AnalysisSpec, owner: Caller, response: Response) -> AnalysisDocument:
        validate_references(owner, analysis)
        return response_document(storage().create(owner, analysis), response)

    @app.get("/api/v1/documents/{identifier}", operation_id="getDocument")
    def get_document(identifier: UUID, owner: Caller, response: Response) -> AnalysisDocument:
        try:
            document = storage().get(owner, identifier)
        except DocumentMissing:
            raise HTTPException(404, "Document unavailable") from None
        validate_references(owner, document.analysis)
        return response_document(document, response)

    @app.put("/api/v1/documents/{identifier}", operation_id="updateDocument")
    def update_document(
        identifier: UUID, analysis: AnalysisSpec, owner: Caller, response: Response,
        if_match: Annotated[str | None, Header()] = None,
    ) -> AnalysisDocument:
        if if_match is None:
            raise HTTPException(428, "Document revision required")
        if not (if_match.startswith('"') and if_match.endswith('"') and
                if_match[1:-1].isascii() and if_match[1:-1].isdigit() and len(if_match) <= 12):
            raise HTTPException(412, "Invalid document revision")
        validate_references(owner, analysis)
        try:
            document = storage().update(owner, identifier, int(if_match[1:-1]), analysis)
        except DocumentMissing:
            raise HTTPException(404, "Document unavailable") from None
        except RevisionConflict:
            raise HTTPException(412, "Document changed") from None
        return response_document(document, response)


    @app.get("/api/v1/documents/{identifier}/revisions", operation_id="listDocumentRevisions")
    def list_revisions(identifier: UUID, owner: Caller, response: Response) -> list[int]:
        response.headers["Cache-Control"] = "no-store"
        try:
            return storage().revisions(owner, identifier)
        except DocumentMissing:
            raise HTTPException(404, "Document unavailable") from None

    @app.get("/api/v1/documents/{identifier}/revisions/{revision}", operation_id="getDocumentRevision")
    def get_revision(identifier: UUID, revision: int, owner: Caller, response: Response) -> AnalysisDocument:
        try:
            document = storage().revision(owner, identifier, revision)
        except DocumentMissing:
            raise HTTPException(404, "Document revision unavailable") from None
        validate_references(owner, document.analysis)
        return response_document(document, response)
