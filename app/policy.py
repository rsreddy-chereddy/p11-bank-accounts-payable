"""Policy client: OPA (docker compose service) when OPA_URL is set, else an identical Python copy."""
from __future__ import annotations

import os

import httpx

AUTO_LIMIT, MANAGER_LIMIT = 100_000, 1_000_000


def required_role(inp: dict) -> str:
    if os.getenv("OPA_URL"):
        return _opa("required_role", inp)
    if inp["fraud_flags"]:
        return "fraud_review"
    if inp["amount"] > MANAGER_LIMIT:
        return "cfo"
    if inp["clean"] and inp["amount"] <= AUTO_LIMIT:
        return "auto"
    return "ap_manager"


def allow_approval(inp: dict) -> bool:
    if os.getenv("OPA_URL"):
        return bool(_opa("allow_approval", inp))
    if inp["approver"]["user"] == inp["submitted_by"]:
        return False
    role = required_role(inp)
    roles = set(inp["approver"]["roles"])
    return role in roles or (role == "ap_manager" and "cfo" in roles)


def _opa(rule: str, inp: dict):
    r = httpx.post(f"{os.environ['OPA_URL']}/v1/data/ap/approval/{rule}", json={"input": inp}, timeout=3)
    r.raise_for_status()
    return r.json().get("result")
