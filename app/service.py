"""AP case lifecycle: submit -> extract -> controls -> route (policy) -> approve/reject (SoD) -> schedule payment.
Every transition is audited with who, what and why."""
from __future__ import annotations

import uuid
from dataclasses import asdict

from aicommon import AuditLogger, Guardrails

from .controls import run_controls
from .extract import ExtractionError, extract_invoice
from .policy import allow_approval, required_role


class APService:
    def __init__(self, llm, erp: dict, audit: AuditLogger):
        self.llm, self.erp, self.audit = llm, erp, audit
        self.cases: dict[str, dict] = {}            # Postgres in production
        self.rails = Guardrails(redact_pii=False)   # invoices legitimately contain bank details

    def submit(self, text: str, submitted_by: str) -> dict:
        cid = "AP-" + uuid.uuid4().hex[:8].upper()
        inj = self.rails.check_input(text[:8000])
        if not inj.allowed:
            case = {"id": cid, "status": "rejected_suspicious", "reason": inj.violations, "submitted_by": submitted_by}
            self.cases[cid] = case
            self.audit.log(submitted_by, "submit", cid, "rejected_suspicious", {"violations": inj.violations})
            return case
        try:
            inv = extract_invoice(self.llm, text)
        except ExtractionError as e:
            case = {"id": cid, "status": "needs_manual_entry", "reason": str(e), "submitted_by": submitted_by}
            self.cases[cid] = case
            self.audit.log(submitted_by, "submit", cid, "extraction_failed", {"error": str(e)})
            return case
        ctl = run_controls(inv, self.erp)
        route = required_role({"amount": inv.total_amount, "clean": ctl.clean, "fraud_flags": ctl.fraud_flags,
                               "submitted_by": submitted_by})
        status = "approved_auto" if route == "auto" else f"pending_{route}"
        case = {"id": cid, "status": status, "required_role": route, "submitted_by": submitted_by,
                "invoice": inv.model_dump(mode="json"), "controls": asdict(ctl), "approvals": []}
        self.cases[cid] = case
        self.audit.log(submitted_by, "submit", cid, status,
                       {"amount": inv.total_amount, "exceptions": ctl.exceptions, "fraud_flags": ctl.fraud_flags})
        if route == "auto":
            self._schedule(case, "policy:auto")
        return case

    def decide(self, cid: str, approver: dict, approve: bool, reason: str) -> dict:
        case = self.cases[cid]
        if not case["status"].startswith("pending_"):
            raise ValueError(f"case is {case['status']}")
        inp = {"amount": case["invoice"]["total_amount"], "clean": not case["controls"]["exceptions"],
               "fraud_flags": case["controls"]["fraud_flags"], "submitted_by": case["submitted_by"],
               "approver": approver}
        if approve and not allow_approval(inp):
            self.audit.log(approver["user"], "approve", cid, "denied_by_policy", {"roles": approver["roles"]})
            raise PermissionError("policy denies this approval (role or segregation of duties)")
        case["approvals"].append({"by": approver["user"], "approve": approve, "reason": reason})
        case["status"] = "approved" if approve else "rejected"
        self.audit.log(approver["user"], "approve" if approve else "reject", cid, case["status"], {"reason": reason})
        if approve:
            self._schedule(case, approver["user"])
        return case

    def explain(self, cid: str) -> str:
        c = self.cases[cid]
        return self.llm.invoke("Explain to an AP manager, in 3 bullet points, why this invoice is in its current "
                               f"state. Use only these facts: status={c['status']}, controls={c.get('controls')}, "
                               f"required_role={c.get('required_role')}").content

    def _schedule(self, case: dict, by: str):
        case["payment"] = {"batch": "NEFT-NEXT", "scheduled_by": by}   # hand-off to the payments system
        self.audit.log(by, "schedule_payment", case["id"], "scheduled", {"amount": case["invoice"]["total_amount"]})
