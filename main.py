"""Single entrypoint for running FinCouncil locally or inside Docker."""

import argparse
import json
import math
import re
from datetime import datetime, timedelta

from groq import RateLimitError

from agents.supervisor import run_council
from core.models import ProposalInput
from infra.config import get_settings


def get_retry_seconds(error: RateLimitError) -> int | None:
    retry_after = error.response.headers.get("retry-after")
    if retry_after:
        try:
            seconds = float(retry_after)
            if math.isfinite(seconds) and seconds >= 0:
                return math.ceil(seconds)
        except ValueError:
            pass

    match = re.search(
        r"please try again in\s+((?:\d+(?:\.\d+)?\s*(?:ms|h|m|s)\s*)+)",
        str(error),
        re.IGNORECASE,
    )
    if match:
        units = {"h": 3600, "m": 60, "s": 1, "ms": 0.001}
        parts = re.findall(r"(\d+(?:\.\d+)?)\s*(ms|h|m|s)", match.group(1), re.IGNORECASE)
        return math.ceil(sum(float(value) * units[unit.lower()] for value, unit in parts))
    return None


def describe_rate_limit(error: RateLimitError) -> str:
    headers = error.response.headers
    lines = ["Groq rate limit reached."]
    retry_after = headers.get("retry-after")
    lines.append(f"Groq Retry-After header: {retry_after or 'unavailable'}")
    request_id = headers.get("x-request-id") or headers.get("x-groq-request-id")
    if request_id:
        lines.append(f"Groq request ID: {request_id}")
    body = error.body
    if isinstance(body, dict):
        details = body.get("error", body)
        if isinstance(details, dict) and isinstance(details.get("message"), str):
            lines.append(f"Groq message: {details['message']}")
    limit = re.search(
        r"\bon\s+([^:]+?\s*\((?:RPD|RPM|TPD|TPM|ITPM|OTPM)\))\s*:",
        str(error),
        re.IGNORECASE,
    )
    lines.append(f"Limit reached: {limit.group(1)}" if limit else "Limit type unavailable.")
    for label, suffix in (("Requests per day", "requests"), ("Tokens per minute", "tokens")):
        remaining = headers.get(f"x-ratelimit-remaining-{suffix}")
        reset = headers.get(f"x-ratelimit-reset-{suffix}")
        if remaining is not None or reset is not None:
            lines.append(f"{label}: remaining {remaining or 'unavailable'}, reset {reset or 'unavailable'}")
    wait = get_retry_seconds(error)
    if wait is None:
        lines.append("Retry time unavailable.")
    else:
        minutes, seconds = divmod(wait, 60)
        retry_at = datetime.now().astimezone() + timedelta(seconds=wait)
        lines.append(f"Try again in {minutes} minutes and {seconds} seconds.")
        lines.append(f"Estimated retry time (local): {retry_at:%Y-%m-%d %H:%M:%S %Z}")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run FinCouncil demo on a sample proposal.")
    parser.add_argument(
        "--case",
        type=int,
        default=0,
        help="Sample case index from data/sample_cases.json (default: 0)",
    )
    parser.add_argument("--ai", action="store_true", help="Request optional AI advisory notes")
    parser.add_argument("--research", action="store_true", help="Include web search with AI advice")
    parser.add_argument("--agents", action="store_true", help="Run the three specialist agents with AI advice")
    parser.add_argument("--demo", action="store_true", help="Use fictional training policies")
    args = parser.parse_args()
    if (args.research or args.agents) and not args.ai:
        parser.error("--research and --agents require --ai")

    settings = get_settings()
    with settings.sample_cases_path.open("r", encoding="utf-8") as f:
        cases = json.load(f)

    if not 0 <= args.case < len(cases):
        raise SystemExit(f"--case must be between 0 and {len(cases) - 1}")

    proposal = ProposalInput(**cases[args.case])
    print(f"Running FinCouncil on: {proposal.title} (${proposal.amount:,.2f})\n")
    if args.demo:
        print("SIMULATION: using fictional policies.\n")

    try:
        result = run_council(proposal, use_ai=args.ai, research=args.research, use_agents=args.agents, demo=args.demo)
    except RateLimitError as exc:
        raise SystemExit(describe_rate_limit(exc)) from exc

    print("=== AGENT TRACE ===")
    for idx, step in enumerate(result.trace, 1):
        print(f"{idx}. [{step.speaker}] ({step.step_type}): {step.content}\n")

    print("=== DECISION MEMO ===")
    print(result.decision_memo.model_dump_json(indent=2))
    print("=== FINANCIAL METRICS ===")
    print(result.financial_metrics.model_dump_json(indent=2))
    print(f"\n LangSmith Project: {settings.langsmith_project} | Run ID: {result.run_id}")

if __name__=="__main__":
    main()
