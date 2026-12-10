from typing import Protocol

from .query.models import Principal


class IdentityError(Exception):
    pass


class IdentityVerifier(Protocol):
    def verify(self, credential: str) -> Principal: ...


class DenyIdentity:
    def verify(self, credential: str) -> Principal:
        raise IdentityError


class JwtAccessTokenIdentity:
    """Verify an explicit RFC 9068 RS256 contract with deployment-supplied keys."""

    def __init__(self, *, issuer: str, audience: str, jwks: dict, groups_claim: str | None = None):
        import jwt

        if not issuer or not audience:
            raise ValueError("Token issuer and audience are required")
        self._issuer = issuer
        self._audience = audience
        self._groups_claim = groups_claim
        self._keys = {}
        for item in jwks["keys"]:
            if (
                item.get("kty") == "RSA" and item.get("use", "sig") == "sig"
                and item.get("alg", "RS256") == "RS256" and item.get("kid")
                and ("key_ops" not in item or "verify" in item["key_ops"])
            ):
                if item["kid"] in self._keys:
                    raise ValueError("Duplicate signing key")
                self._keys[item["kid"]] = jwt.PyJWK.from_dict(item, algorithm="RS256").key
        if not self._keys:
            raise ValueError("No RS256 verification keys configured")

    def verify(self, credential: str) -> Principal:
        import jwt

        if len(credential) > 8192:
            raise IdentityError
        try:
            header = jwt.get_unverified_header(credential)
            if header.get("typ") not in ("at+jwt", "application/at+jwt") or header.get("alg") != "RS256":
                raise IdentityError
            claims = jwt.decode(
                credential, self._keys[header["kid"]], algorithms=["RS256"],
                audience=self._audience, issuer=self._issuer,
                options={"require": ["iss", "sub", "aud", "exp", "iat", "client_id", "jti"],
                         "enforce_minimum_key_length": True},
            )
        except (jwt.PyJWTError, KeyError, TypeError, ValueError):
            raise IdentityError from None
        if any(not isinstance(claims[name], str) or not claims[name].strip()
               for name in ("sub", "client_id", "jti")):
            raise IdentityError
        groups = claims.get(self._groups_claim, []) if self._groups_claim else []
        if not isinstance(groups, list) or len(groups) > 200 or any(
            not isinstance(group, str) or not group or len(group) > 200 for group in groups
        ):
            raise IdentityError
        return Principal(self._issuer, claims["sub"], frozenset(groups))
