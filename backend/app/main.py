"""Web Analytics Studio HTTP entry point."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from .document_routes import add_document_routes, document_errors, validate_relationship
from .documents import AnalysisSpec, PostgresDocuments
from .document_admin import add_document_admin_routes
from .identity import DenyIdentity, IdentityError, IdentityVerifier
from .query.expressions import AGGREGATES, FUNCTIONS, WINDOW_FUNCTIONS, Compiler, ExpressionError
from .query.models import ExpressionAdvice, ExpressionCheck, DatasetSummary, FilterSpec, Principal, QueryResponse, QuerySpec, RowQuery, RowResult
from .query.planner import InvalidQuery, calculated_fields, group_value, identifier
from .query.service import QueryService, QueryUnavailable
from .request_limits import LimitJsonRequests
from .operations import OperationsLog, add_readiness


class HealthResponse(BaseModel):
    status: Literal["ok"]


def create_app(
    *, verifier: IdentityVerifier | None = None, grants=None, engines=None, documents=None,
    uploads=None, example=None, operator_group=None, auditor_group=None, data_functions=False,
) -> FastAPI:
    app = FastAPI(title="Web Analytics Studio", version="0.1.0")
    app.add_middleware(LimitJsonRequests)
    app.add_middleware(OperationsLog)
    add_readiness(app, documents, uploads)
    security = HTTPBearer(auto_error=False)
    identity = verifier if verifier is not None else DenyIdentity()
    registered = {} if grants is None else grants

    def catalog(principal):
        datasets = registered.get(principal, {})
        return datasets if uploads is None else {**datasets, **uploads.grants(principal)}
    queries = QueryService({} if engines is None else engines)

    def caller(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)]) -> Principal:
        try:
            if credentials is None:
                raise IdentityError
            return identity.verify(credentials.credentials)
        except IdentityError:
            raise HTTPException(
                status_code=401, detail="Authentication required", headers={"WWW-Authenticate": "Bearer"}
            ) from None

    @app.get("/api/health", response_model=HealthResponse, operation_id="getHealth")
    def get_health() -> HealthResponse:
        return HealthResponse(status="ok")

    @app.get("/api/v1/capabilities", operation_id="getCapabilities")
    def get_capabilities(principal: Annotated[Principal, Depends(caller)], response: Response) -> dict[str, bool]:
        response.headers["Cache-Control"] = "no-store"
        return {"uploads": uploads is not None, "example": example is not None, "documents": documents is not None,
                "data_functions": data_functions and uploads is not None}

    if example is not None:
        @app.get("/api/v1/example", operation_id="getExample")
        def get_example(principal: Annotated[Principal, Depends(caller)], response: Response) -> AnalysisSpec:
            response.headers["Cache-Control"] = "no-store"
            return example

    @app.get("/api/v1/datasets", operation_id="listDatasets")
    def list_datasets(principal: Annotated[Principal, Depends(caller)], response: Response) -> list[DatasetSummary]:
        response.headers["Cache-Control"] = "no-store"
        return [grant.summary for grant in catalog(principal).values()]

    @app.post("/api/v1/expressions/check", operation_id="checkExpression")
    def check_expression(spec: ExpressionCheck, principal: Annotated[Principal, Depends(caller)],
                         response: Response) -> ExpressionAdvice:
        response.headers["Cache-Control"] = "no-store"
        grant = catalog(principal).get(spec.dataset_id)
        if grant is None:
            raise HTTPException(404, "Dataset unavailable")
        columns = {column.id: column.kind for column in grant.summary.columns}
        functions = FUNCTIONS if spec.grouped else [name for name in FUNCTIONS
                                                     if name not in AGGREGATES and name not in WINDOW_FUNCTIONS]
        try:
            if spec.calculations:
                columns.update({item.name: result.kind for item, result in
                                calculated_fields(spec.calculations, columns, identifier, grant.row_id, grant.engine)})
            output, window = Compiler(columns, identifier, grant.engine).compile(spec.formula, grouped=spec.grouped)
            if window and (not spec.group_by or spec.split_by or spec.shape_by or spec.size_by or spec.comparison_measure):
                raise ExpressionError("Window functions require a single group axis")
            return ExpressionAdvice(columns=list(columns), functions=functions, kind=output.kind)
        except ExpressionError as error:
            return ExpressionAdvice(columns=list(columns), functions=functions, error=str(error),
                                    line=error.line, column=error.column)

    def require_document(principal, identifier):
        if identifier is not None:
            if documents is None:
                raise HTTPException(503, "Document storage is unavailable")
            with document_errors():
                documents.access(principal, identifier)

    def resolve_scope(principal, spec):
        grants = catalog(principal)
        target = grants.get(spec.dataset_id)
        if target is None:
            raise HTTPException(404, "Dataset unavailable")
        scope = spec.related_scope
        if scope is None:
            return spec, target
        if scope.source_dataset == spec.dataset_id or len(spec.filters) >= 16:
            raise InvalidQuery("Relationship requires a different dataset and room for one filter")
        source, kind = validate_relationship(
            grants, scope.source_dataset, scope.source_column, spec.dataset_id, scope.target_column,
        )
        keys = queries.execute(principal, source, QuerySpec(
            dataset_id=scope.source_dataset, group_by=scope.source_column, aggregation="count_rows",
            filters=scope.filters, selection=scope.selection, calculations=scope.calculations, limit=51,
        ))
        values = [group_value(kind, row.group) for row in keys.rows if row.group is not None]
        if keys.truncated or len(values) > 50:
            raise InvalidQuery("Relationship exceeds 50 matching keys. Narrow the source analysis.")
        filters = list(spec.filters)
        if values:
            filters.append(FilterSpec(column=scope.target_column, operator="in", values=values))
        return spec.model_copy(update={"filters": filters, "empty_scope": spec.empty_scope or not values}), target

    @app.post("/api/v1/query", operation_id="executeQuery", response_model_exclude_unset=True)
    def execute_query(
        spec: QuerySpec, principal: Annotated[Principal, Depends(caller)], response: Response,
        x_analysis_document: Annotated[UUID | None, Header()] = None,
    ) -> QueryResponse:
        response.headers["Cache-Control"] = "no-store"
        require_document(principal, x_analysis_document)
        try:
            resolved, grant = resolve_scope(principal, spec)
            result = queries.execute(principal, grant, resolved)
            if grant.row_id and grant.data_revision:
                return result.model_copy(update={"source_revision": grant.data_revision})
            return result
        except InvalidQuery as error:
            raise HTTPException(status_code=422, detail=str(error)) from None
        except QueryUnavailable:
            raise HTTPException(status_code=503, detail="Query temporarily unavailable") from None

    @app.post("/api/v1/rows", operation_id="queryRows")
    def query_rows(
        spec: RowQuery, principal: Annotated[Principal, Depends(caller)], response: Response,
        x_analysis_document: Annotated[UUID | None, Header()] = None,
    ) -> RowResult:
        response.headers["Cache-Control"] = "no-store"
        require_document(principal, x_analysis_document)
        try:
            resolved, grant = resolve_scope(principal, spec.query)
            return queries.rows(grant, spec.model_copy(update={"query": resolved}))
        except InvalidQuery as error:
            raise HTTPException(422, str(error)) from None
        except QueryUnavailable:
            raise HTTPException(503, "Query temporarily unavailable") from None

    add_document_routes(app, caller, catalog, documents)
    if operator_group is not None or auditor_group is not None:
        if not isinstance(documents, PostgresDocuments):
            raise ValueError("Document administration requires PostgreSQL")
        add_document_admin_routes(app, caller, catalog, documents, operator_group, auditor_group)
    if uploads is not None:
        from .uploads import add_upload_routes
        add_upload_routes(app, caller, uploads)
        if data_functions:
            from .function_registry import FunctionRegistry, add_function_routes
            add_function_routes(app, caller, catalog, queries, uploads, FunctionRegistry())
    return app


app = create_app()
