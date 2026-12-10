import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from backend.app.identity import IdentityError, JwtAccessTokenIdentity
from backend.app.query.models import Principal

ISSUER = "https://issuer.example"
AUDIENCE = "analytics-example"


@pytest.fixture(scope="module")
def signing_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def test_delegated_access_token_is_verified(signing_key):
    key = jwt.algorithms.RSAAlgorithm.to_jwk(signing_key.public_key(), as_dict=True)
    identity = JwtAccessTokenIdentity(issuer=ISSUER, audience=AUDIENCE, jwks={"keys": [{**key, "kid": "a"}]})
    now = int(time.time())
    claims = {"sub": "analyst", "aud": AUDIENCE, "iss": ISSUER, "iat": now, "exp": now + 60,
              "client_id": "example-client", "jti": "example-token"}

    def token(payload, **headers):
        return jwt.encode({**claims, **payload}, signing_key, algorithm="RS256",
                          headers={"typ": "at+jwt", "kid": "a", **headers})

    assert identity.verify(token({})) == Principal(ISSUER, "analyst")
    groups = JwtAccessTokenIdentity(issuer=ISSUER, audience=AUDIENCE, groups_claim="groups",
                                     jwks={"keys": [{**key, "kid": "a"}]})
    assert groups.verify(token({"groups": ["reviewers", "reviewers"]})).groups == {"reviewers"}
    assert identity.verify(token({"groups": ["reviewers"]})).groups == set()
    with pytest.raises(IdentityError):
        groups.verify(token({"groups": "reviewers"}))
    for invalid in [
        token({"aud": "another-service"}), token({"iss": "https://other.example"}),
        token({"exp": now - 1}), token({}, typ="JWT"), token({}, kid="unknown"),
        token({"sub": ""}), "unverified",
    ]:
        with pytest.raises(IdentityError):
            identity.verify(invalid)
