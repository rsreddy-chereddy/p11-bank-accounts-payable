"""Deterministic AP controls: vendor master, bank-detail change (BEC fraud), duplicates, 3-way match."""
from __future__ import annotations

from dataclasses import dataclass, field

from .extract import Invoice

PRICE_TOLERANCE = 0.02      # 2% price variance allowed
QTY_TOLERANCE = 0           # must not bill more than received


@dataclass
class ControlResult:
    vendor_id: str | None = None
    passed: list[str] = field(default_factory=list)
    exceptions: list[str] = field(default_factory=list)
    fraud_flags: list[str] = field(default_factory=list)

    @property
    def clean(self) -> bool:
        return not self.exceptions and not self.fraud_flags


def run_controls(inv: Invoice, erp: dict) -> ControlResult:
    r = ControlResult()
    po = erp["purchase_orders"].get(inv.po_number or "")
    if not po:
        r.exceptions.append(f"PO {inv.po_number} not found (non-PO invoices need manual coding)")
        return r
    r.vendor_id = po["vendor_id"]
    vendor = erp["vendors"][po["vendor_id"]]

    if vendor["status"] != "active":
        r.fraud_flags.append(f"vendor {r.vendor_id} is {vendor['status']}")
    if inv.vendor_gstin and inv.vendor_gstin != vendor["gstin"]:
        r.fraud_flags.append("GSTIN on invoice differs from vendor master")
    if inv.bank_account and inv.bank_account != vendor["bank_account"]:
        r.fraud_flags.append("bank account differs from vendor master - possible bank-detail-change fraud; "
                             "verify by calling the vendor on the number in the master, not the invoice")
    else:
        r.passed.append("vendor master and bank details match")

    for p in erp["paid_invoices"]:
        if p["vendor_id"] == r.vendor_id and (p["invoice_no"] == inv.invoice_no or abs(p["amount"] - inv.total_amount) < 0.01):
            r.exceptions.append(f"possible duplicate of paid invoice {p['invoice_no']}")

    received = {g["sku"]: g["qty_received"] for g in erp["goods_receipts"].get(inv.po_number, [])}
    po_lines = {l["sku"]: l for l in po["lines"]}
    for line in inv.lines:
        pl = po_lines.get(line.sku)
        if not pl:
            r.exceptions.append(f"{line.sku} not on PO")
            continue
        if line.unit_price > pl["unit_price"] * (1 + PRICE_TOLERANCE):
            r.exceptions.append(f"{line.sku} price {line.unit_price} above PO {pl['unit_price']} (+2% tolerance)")
        if line.qty > received.get(line.sku, 0) + QTY_TOLERANCE:
            r.exceptions.append(f"{line.sku} billed {line.qty} but only {received.get(line.sku, 0)} received")
    if not r.exceptions:
        r.passed.append("3-way match (PO, GRN, invoice) within tolerance")
    return r
