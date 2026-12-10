"""Deployment entry point for verified bearer credentials and Impala datasets."""

import os
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AnyUrl, AwareDatetime, BaseModel, ConfigDict, Field, UrlConstraints, field_validator, model_validator

from .document_admin import Group
from .documents import configured_documents
from .identity import JwtAccessTokenIdentity
from .main import create_app
from .query.engines import ImpalaEngine
from .query.models import DatasetGrant, DatasetSummary, Identifier, Principal


class Registration(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dataset: DatasetSummary
    relation: list[Identifier] = Field(min_length=2, max_length=2)
    subjects: list[str] = Field(min_length=1)
    policy_revision: str = Field(min_length=1)
    immutable_data_revision: str | None = None
    required_filter: Identifier | None = None
    stable_row_id: Identifier | None = None
    source_as_of: AwareDatetime | None = None


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    issuer: Annotated[AnyUrl, UrlConstraints(allowed_schemes=["https"])]
    audience: str = Field(min_length=1)
    jwks_path: Path
    groups_claim: Group | None = None
    document_operator_group: Group | None = None
    document_auditor_group: Group | None = None
    impala_host: str
    impala_port: int = Field(ge=1, le=65535)
    impala_auth: Literal["LDAP", "GSSAPI"]
    impala_tls_ca: Path | None = None
    datasets: list[Registration]

    @model_validator(mode="after")
    def document_admin_groups(self):
        if (self.document_operator_group or self.document_auditor_group) and not self.groups_claim:
            raise ValueError("Group claim is required for document administration")
        if self.document_operator_group and self.document_operator_group == self.document_auditor_group:
            raise ValueError("Document operator and audit groups must be separate")
        return self

    @field_validator("issuer")
    @classmethod
    def issuer_components(cls, issuer):
        if issuer.username or issuer.password or issuer.query is not None or issuer.fragment is not None:
            raise ValueError("Issuer cannot contain credentials, a query, or a fragment")
        return issuer


def create_impala_app():
    from json import loads

    from impala.dbapi import connect

    configuration = loads(Path(os.environ["WAS_ANALYTICS_CONFIG_FILE"]).read_text(encoding="utf-8"))
    settings = Settings.model_validate(configuration)
    # URL normalization must not alter the issuer claim.
    issuer = configuration["issuer"]
    verifier = JwtAccessTokenIdentity(
        issuer=issuer, audience=settings.audience, groups_claim=settings.groups_claim,
        jwks=loads(settings.jwks_path.read_text(encoding="utf-8")),
    )

    credentials = {}
    if settings.impala_auth == "LDAP":
        credentials = {"user": os.environ["WAS_IMPALA_USER"], "password": os.environ["WAS_IMPALA_PASSWORD"]}

    def connection():
        return connect(
            host=settings.impala_host, port=settings.impala_port, timeout=20,
            auth_mechanism=settings.impala_auth, use_ssl=True, verify_cert=True,
            ca_cert=str(settings.impala_tls_ca) if settings.impala_tls_ca else None,
            retries=1, **credentials,
        )

    grants = {}
    for item in settings.datasets:
        column_ids = [column.id for column in item.dataset.columns]
        if len(column_ids) != len(set(column_ids)) or (
            item.required_filter is not None and item.required_filter not in column_ids
        ):
            raise ValueError("Invalid registered columns")
        summary = item.dataset.model_copy(update={
            "marking_available": bool(item.stable_row_id and item.immutable_data_revision),
            "source_as_of": item.source_as_of,
            "type_editable": False, "published_at": None, "refresh_family_id": None, "refresh_run_id": None,
        })
        grant = DatasetGrant(summary, tuple(item.relation), "impala", item.policy_revision,
                             item.immutable_data_revision, item.required_filter, item.stable_row_id)
        for subject in item.subjects:
            datasets = grants.setdefault(Principal(issuer, subject), {})
            if item.dataset.id in datasets:
                raise ValueError("Duplicate dataset grant")
            datasets[item.dataset.id] = grant

    from .uploads import configured_uploads, upload_connection
    from .query.engines import DuckDBEngine

    app = create_app(verifier=verifier, grants=grants,
                      engines={"impala": ImpalaEngine(connection), "duckdb": DuckDBEngine(upload_connection)},
                      documents=configured_documents(), uploads=configured_uploads(),
                      operator_group=settings.document_operator_group, auditor_group=settings.document_auditor_group,
                      data_functions=os.environ.get("WAS_ENABLE_DATA_FUNCTIONS") == "1")

    if directory := os.environ.get("WAS_FRONTEND_DIST"):
        from .web import serve_workspace
        serve_workspace(app, directory)
    return app
