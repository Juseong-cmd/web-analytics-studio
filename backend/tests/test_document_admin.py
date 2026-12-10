import asyncio
import os
import time
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from backend.app.demo import demo_grant
from backend.app.documents import MemoryDocuments, PostgresDocuments
from backend.app.identity import IdentityError, JwtAccessTokenIdentity
from backend.app.impala_runtime import Settings
from backend.app.main import create_app
from backend.app.query.models import Principal


def test_document_admin_configuration_fails_closed():
    config = {
        "issuer": "https://example.invalid", "audience": "application", "jwks_path": "jwks.json",
        "impala_host": "example.invalid", "impala_port": 21050, "impala_auth": "GSSAPI", "datasets": [],
        "document_operator_group": "operators",
    }
    with pytest.raises(ValidationError, match="Group claim is required"):
        Settings.model_validate(config)
    with pytest.raises(ValidationError, match="must be separate"):
        Settings.model_validate({**config, "groups_claim": "groups", "document_auditor_group": "operators"})
    with pytest.raises(ValueError, match="requires PostgreSQL"):
        create_app(documents=MemoryDocuments(), operator_group="operators")
    assert not any(path.startswith("/api/v1/admin") for path in create_app().openapi()["paths"])


def test_postgres_admin_authorization_transfer_and_audit(monkeypatch):
    dsn = os.environ.get("WAS_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("Set WAS_TEST_POSTGRES_DSN to run PostgreSQL document administration tests")
    repo = PostgresDocuments(dsn)
    repo.initialize()
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key(), as_dict=True)
    jwks = {"keys": [{**jwk, "kid": "test"}]}
    issuer = f"https://{uuid4().hex}.example.invalid"
    foreign_issuer = f"https://{uuid4().hex}.example.invalid"
    verifiers = [JwtAccessTokenIdentity(issuer=iss, audience="application", jwks=jwks, groups_claim="groups")
                 for iss in (issuer, foreign_issuer)]

    class TwoIssuers:
        def verify(self, token):
            for verifier in verifiers:
                try:
                    return verifier.verify(token)
                except IdentityError:
                    pass
            raise IdentityError

    def headers(subject, *groups, iss=issuer):
        now = int(time.time())
        value = jwt.encode({"iss": iss, "aud": "application", "sub": subject, "iat": now,
                            "exp": now + 120, "jti": str(uuid4()), "client_id": "test", "groups": list(groups)},
                           key, algorithm="RS256", headers={"typ": "at+jwt", "kid": "test"})
        return {"Authorization": f"Bearer {value}"}

    old = headers("old")
    new = headers("new")
    operator = headers("operator", "operators")
    auditor = headers("auditor", "auditors")
    foreign = headers("foreign", "operators", "auditors", iss=foreign_issuer)
    grant = demo_grant()
    access = {grant.summary.id: grant}
    app = create_app(verifier=TwoIssuers(), documents=repo, operator_group="operators", auditor_group="auditors",
                     grants={Principal(issuer, subject): access for subject in ("old", "new")})

    async def run():
        async with AsyncClient(transport=ASGITransport(app=app, raise_app_exceptions=False),
                               base_url="http://test") as client:
            spec = {"title": "Private contents", "pages": [
                {"id": str(uuid4()), "title": "Confidential page", "visualizations": [
                    {"id": str(uuid4()), "title": "Private chart", "kind": "kpi",
                     "query": {"dataset_id": grant.summary.id, "aggregation": "count_rows"}}
                ]}
            ]}
            created = await client.post("/api/v1/documents", json=spec, headers=old)
            assert created.status_code == 201, created.text
            identifier = created.json()["id"]
            main = f"/api/v1/documents/{identifier}"
            managed = f"/api/v1/admin/documents/{identifier}"
            events = "/api/v1/admin/document-events"
            action = {"new_owner": "new", "expected_owner": "old", "expected_revision": 1, "reason": "offboarding"}
            assert (await client.get(managed)).status_code == 401
            assert (await client.get(managed, headers={**old, "X-Role": "operators"})).status_code == 403
            assert (await client.get(managed, headers=auditor)).status_code == 403
            assert (await client.get(events, headers=operator)).status_code == 403
            assert (await client.get(managed, headers=foreign)).status_code == 404
            assert (await client.get(main, headers=operator)).status_code == 404
            assert (await client.get(main + "/export", headers=auditor)).status_code == 404

            for target in ("retained", "obsolete"):
                share = {"target": target, "kind": "user", "role": "viewer"}
                assert (await client.put(main + "/shares", json=share, headers=old)).status_code == 204
            inspected = await client.get(managed, headers=operator)
            assert inspected.json()["owner"] == "old" and "analysis" not in inspected.json()
            assert inspected.headers["cache-control"] == "no-store"

            assert (await client.post(managed + "/transfer", json=action, headers=auditor)).status_code == 403
            assert (await client.post(managed + "/transfer", json=action, headers=foreign)).status_code == 404
            assert (await client.post(managed + "/transfer", headers=operator,
                                      json={**action, "new_owner": "unregistered"})).status_code == 403
            assert (await client.post(managed + "/transfer", headers=operator,
                                      json={**action, "new_owner": "operator"})).status_code == 422
            assert (await client.post(managed + "/transfer", headers=operator,
                                      json={**action, "expected_revision": 2})).status_code == 412

            def fail_audit(*args):
                raise RuntimeError("synthetic audit failure")

            with monkeypatch.context() as patch:
                patch.setattr(repo, "_audit", fail_audit)
                assert (await client.post(managed + "/transfer", json=action, headers=operator)).status_code == 500
            unchanged = await client.get(main, headers=old)
            assert unchanged.json()["revision"] == 1
            assert (await client.get(main, headers=new)).status_code == 404

            results = await asyncio.gather(*(client.post(managed + "/transfer", json=action, headers=operator)
                                             for _ in range(2)))
            assert sorted(response.status_code for response in results) == [204, 412]
            assert (await client.get(main, headers=old)).status_code == 404
            assert (await client.get(main + "/revisions", headers=new)).json() == [2, 1]
            assert (await client.get(main, headers=new)).json()["access"]["role"] == "owner"
            assert {item["target"] for item in (await client.get(main + "/shares", headers=new)).json()} == {"retained", "obsolete"}

            revoked = {"kind": "user", "target": "obsolete", "reason": "access_cleanup"}
            for _ in range(2):
                assert (await client.post(managed + "/revoke-share", json=revoked, headers=operator)).status_code == 204
            assert (await client.get(main, headers=headers("obsolete"))).status_code == 404
            assert (await client.get(main, headers=headers("retained"))).status_code == 200
            assert (await client.get(events, headers=foreign)).json() == []
            first = (await client.get(events, params={"limit": 2}, headers=auditor)).json()
            second = (await client.get(events, params={"limit": 2, "before": first[-1]["sequence"]},
                                       headers=auditor)).json()
            assert [row["action"] for row in first + second] == ["revoke", "transfer", "grant", "grant"]
            assert first[0]["reason"] == "access_cleanup"
            assert first[1]["previous_owner"] == "old" and first[1]["target"] == "new"
            assert all(row["id"] == identifier for row in first + second)
            assert (await client.get(events, params={"limit": 101}, headers=auditor)).status_code == 422

    asyncio.run(run())
