"""Human identity governance: verify Keycloak-issued JWTs (RS256 via the realm's JWKS) and read realm roles.
AUTH_MODE=dev accepts X-Dev-User / X-Dev-Roles headers for local testing only."""
from __future__ import annotations

import os
from functools import lru_cache

import jwt
from fastapi import Header, HTTPException

KEYCLOAK_URL = os.getenv("KEYCLOAK_URL", "http://keycloak:8080")
REALM = os.getenv("KEYCLOAK_REALM", "bank")
AUDIENCE = os.getenv("KEYCLOAK_AUDIENCE", "ap-api")


@lru_cache
def _jwks() -> jwt.PyJWKClient:
    return jwt.PyJWKClient(f"{KEYCLOAK_URL}/realms/{REALM}/protocol/openid-connect/certs")


def current_user(authorization: str | None = Header(default=None), x_dev_user: str | None = Header(default=None),
                 x_dev_roles: str | None = Header(default=None)) -> dict:
    if os.getenv("AUTH_MODE") == "dev":
        return {"user": x_dev_user or "dev", "roles": (x_dev_roles or "ap_clerk").split(",")}
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "missing token")
    token = authorization[7:]
    try:
        key = _jwks().get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, key, algorithms=["RS256"], audience=AUDIENCE,
                            issuer=f"{os.getenv('KEYCLOAK_PUBLIC_URL', KEYCLOAK_URL)}/realms/{REALM}")
    except jwt.PyJWTError as e:
        raise HTTPException(401, f"invalid token: {e}") from e
    return {"user": claims.get("preferred_username"), "roles": claims.get("realm_access", {}).get("roles", [])}


def require(user: dict, *roles: str):
    if not set(roles) & set(user["roles"]):
        raise HTTPException(403, f"needs one of {roles}")
