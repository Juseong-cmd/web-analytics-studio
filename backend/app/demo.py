"""Opt-in local application entry point for synthetic analysis."""

import os
from hmac import compare_digest
from pathlib import Path

import duckdb

from .documents import AnalysisSpec, MemoryDocuments, configured_documents
from .identity import IdentityError
from .main import create_app
from .query.engines import DuckDBEngine
from .query.models import ColumnDefinition, DatasetGrant, DatasetSummary, Principal

DATASET = Path(__file__).resolve().parents[2] / "examples/datasets/energy-golden.csv"
EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
DEMO_PRINCIPAL = Principal("local-synthetic", "demo")


class DemoIdentity:
    def __init__(self, token, principal=DEMO_PRINCIPAL, visitor_token=None):
        self._token = token.encode()
        self._principal = principal
        self._visitor = visitor_token.encode() if visitor_token else None

    def verify(self, credential):
        supplied = credential.encode()
        if compare_digest(self._token, supplied):
            return self._principal
        if self._visitor and compare_digest(self._visitor, supplied):
            return Principal(DEMO_PRINCIPAL.issuer, "visitor")
        raise IdentityError


def readings_connection():
    connection = duckdb.connect(config={
        "threads": "1", "autoload_known_extensions": "false", "autoinstall_known_extensions": "false",
    })
    try:
        connection.execute("CREATE TABLE readings AS SELECT * FROM read_csv_auto(?)", [str(DATASET)])
        connection.execute("CREATE TABLE energy_workspace AS SELECT * FROM read_csv_auto(?)",
                           [str(EXAMPLES / "datasets/energy-workspace.csv")])
    except Exception:
        connection.close()
        raise
    return connection


def demo_grant():
    return DatasetGrant(
        DatasetSummary(
            id="energy_readings", title="Synthetic energy readings",
            marking_available=True, columns=[ColumnDefinition(id="region", kind="text"), ColumnDefinition(id="source", kind="text"),
                     ColumnDefinition(id="amount", kind="integer")],
        ),
        ("readings",), "duckdb", "fixture-policy-1", "fixture-1", row_id="row_id",
    )


def create_demo(token, *, documents=None, uploads=None, visitor_token=None):
    if not token:
        raise ValueError("Set WAS_DEMO_TOKEN for the synthetic demo")
    grant = demo_grant()
    example_grant = DatasetGrant(
        DatasetSummary(id="energy_workspace", title="Energy workspace example", marking_available=True,
                       columns=[ColumnDefinition(id=name, kind=kind) for name, kind in (
                           ("month", "date"), ("region", "text"), ("source", "text"),
                           ("usage", "integer"), ("capacity", "integer"),
                       )]),
        ("energy_workspace",), "duckdb", "fixture-policy-1", "fixture-workspace-1", row_id="row_id",
    )
    example = AnalysisSpec.model_validate_json(
        (EXAMPLES / "documents/energy-workspace.json").read_text(encoding="utf-8")
    )
    shared = {grant.summary.id: grant, example_grant.summary.id: example_grant}
    principals = {DEMO_PRINCIPAL: shared}
    if visitor_token:
        if visitor_token == token:
            raise ValueError("Demo visitor token must differ")
        principals[Principal(DEMO_PRINCIPAL.issuer, "visitor")] = shared
    return create_app(
        verifier=DemoIdentity(token, visitor_token=visitor_token),
        grants=principals,
        example=example,
        engines={"duckdb": DuckDBEngine(readings_connection)},
        documents=documents if documents is not None else MemoryDocuments(), uploads=uploads, data_functions=True,
    )


def create_demo_from_env():
    from .uploads import configured_uploads
    return create_demo(os.environ.get("WAS_DEMO_TOKEN"), documents=configured_documents(),
                       uploads=configured_uploads(), visitor_token=os.environ.get("WAS_DEMO_VISITOR_TOKEN"))
