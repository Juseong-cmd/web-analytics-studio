"""Web Analytics Studio HTTP entry point."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from .document_routes import add_document_routes, document_errors
from .documents import AnalysisSpec
from .identity import DenyIdentity, IdentityError, IdentityVerifier
from .query.expressions import AGGREGATES, FUNCTIONS, Compiler, ExpressionError
from .query.models import ExpressionAdvice, ExpressionCheck, DatasetSummary, Principal, QueryResponse, QuerySpec, RowQuery, RowResult
from .query.planner import InvalidQuery, calculated_fields, identifier
from .query.service import QueryService, QueryUnavailable
from .request_limits import LimitJsonRequests


class HealthResponse(BaseModel):
    status: Literal["ok"]


def create_app(*, verifier: IdentityVerifier | None = None, grants=None, engines=None, documents=None, uploads=None, example=None) -> FastAPI:
    app = FastAPI(title="Web Analytics Studio", version="0.1.0")
    app.add_middleware(LimitJsonRequests)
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
        return {"uploads": uploads is not None, "example": example is not None, "documents": documents is not None}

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
                                                     if name not in AGGREGATES and name != "moving_avg"]
        try:
            if spec.grouped:
                columns.update({item.name: result.kind for item, result in
                                calculated_fields(spec.calculations, columns, identifier, grant.row_id)})
            output, window = Compiler(columns, identifier).compile(spec.formula, grouped=spec.grouped)
            if window and (not spec.group_by or spec.split_by or spec.shape_by or spec.size_by or spec.comparison_measure):
                raise ExpressionError("Moving average requires a single group axis")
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

    @app.post("/api/v1/query", operation_id="executeQuery", response_model_exclude_unset=True)
    def execute_query(
        spec: QuerySpec, principal: Annotated[Principal, Depends(caller)], response: Response,
        x_analysis_document: Annotated[UUID | None, Header()] = None,
    ) -> QueryResponse:
        response.headers["Cache-Control"] = "no-store"
        require_document(principal, x_analysis_document)
        grant = catalog(principal).get(spec.dataset_id)
        if grant is None:
            raise HTTPException(status_code=404, detail="Dataset unavailable")
        try:
            result = queries.execute(principal, grant, spec)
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
        grant = catalog(principal).get(spec.query.dataset_id)
        if grant is None:
            raise HTTPException(404, "Dataset unavailable")
        try:
            return queries.rows(grant, spec)
        except InvalidQuery as error:
            raise HTTPException(422, str(error)) from None
        except QueryUnavailable:
            raise HTTPException(503, "Query temporarily unavailable") from None

    add_document_routes(app, caller, catalog, documents)
    if uploads is not None:
        from .uploads import add_upload_routes
        add_upload_routes(app, caller, uploads)
    return app


app = create_app()
