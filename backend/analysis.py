import re
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from .data import AS_OF, VERIFIED

EASTERN = "Eastern Tools & Spares"
TODAY = date.fromisoformat(AS_OF)


def sar(value):
    return f"SAR {value:,.2f}".removesuffix(".00")


def days(start, end):
    return (date.fromisoformat(end) - date.fromisoformat(start)).days


def amount(invoice):
    return invoice["invoice_price"] * invoice["quantity"]


def result(metrics, impact, action, rows=None, candidates=None):
    return dict(metrics=metrics, impact=impact, action=action, rows=rows or [],
                candidates=candidates or [])


def duplicate_groups(rows):
    groups = defaultdict(list)
    for row in rows:
        normalized = re.sub(r"[^A-Z0-9]", "", row["reference"].upper())
        if normalized:
            groups[row["supplier"], normalized, amount(row)].append(row)
    return [group for group in groups.values() if len(group) > 1]


def duplicate_ids(rows):
    return {row["id"] for group in duplicate_groups(rows) for row in group}


def business_kpis(_rows):
    metrics = {
        "Purchase orders": "2,400", "Total PO spend": sar(VERIFIED["total_spend_sar"]),
        "Compliant spend": "93.65%", "After-the-fact spend": sar(VERIFIED["after_the_fact_sar"]),
        "First-time-right POs": "63.79%", "Late payments": "25.12%",
        "Invoice block rate": "16.54%",
        "Duplicate invoice exposure": sar(VERIFIED["duplicate_exposure_sar"]),
        "Paid at least seven days early": sar(VERIFIED["early_7d_sar"]),
        "Missed discounts": sar(VERIFIED["missed_discounts_sar"]),
    }
    return result(metrics, "The case study identifies separate compliance, working-capital and AP control opportunities. These metrics have different denominators.",
                  "Prioritize Jeddah payment timing, discount capture and recurring price blocks.")


def payment_scheduling(rows):
    conflicts = duplicate_ids(rows)
    sample = []
    for row in rows:
        original = row["scheduled"]
        if (row["city"] != "Jeddah" or row["status"] != "Open" or row["discount_bps"]
                or row["id"] in conflicts or not original or original < AS_OF
                or days(original, row["due"]) < 7):
            continue
        # Two calendar days before due lets Treasury review bank/holiday timing.
        proposed = (date.fromisoformat(row["due"]) - timedelta(days=2)).isoformat()
        sample.append(dict(Invoice=row["id"], Supplier=row["supplier"], Scheduled=original,
                           Due=row["due"], Proposed=proposed, Deferral_days=days(original, proposed),
                           Amount=sar(amount(row)), amount_sar=amount(row)))
    total = sum(row["amount_sar"] for row in sample)
    return result({"All sites paid at least seven days early": "SAR 41.18M",
                   "Jeddah early payments": "SAR 40.06M",
                   "Jeddah early payments under non-discount terms": "SAR 39.57M"},
                  f"The sample schedule would retain {sar(total)} in cash until the proposed dates. The case-study figure is historical payment volume.",
                  "Ask Treasury to simulate rescheduling eligible Jeddah invoices to two calendar days before due. Confirm bank cutoffs, calendars and supplier commitments.",
                  sample, [row["Invoice"] for row in sample])


def discount_monitoring(rows):
    conflicts = duplicate_ids(rows)
    sample = []
    candidates = []
    live_total = Decimal(0)
    for row in rows:
        deadline = row["discount_deadline"]
        if not row["discount_bps"] or not deadline:
            continue
        value = (Decimal(amount(row)) * row["discount_bps"] / 10000).quantize(
            Decimal(".01"), rounding=ROUND_HALF_UP
        )
        if row["paid"]:
            state = "Paid within window" if row["paid"] <= deadline else "Historical miss"
        elif deadline < AS_OF:
            state = "Expired"
        elif row["status"] != "Open" or row["id"] in conflicts:
            state = "Blocked for review"
        elif row["scheduled"] and AS_OF <= row["scheduled"] <= deadline:
            state = "Scheduled within window"
        else:
            state = "Open opportunity"
            live_total += value
            candidates.append(row["id"])
        sample.append(dict(Invoice=row["id"], Supplier=row["supplier"], Deadline=deadline,
                           Scheduled=row["scheduled"] or "—", Paid=row["paid"] or "—",
                           Discount=sar(value), Status=state))
    return result({"Missed early-payment discounts": "SAR 301,910",
                   "Discount capture rate": "11.45%", "Eligible POs": "332"},
                  f"Open synthetic opportunities total {sar(live_total)}. Historical misses can inform supplier-credit review. Recovery depends on supplier agreement.",
                  "Ask AP and Treasury to verify the open discount terms and simulate bringing payment forward. Review historic misses separately for a potential supplier credit.",
                  sample, candidates)


