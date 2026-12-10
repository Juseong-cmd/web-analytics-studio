"""Management-only document APIs. These routes do not grant document access."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, HTTPException, Query, Response
from pydantic import Field, StringConstraints

from .document_access import DocumentForbidden, ShareGrant, Target, TargetKind
from .document_routes import authorized_analysis, document_errors
from .query.models import Principal, QueryModel

Group = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Reason = Literal["offboarding", "team_change", "access_cleanup", "other"]


class OwnershipTransfer(QueryModel):
    new_owner: Target
    expected_owner: Target
    expected_revision: int = Field(ge=1, le=2**31 - 1)
    reason: Reason


class ShareRevocation(QueryModel):
    kind: TargetKind
    target: Target
    reason: Reason


class ManagedDocument(QueryModel):
    owner: str
    revision: int
    shares: list[ShareGrant]


class DocumentEvent(QueryModel):
    sequence: int
    id: UUID
    actor: str
    action: Literal["grant", "revoke", "transfer"]
    kind: Literal["user", "group", "owner"]
    target: str
    recorded_at: datetime
    previous_owner: str | None = None
    reason: Reason | None = None


def add_document_admin_routes(app, caller, catalog, repository, operator_group, auditor_group):
    Caller = Annotated[Principal, Depends(caller)]

    def require(actor, group):
        if group is None or group not in actor.groups:
            raise HTTPException(403, "Document administration is not permitted")

    @app.get("/api/v1/admin/documents/{identifier}", operation_id="getManagedDocument")
    def get_managed_document(identifier: UUID, actor: Caller, response: Response) -> ManagedDocument:
        require(actor, operator_group)
        response.headers["Cache-Control"] = "no-store"
        with document_errors():
            owner, revision, shares = repository.managed_document(actor, identifier)
            return ManagedDocument(owner=owner, revision=revision, shares=shares)

    @app.post("/api/v1/admin/documents/{identifier}/transfer", status_code=204, operation_id="transferDocument")
    def transfer_document(identifier: UUID, request: OwnershipTransfer, actor: Caller) -> Response:
        require(actor, operator_group)
        if request.new_owner == actor.subject or request.new_owner == request.expected_owner:
            raise HTTPException(422, "Choose a different recipient")

        def validate_recipient(recipient, analysis):
            datasets = catalog(recipient)
            try:
                authorized_analysis(datasets, analysis)
            except HTTPException:
                raise DocumentForbidden from None
            return bool(datasets)

        with document_errors():
            repository.transfer_document(actor, identifier, request, validate_recipient)
        return Response(status_code=204, headers={"Cache-Control": "no-store"})

    @app.post("/api/v1/admin/documents/{identifier}/revoke-share", status_code=204, operation_id="revokeDocumentShare")
    def revoke_share(identifier: UUID, request: ShareRevocation, actor: Caller) -> Response:
        require(actor, operator_group)
        with document_errors():
            repository.revoke_managed_share(actor, identifier, request)
        return Response(status_code=204, headers={"Cache-Control": "no-store"})

    @app.get("/api/v1/admin/document-events", operation_id="listDocumentEvents")
    def list_events(
        actor: Caller, response: Response,
        limit: Annotated[int, Query(ge=1, le=100)] = 20,
        before: Annotated[int | None, Query(ge=1, le=2**63 - 1)] = None,
    ) -> list[DocumentEvent]:
        require(actor, auditor_group)
        response.headers["Cache-Control"] = "no-store"
        return [DocumentEvent(sequence=sequence, id=identifier, actor=subject, action=action, kind=kind,
                              target=target, recorded_at=recorded_at, reason=details.get("reason"),
                              previous_owner=details.get("previous_owner"))
                for sequence, identifier, subject, action, kind, target, recorded_at, details
                in repository.document_events(actor, limit, before)]
