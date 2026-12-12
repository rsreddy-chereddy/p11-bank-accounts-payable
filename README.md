# P11 · Bank Accounts Payable AI Governed System

The LLM only **reads** invoices (extraction → strict Pydantic schema → totals check). Every decision
is deterministic and governed: vendor master + bank-detail-change fraud check, duplicate check,
3-way match (PO/GRN/invoice, 2% price tolerance), **OPA** approval routing (auto ≤ ₹1L if clean,
AP manager ≤ ₹10L, CFO above, fraud review on any flag) with **segregation of duties**, **Keycloak**
roles, **Vault** secrets, **LiteLLM** model governance (aliases, fallback, budget), hash-chained audit
log with a verify endpoint, and LLM explanations built only from recorded facts.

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

---
Part of a set of 13 GenAI end-to-end projects, written from Krish Naik Academy course outlines.
`libs/aicommon/` is the shared library (settings, LLM factory with `LLM_PROVIDER` = openai, vertex,
databricks or litellm, guardrails, hash-chained audit log, chunking, Qdrant helpers).

Run the offline tests (fake LLMs, in-memory stores): `make install && make test`