def duplicate_detection(rows):
    sample = []
    candidates = []
    exposure = 0
    for group in duplicate_groups(rows):
        open_rows = [row for row in group if row["status"] == "Open"]
        # Keep one candidate payable if no paid copy exists.
        suspect_rows = open_rows if any(row["paid"] for row in group) else open_rows[1:]
        candidates.extend(row["id"] for row in suspect_rows)
        potential = sum(amount(row) for row in suspect_rows)
        exposure += potential
        sample.append(dict(Invoices=", ".join(row["id"] for row in group), Supplier=group[0]["supplier"],
                           References=", ".join(row["reference"] for row in group),
                           Suspected_unpaid_exposure=sar(potential)))
    return result({"Duplicate invoice exposure": "SAR 1.48M"},
                  f"Exact supplier, normalized reference and amount matching flags {sar(exposure)} of potentially redundant open sample payments.",
                  "Have AP verify invoice images and payment history before simulating a hold on suspect open copies.",
                  sample, candidates)


def price_variance(rows):
    sample = []
    exposure = 0
    for row in rows:
        if row["supplier"] != EASTERN or row["status"] != "Price blocked":
            continue
        delta = (row["invoice_price"] - row["po_price"]) * row["quantity"]
        if delta == 0:
            continue
        exposure += delta
        sample.append(dict(Invoice=row["id"], Supplier=row["supplier"], PO_unit_price=sar(row["po_price"]),
                           Invoice_unit_price=sar(row["invoice_price"]), Quantity=row["quantity"],
                           Extended_variance=sar(delta), Status=row["status"]))
    return result({"Eastern Tools purchase orders": "205", "Price variance cases": "58",
                   "Average price-block resolution": "11.48 days"},
                  f"Blocked sample invoice lines show a net price variance of {sar(exposure)}. Case-study frequency and resolution time indicate a recurring AP workload.",
                  "Route the blocked invoices to Procurement to reconcile the contract, PO revision and invoice price. Keep the payment block in place pending review.",
                  sample, [row["Invoice"] for row in sample])


TOOLS = {
    "business_kpis": ("Business KPI analysis", business_kpis),
    "payment_scheduling": ("Payment scheduling optimizer", payment_scheduling),
    "discount_monitoring": ("Early-payment discount monitor", discount_monitoring),
    "duplicate_detection": ("Duplicate invoice detection", duplicate_detection),
    "price_variance": ("Invoice price variance investigation", price_variance),
}
SCENARIOS = {
    "jeddah": "payment_scheduling",
    "discounts": "discount_monitoring",
    "eastern": "price_variance",
}
REVIEW_ROLES = {
    "payment_scheduling": "Treasury reviewer",
    "discount_monitoring": "AP and Treasury reviewer",
    "duplicate_detection": "AP reviewer",
    "price_variance": "Procurement reviewer",
}
REVIEW_CHECKS = {
    "payment_scheduling": "Confirm supplier terms, bank cutoffs and a two-calendar-day due-date buffer.",
    "discount_monitoring": "Confirm eligibility, discount deadline and Treasury cash availability.",
    "duplicate_detection": "Confirm matching invoice images and payment history.",
    "price_variance": "Check contract and PO prices. Maintain the payment block.",
}


def validate_policy(tool, candidates, rows):
    eligible = set(TOOLS[tool][1](rows)["candidates"])
    return {
        "simulation_only": True,
        "approval_required": True,
        "review_role": REVIEW_ROLES[tool],
        "check": REVIEW_CHECKS[tool],
        "eligible": bool(candidates) and set(candidates).issubset(eligible),
    }
