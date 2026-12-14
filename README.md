# P11 · Bank Accounts Payable AI Governed System

> A governed accounts-payable system for a bank: the LLM only reads invoices, while every payment decision is deterministic, policy-driven and audited.

![Python](https://img.shields.io/badge/python-3.11-blue)
![Tests](https://img.shields.io/badge/tests-offline%20%E2%9C%93-brightgreen)
![Status](https://img.shields.io/badge/status-portfolio%20project-informational)

## Overview

Invoice processing is a target for fraud, so the AI must not make payment decisions. Here the LLM only extracts invoice data into a strict Pydantic schema, followed by a totals check. Everything after that is governed: vendor master checks and bank-detail-change fraud detection, duplicate detection, a 3-way match of PO, goods receipt and invoice with a 2% price tolerance, and OPA approval routing (automatic up to ₹1 lakh if clean, AP manager up to ₹10 lakh, CFO above, fraud review on any flag). Segregation of duties is enforced with Keycloak roles, secrets come from Vault, LiteLLM governs model access, and a hash-chained audit log can be verified through an API.

## Architecture

```mermaid
flowchart LR
    INV["Invoice"] --> EX["LLM extraction<br/>strict schema + totals"] --> VM["Vendor master<br/>bank-change fraud check"] --> DUP["Duplicate check"] --> M3["3-way match<br/>PO / GRN / invoice"]
    M3 --> OPA{"OPA routing"}
    OPA -- "≤ ₹1L, clean" --> AUTO["Auto-approve"]
    OPA -- "≤ ₹10L" --> MGR["AP manager"]
    OPA -- "> ₹10L" --> CFO["CFO"]
    OPA -- flag --> FR["Fraud review"]
    KC["Keycloak SoD"] -.-> MGR & CFO
    AUTO & MGR & CFO & FR --> AUD["Hash-chained audit<br/>verify endpoint"]
```

## Highlights

- LLM confined to extraction into a validated schema; explanations are built only from recorded facts
- Fraud controls: bank-detail changes, duplicates and 3-way match with price tolerance
- OPA approval routing by amount and risk, with Rego unit tests
- Segregation of duties with Keycloak roles (submitter cannot approve), Vault for secrets
- LiteLLM model governance (aliases, fallback, budget) and a verifiable hash-chained audit log

## Tech stack

| Area | Tools |
|---|---|
| Extraction | OpenAI / Gemini via LiteLLM, Pydantic |
| Policy | Open Policy Agent (Rego) |
| Identity | Keycloak (OIDC, roles) |
| Secrets | HashiCorp Vault |
| Serving | FastAPI, Docker Compose |

## Repository layout

| Path | Purpose |
|---|---|
| `app/extract.py` | LLM extraction into a strict schema |
| `app/controls.py` | Vendor, fraud, duplicate and 3-way match controls |
| `app/policy.py` | OPA approval routing |
| `app/auth.py` | Keycloak JWT roles and segregation of duties |
| `app/secrets.py` | Vault or environment secrets |
| `app/service.py`, `app/api.py` | Invoice workflow and API |
| `policy/` | Rego policy and tests |
| `governance/` | Keycloak realm and LiteLLM config |
| `libs/aicommon/` | Shared library (see below) |
| `tests/` | Offline tests |

## Quick start

Requires Python 3.11+. Copy `.env.example` to `.env` and fill in the provider keys you use.

```bash
cp .env.example .env
docker compose -f docker-compose.yml up --build   
TOKEN=$(curl -s -d client_id=ap-api -d username=clerk1 -d password=clerk1-dev -d grant_type=password \
  http://localhost:8081/realms/bank/protocol/openid-connect/token | jq -r .access_token)
curl -X POST localhost:8080/invoices -H "Authorization: Bearer $TOKEN" -F file=@sample_invoice.txt
curl localhost:8080/invoices -H "Authorization: Bearer $TOKEN"
# approve as mgr2 (a different user from the submitter), verify the audit chain as auditor1
curl localhost:8080/audit/verify -H "Authorization: Bearer $AUDITOR_TOKEN"
opa test policy/ -v ; PYTHONPATH=. pytest -q tests       # offline unit tests (no Keycloak/OPA needed)
AUTH_MODE=dev uvicorn app.api:app --port 8080            # local API without Keycloak: send X-Dev-User / X-Dev-Roles
docker compose -f docker-compose.yml down -v
```

## Tests

The test suite runs fully offline with fake LLMs and in-memory stores, so no API keys or cloud resources are needed.

```bash
make install && make test
opa test policy/ -v        # policy unit tests (needs the OPA CLI)
```

## Shared library

`libs/aicommon/` is a small shared package used across the series: typed settings, an LLM factory (`LLM_PROVIDER` = `openai`, `vertex`, `databricks` or `litellm`), guardrails, a hash-chained audit log, chunking helpers and Qdrant utilities.

## About

Part of a 13-project series of end-to-end GenAI systems built by [@rsreddy-chereddy](https://github.com/rsreddy-chereddy), following Krish Naik Academy course outlines. All sample data is synthetic.
