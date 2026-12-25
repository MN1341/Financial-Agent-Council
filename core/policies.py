"""Read explicitly approved policy records. Drafts never establish requirements."""

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator


class DoaParameters(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)

    manager_max: float = Field(gt=0)
    cfo_max: float = Field(gt=0)

    @model_validator(mode="after")
    def check_order(self):
        if self.cfo_max <= self.manager_max:
            raise ValueError("cfo_max must exceed manager_max")
        return self


class FinancialParameters(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)

    discount_rate: float = Field(ge=0, lt=1)
    min_roi_percent: float = Field(ge=0)
    max_payback_months: float = Field(gt=0)


def policy_parameters(records: list[dict], policy_id: str, model: type[BaseModel]):
    for record in approved_policies(records):
        if record["id"] == policy_id:
            try:
                return model.model_validate(record.get("parameters"))
            except ValidationError:
                return None
    return None


def load_policies(path: Path, *, allow_simulated: bool = False) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        records = json.load(handle)
    if not isinstance(records, list) or not all(isinstance(item, dict) for item in records):
        raise ValueError("Policy file must contain a list of objects")
    if not allow_simulated and any(item.get("environment") == "simulation" for item in records):
        raise ValueError("Simulation policies require explicit demo mode")
    ids = [item.get("id") for item in records]
    if any(not isinstance(id_, str) or not id_.strip() for id_ in ids) or len(set(ids)) != len(ids):
        raise ValueError("Policy IDs must be nonempty and unique")
    return records


def approved_policies(records: list[dict]) -> list[dict]:
    return [
        item for item in records
        if item.get("status") == "approved"
        and isinstance(item.get("source"), str) and item["source"].strip()
        and isinstance(item.get("rule"), str) and item["rule"].strip()
        and isinstance(item.get("topic"), str) and item["topic"].strip()
    ]


def search_policies(topic: str, records: list[dict]) -> list[dict]:
    tokens = set(topic.lower().split())
    matches = []
    for policy in approved_policies(records):
        words = set((" ".join(str(policy.get(key, "")) for key in ("id", "topic", "rule"))).lower().split())
        keywords = policy.get("keywords")
        if isinstance(keywords, list):
            words.update(word.lower() for word in keywords if isinstance(word, str))
        score = len(tokens & words)
        if score:
            matches.append((score, policy))
    return [policy for _, policy in sorted(matches, key=lambda pair: pair[0], reverse=True)]
