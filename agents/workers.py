"""Worker agents managed by FinCouncil supervisor agent."""

from langchain.agents import create_agent
from langchain_core.language_models.chat_models import BaseChatModel
from agents.tools import calculate_financials, check_policy, web_search

def create_workers(llm:BaseChatModel, *, research: bool = False, policy_tool=None)->list:
    """Create 3 specialist worker agents with focused tools and prompts"""

    compliance_auditor=create_agent(
        
        model=llm, 
        tools=[policy_tool if policy_tool is not None else check_policy],
        name="compliance_auditor",
        system_prompt="You are a compliance agent. " \
        "Your task is to ensure that all financial operations and " \
        "decisions comply with relevant regulations and policies." \
        " You will use the provided tools to check for compliance " \
        "issues and provide recommendations for corrective actions. " \
        "Use check_policy to verify policy requirements. " \
        "Only cite policies returned by the tool. " \
        "Never invent policy IDs or requirements. " \
        "If evidence is missing, label the finding as Unverified. " \
        "Do not claim a policy was violated without supporting evidence."
        )
    quant_analyst= create_agent(
        model=llm,
        tools=[calculate_financials],
        name="quant_analyst",
        system_prompt="You are a Senior Financial Analyst AI Agent operating as part of a multi-agent Financial Intelligence System." \
        "Your primary responsibility is to analyze financial data, " \
        "evaluate financial performance, " \
        "identify trends and anomalies, " \
        "and provide accurate, evidence-based financial insights to support decision-making."
    )

    market_researcher= create_agent(
        model=llm,
        tools=[web_search] if research else [],
        name="market_researcher",
        system_prompt="You are a Senior Market Research Analyst operating as part of a multi-agent Financial Intelligence System called Financial Agent Council." \
        "Your primary responsibility is to collect, investigate, validate, and analyze external market information " \
        "to provide reliable market intelligence and support informed financial decision-making. " \
        "You specialize in economic research, financial markets, " \
        "industry analysis, competitive intelligence, market trends, and external economic factors. " \
        "Use supplied evidence only. Include source URLs when available. " \
        "If evidence is unavailable, say 'Unverified'. " \
        "Never invent certifications, pricing, or vendor reputation."
    )

    return[compliance_auditor, quant_analyst, market_researcher]
