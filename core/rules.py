"""Deterministic corporate rules for the core module.

keeping business rules and thresholds in pure python, therefore they cannot be hallucinated and can be tested in miliseconds

"""

import math

DOA_CONTROLLER_THRESHOLD=25_000.00
DOA_CFO_THRESHOLD=100_000.00
DEFAULT_DISCOUNT_RATE=0.10
MAX_PAYBACK_MONTH=24.00
MIN_ROI_PERCENT=20.0

def get_doa_tier(amount:float, manager_max:float=DOA_CONTROLLER_THRESHOLD,
                 cfo_max:float=DOA_CFO_THRESHOLD) -> str:
    """return the corporet delegation of authority approval tier"""
    if amount <= manager_max:
        return "Tier 1: Department Manager"
    elif amount <= cfo_max:
        return "Tier 2: Chief Financial Officer"
    else:
        return "Tier 3: Chief Executive Officer, Investment Committee"

def compute_financial_metrics(amount:float, expected_annual_benefits:float, project_year:int,
                              discount_rate:float=DEFAULT_DISCOUNT_RATE)->dict[str,float |bool| None]:
    """calculate total benefit, roi, net benefit, payback month and npv for a proposal"""

    if not all(math.isfinite(value) for value in (amount, expected_annual_benefits, discount_rate)):
        raise ValueError("Financial inputs must be finite")
    if amount < 0 or expected_annual_benefits < 0 or discount_rate <= -1:
        raise ValueError("Costs and benefits must be nonnegative and discount rate must exceed -1")
    if not isinstance(project_year, int) or isinstance(project_year, bool) or not 1 <= project_year <= 100:
        raise ValueError("Project horizon must be an integer from 1 to 100 years")

    total_benefits=expected_annual_benefits * project_year
    net_benefits=total_benefits - amount
    roi=(net_benefits / amount) * 100 if amount != 0 else None
    payback_months=(amount / (expected_annual_benefits/12)) if expected_annual_benefits != 0 else None
    npv= -amount + sum(expected_annual_benefits / ((1 + discount_rate) ** year) for year in range(1, project_year + 1))

    return {
        "total_cost": amount,
        "total_benefit": total_benefits,
        "net_benefit": net_benefits,
        "roi": roi,
        "payback_period": payback_months,
        "npv": npv,
        "irr": None
    }

def evaluate_signoff_requirements(amount:float,
                                  decision:str,
                                  risk_level:str) -> tuple[bool, str]:
    """Determine deterministic signoff requirements based on amount, decision and risk level"""

    reason:list[str]= []

    if amount > DOA_CFO_THRESHOLD:
        reason.append("Amount exceeds CFO Threshold")
    elif amount > DOA_CONTROLLER_THRESHOLD:
        reason.append("Amount exceeds Department Manager threshold")
    if risk_level == "HIGH":
        reason.append("Risk level assessed as high")
    if decision in {"REJECT","ESCALATE"}:
        reason.append(f"Decision is {decision}")
    if not reason:
        return False, "Within the policy bounds: Standard manager approval applies"
    return True, ";".join(reason) + "."
