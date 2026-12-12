"""Secrets governance: read credentials from HashiCorp Vault (KV v2) when VAULT_ADDR is set, else env vars.
Nothing secret lives in code, images or .env in production."""
from __future__ import annotations

import os
from functools import lru_cache


@lru_cache
def _vault():
    import hvac
    client = hvac.Client(url=os.environ["VAULT_ADDR"], token=os.getenv("VAULT_TOKEN"))
    if os.getenv("VAULT_ROLE_ID"):                                  # AppRole for services
        client.auth.approle.login(role_id=os.environ["VAULT_ROLE_ID"], secret_id=os.environ["VAULT_SECRET_ID"])
    return client


def get_secret(name: str, path: str = "ap-system") -> str | None:
    if os.getenv("VAULT_ADDR"):
        data = _vault().secrets.kv.v2.read_secret_version(path=path, mount_point="secret")
        return data["data"]["data"].get(name)
    return os.getenv(name.upper())
