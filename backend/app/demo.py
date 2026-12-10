"""Opt-in local application entry point for synthetic analysis."""

import os
from hmac import compare_digest
from pathlib import Path

import duckdb

from .identity import IdentityError
from .main import create_app
from .query.engines import DuckDBEngine
from .query.models import ColumnDefinition, DatasetGrant, DatasetSummary, Principal

DATASET = Path(__file__).resolve().parents[2] / "examples/datasets/energy-golden.csv"
DEMO_PRINCIPAL = Principal("local-synthetic", "demo")


class DemoIdentity:
    def __init__(self, token, principal=DEMO_PRINCIPAL):
        self._token = token.encode()
        self._principal = principal

    def verify(self, credential):
        if not compare_digest(self._token, credential.encode()):
            raise IdentityError
        return self._principal


def readings_connection():
    connection = duckdb.connect(config={
        "threads": "1", "autoload_known_extensions": "false", "autoinstall_known_extensions": "false",
    })
    try:
        connection.execute("CREATE TABLE readings AS SELECT * FROM read_csv_auto(?)", [str(DATASET)])
    except Exception:
        connection.close()
        raise
    return connection


def demo_grant():
    return DatasetGrant(
        DatasetSummary(
            id="energy_readings", title="Synthetic energy readings",
            columns=[ColumnDefinition(id="region", kind="text"), ColumnDefinition(id="source", kind="text"),
                     ColumnDefinition(id="amount", kind="integer")],
        ),
        ("readings",), "duckdb", "fixture-policy-1", "fixture-1",
    )


def create_demo(token):
    if not token:
        raise ValueError("Set WAS_DEMO_TOKEN for the synthetic demo")
    grant = demo_grant()
    return create_app(
        verifier=DemoIdentity(token), grants={DEMO_PRINCIPAL: {grant.summary.id: grant}},
        engines={"duckdb": DuckDBEngine(readings_connection)},
    )


def create_demo_from_env():
    return create_demo(os.environ.get("WAS_DEMO_TOKEN"))
