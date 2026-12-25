from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class ProposalInput(BaseModel):
    """Input describing a business, vendor, or proposal for AI council."""

    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1)
    department: str = Field(min_length=1)
    vendor: str = Field(min_length=1)
    amount: float = Field(gt=0, allow_inf_nan=False)
    expected_annual_benefit: float = Field(ge=0, allow_inf_nan=False)
    description: str = Field(min_length=1)
    project_year: int = Field(ge=1, le=100)


class FinancialMetrics(BaseModel):
    """Financial metrics calculation output for a proposal."""

    roi:float | None=Field(...,description='return on investment of proposal')
    payback_period:float | None=Field(...,description='payback period in months of proposal')
    npv:float=Field(...,description='net present value of proposal')
    irr:float | None=Field(...,description='internal rate of return of propsal')
    total_cost:float=Field(...,description='total cost of the proposal')
    total_benefit:float=Field(...,description='total benefit of proposal')
    net_benefit:float=Field(...,description='net benefit of proposal')

class DecisionMemo(BaseModel):
    """Structred decision memo output"""
    decision:Literal["APPROVE","APPROVE_WITH_CONDITIONS","REJECT","ESCALATE"]=Field(...,description='decision of proposal')
    risk_level:Literal["LOW","MEDIUM","HIGH","UNKNOWN"]=Field(...,description='risk level of proposal')
    doa_tier:Literal["Tier 1: Department Manager","Tier 2: Chief Financial Officer","Tier 3: Chief Executive Officer, Investment Committee"]=Field(...,description='delegation of authority of proposal')
    need_human_review:bool=Field(...,description='whether propsal needs human review')
    executive_summary:str=Field(...,description='executive summary of proposal')
    recommended_actions:str=Field(...,description='recommended action of proposal')
    advisory_notes: str | None = None

class AgentStepTrace(BaseModel):
    """Human readable of log entry of one agent tool for UI and cli display """
    speaker:str=Field(...,description='speaker of agent step trace')
    step_type:Literal["tool","reasoning"]=Field(...,description='step type of agent step trace')
    content:str=Field(...,description='content of agent step trace')

class CouncilResult(BaseModel):
    """Complete output returned by AI council for a proposal"""
    proposal: ProposalInput
    financial_metrics: FinancialMetrics
    decision_memo: DecisionMemo
    trace: list[AgentStepTrace] = Field(default_factory=list)
    run_id:str|None=None
