import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from agents.supervisor import run_council
from agents.tools import search_policies_text
from core.models import ProposalInput
from core.policies import approved_policies, load_policies, search_policies
from core.rules import compute_financial_metrics, evaluate_signoff_requirements, get_doa_tier

ROOT = Path(__file__).resolve().parents[1]


def sample():
    return ProposalInput(**json.loads((ROOT / "data/sample_cases.json").read_text(encoding="utf-8"))[0])


class FinancialTests(unittest.TestCase):
    def test_case_zero_metrics(self):
        metrics = compute_financial_metrics(120000, 85000, 3)
        self.assertAlmostEqual(metrics["npv"], 91382.41923366)
        self.assertEqual(metrics["roi"], 112.5)
        self.assertAlmostEqual(compute_financial_metrics(120000, 76500, 3)["npv"], 70244.1773103)

    def test_tier_boundaries(self):
        self.assertTrue(get_doa_tier(25000).startswith("Tier 1"))
        self.assertTrue(get_doa_tier(25001).startswith("Tier 2"))
        self.assertTrue(get_doa_tier(100000).startswith("Tier 2"))
        self.assertTrue(get_doa_tier(100001).startswith("Tier 3"))

    def test_signoff_reasons_accumulate(self):
        required, reason = evaluate_signoff_requirements(120000, "REJECT", "HIGH")
        self.assertTrue(required)
        for expected in ("CFO", "high", "REJECT"):
            self.assertIn(expected, reason)

    def test_invalid_proposals(self):
        base = sample().model_dump()
        for field, value in (("amount", 0), ("amount", -1), ("amount", float("nan")),
                             ("expected_annual_benefit", -1), ("project_year", 0)):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                ProposalInput(**{**base, field: value})

    def test_invalid_calculation_inputs(self):
        for args in ((1, 1, 0), (1, 1, 1, -1), (1, float("inf"), 1)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                compute_financial_metrics(*args)


class PolicyTests(unittest.TestCase):
    def test_simulation_requires_explicit_mode(self):
        with self.assertRaises(ValueError):
            load_policies(ROOT / "data/demo_policies.json")
        self.assertEqual(len(load_policies(ROOT / "data/demo_policies.json", allow_simulated=True)), 2)

    def test_drafts_never_match(self):
        records = [{"id": "P1", "topic": "Approval", "rule": "Draft rule",
                    "status": "draft", "keywords": ["approval"]}]
        self.assertEqual(approved_policies(records), [])
        self.assertEqual(search_policies("approval", records), [])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "policies.json"
            path.write_text(json.dumps(records), encoding="utf-8")
            self.assertIn("Unverified", search_policies_text("approval", path))

    def test_approved_requires_source_and_match(self):
        record = {"id": "P1", "topic": "Approval", "rule": "Example rule",
                  "status": "approved", "source": "Internal register", "keywords": ["budget"]}
        self.assertEqual(search_policies("budget", [record]), [record])
        self.assertEqual(approved_policies([{**record, "source": ""}]), [])

    def test_duplicate_ids_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "policies.json"
            path.write_text('[{"id":"P"},{"id":"P"}]', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_policies(path)


class CouncilTests(unittest.TestCase):
    def test_demo_uses_fictional_policies(self):
        result = run_council(sample(), demo=True)
        self.assertEqual(result.decision_memo.decision, "APPROVE_WITH_CONDITIONS")
        self.assertTrue(result.decision_memo.need_human_review)
        self.assertIn("SIMULATION", result.decision_memo.executive_summary)

    def test_default_is_offline_and_requires_review(self):
        with patch("agents.supervisor.get_groq_llm", side_effect=AssertionError("unexpected API")):
            result = run_council(sample())
        self.assertEqual(result.decision_memo.decision, "ESCALATE")
        self.assertTrue(result.decision_memo.need_human_review)
        self.assertIsNone(result.decision_memo.advisory_notes)
        self.assertAlmostEqual(result.financial_metrics.npv, 91382.41923366)

    def test_advice_cannot_approve(self):
        model = Mock()
        model.with_structured_output.return_value.invoke.return_value = SimpleNamespace(notes="Approve")
        result = run_council(sample(), llm=model, use_ai=True)
        self.assertEqual(result.decision_memo.decision, "ESCALATE")
        self.assertEqual(result.decision_memo.advisory_notes, "Unverified AI advice: Approve")
        model.with_structured_output.return_value.invoke.assert_called_once()

    def test_ai_failure_escalates(self):
        model = Mock()
        model.with_structured_output.side_effect = RuntimeError("unavailable")
        result = run_council(sample(), llm=model, use_ai=True)
        self.assertEqual(result.decision_memo.decision, "ESCALATE")
        self.assertIn("unavailable", result.decision_memo.advisory_notes)

    def test_optional_specialists_are_advisory(self):
        model = Mock()
        model.with_structured_output.return_value.invoke.return_value = SimpleNamespace(notes="Review")
        workers = [Mock() for _ in range(3)]
        for worker in workers:
            worker.invoke.return_value = {"messages": [SimpleNamespace(content="Unverified")]}
        with patch("agents.supervisor.create_workers", return_value=workers):
            result = run_council(sample(), llm=model, use_ai=True, use_agents=True)
        self.assertEqual(result.decision_memo.decision, "ESCALATE")
        self.assertEqual(result.decision_memo.risk_level, "UNKNOWN")
        for worker in workers:
            worker.invoke.assert_called_once()

    def test_research_requires_ai(self):
        with self.assertRaises(ValueError):
            run_council(sample(), research=True)

    def test_approved_parameters_drive_conditional_recommendation(self):
        records = [
            {"id": "POL-DOA-01", "topic": "Test authority", "rule": "Test rule",
             "status": "approved", "source": "Test fixture",
             "parameters": {"manager_max": 10000, "cfo_max": 150000}},
            {"id": "POL-ROI-02", "topic": "Test finance", "rule": "Test rule",
             "status": "approved", "source": "Test fixture",
             "parameters": {"discount_rate": 0.08, "min_roi_percent": 20,
                            "max_payback_months": 24}},
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "policies.json"
            path.write_text(json.dumps(records), encoding="utf-8")
            with patch("agents.supervisor.get_settings", return_value=SimpleNamespace(policies_path=path)):
                result = run_council(sample())
                self.assertEqual(result.decision_memo.decision, "APPROVE_WITH_CONDITIONS")
                self.assertTrue(result.decision_memo.need_human_review)
                self.assertTrue(result.decision_memo.doa_tier.startswith("Tier 2"))
                self.assertAlmostEqual(result.financial_metrics.npv,
                                       compute_financial_metrics(120000, 85000, 3, 0.08)["npv"])
                records[1]["parameters"]["max_payback_months"] = 10
                path.write_text(json.dumps(records), encoding="utf-8")
                self.assertEqual(run_council(sample()).decision_memo.decision, "ESCALATE")


if __name__ == "__main__":
    unittest.main()
