from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from aicommon import AuditLogger, get_chat_model, get_settings

from .auth import current_user, require
from .service import APService

app = FastAPI(title="Governed Accounts Payable")


@lru_cache
def svc() -> APService:
    erp = json.loads((Path(__file__).parent.parent / "data" / "erp.json").read_text())
    return APService(get_chat_model(), erp, AuditLogger(get_settings().audit_log_path))


class Decision(BaseModel):
    approve: bool
    reason: str = Field(min_length=5)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/invoices")
async def submit(file: UploadFile = File(...), user: dict = Depends(current_user)):
    require(user, "ap_clerk", "ap_manager")
    data = await file.read()
    if file.filename.lower().endswith(".pdf"):
        import io

        from pypdf import PdfReader
        text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)
    else:
        text = data.decode(errors="ignore")
    return svc().submit(text, user["user"])


@app.get("/invoices")
def list_cases(status: str | None = None, user: dict = Depends(current_user)):
    require(user, "ap_clerk", "ap_manager", "cfo", "auditor", "fraud_review")
    return [c for c in svc().cases.values() if not status or c["status"] == status]


@app.post("/invoices/{cid}/decision")
def decide(cid: str, d: Decision, user: dict = Depends(current_user)):
    try:
        return svc().decide(cid, user, d.approve, d.reason)
    except KeyError:
        raise HTTPException(404)
    except PermissionError as e:
        raise HTTPException(403, str(e))
    except ValueError as e:
        raise HTTPException(409, str(e))


@app.get("/invoices/{cid}/explain")
def explain(cid: str, user: dict = Depends(current_user)):
    return {"explanation": svc().explain(cid)}


@app.get("/audit/verify")
def verify(user: dict = Depends(current_user)):
    require(user, "auditor")
    return {"chain_intact": svc().audit.verify()}
