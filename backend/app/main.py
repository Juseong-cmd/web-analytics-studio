"""Web Analytics Studio HTTP entry point."""

from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from .identity import DenyIdentity, IdentityError, IdentityVerifier
from .query.models import DatasetSummary, Principal, QueryResponse, QuerySpec
from .query.planner import InvalidQuery
from .query.service import QueryService, QueryUnavailable


class HealthResponse(BaseModel):
    status: Literal["ok"]


def create_app(*, verifier: IdentityVerifier | None = None, grants=None, engines=None) -> FastAPI:
    app = FastAPI(title="Web Analytics Studio", version="0.1.0")
    security = HTTPBearer(auto_error=False)
    identity = verifier if verifier is not None else DenyIdentity()
    catalog = {} if grants is None else grants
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

    @app.get("/api/v1/datasets", operation_id="listDatasets")
    def list_datasets(principal: Annotated[Principal, Depends(caller)], response: Response) -> list[DatasetSummary]:
        response.headers["Cache-Control"] = "no-store"
        return [grant.summary for grant in catalog.get(principal, {}).values()]

    @app.post("/api/v1/query", operation_id="executeQuery")
    def execute_query(
        spec: QuerySpec, principal: Annotated[Principal, Depends(caller)], response: Response,
    ) -> QueryResponse:
        response.headers["Cache-Control"] = "no-store"
        grant = catalog.get(principal, {}).get(spec.dataset_id)
        if grant is None:
            raise HTTPException(status_code=404, detail="Dataset unavailable")
        try:
            return queries.execute(principal, grant, spec)
        except InvalidQuery as error:
            raise HTTPException(status_code=422, detail=str(error)) from None
        except QueryUnavailable:
            raise HTTPException(status_code=503, detail="Query temporarily unavailable") from None

    return app


app = create_app()
