import json
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from httpx import ASGITransport, AsyncClient

from backend.app.impala_runtime import create_impala_app
from backend.app.query.models import QuerySpec
from backend.tests.test_impala_engine import Connection, Cursor


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_impala_app_verifies_principal_and_uses_tls(tmp_path, monkeypatch, anyio_backend):
    import impala.dbapi

    cursor = Cursor()
    connection = Connection(cursor)
    settings_path = tmp_path / "configuration.json"
    jwks_path = tmp_path / "jwks.json"
    issuer = "https://issuer.example"
    audience = "synthetic-analytics"
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    key = jwt.algorithms.RSAAlgorithm.to_jwk(private_key.public_key(), as_dict=True)
    jwks_path.write_text(json.dumps({"keys": [{**key, "kid": "current"}]}), encoding="utf-8")
    settings_path.write_text(json.dumps({
        "issuer": issuer,
        "audience": audience,
        "jwks_path": str(jwks_path),
        "impala_host": "analytics.example",
        "impala_port": 21050,
        "impala_auth": "LDAP",
        "datasets": [{
            "dataset": {"id": "energy", "title": "Energy",
                        "columns": [{"id": "region", "kind": "text"}]},
            "relation": ["examples", "energy"], "subjects": ["owner"], "policy_revision": "1",
        }],
    }), encoding="utf-8")
    monkeypatch.setenv("WAS_ANALYTICS_CONFIG_FILE", str(settings_path))
    monkeypatch.setenv("WAS_IMPALA_USER", "example-user")
    monkeypatch.setenv("WAS_IMPALA_PASSWORD", "synthetic-fixture-value")
    connections = []

    def connect(**options):
        connections.append(options)
        return connection

    monkeypatch.setattr(impala.dbapi, "connect", connect)
    now = int(time.time())

    def auth(subject):
        token = jwt.encode({
            "sub": subject, "aud": audience, "iss": issuer, "iat": now, "exp": now + 60,
            "client_id": "synthetic", "jti": "fixture",
        }, private_key, algorithm="RS256", headers={"typ": "at+jwt", "kid": "current"})
        return {"Authorization": "Bearer " + token}

    body = QuerySpec(dataset_id="energy", group_by="region", aggregation="count_rows").model_dump()
    async with AsyncClient(transport=ASGITransport(app=create_impala_app()),
                           base_url="http://test") as client:
        assert (await client.post("/api/v1/query", json=body, headers=auth("visitor"))).status_code == 404
        assert not connections
        response = await client.post("/api/v1/query", json=body, headers=auth("owner"))
        assert response.status_code == 200, response.text
        assert response.json()["cache"] == "bypass"
    assert len(connections) == 1
    assert connections[0]["verify_cert"] is True and connections[0]["use_ssl"] is True
    assert connections[0]["timeout"] == 20
    assert connections[0]["retries"] == 1
    assert cursor.query[0].startswith("SELECT `region`")
