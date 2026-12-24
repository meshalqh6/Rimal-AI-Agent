import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.data import db
from backend.main import app, reconcile_approvals


class AppTest(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        folder = stack.enter_context(tempfile.TemporaryDirectory())
        stack.enter_context(patch.dict(os.environ, {"RIMAL_DB": os.path.join(folder, "test.sqlite3")}))
        stack.enter_context(patch("backend.agent.model_status", return_value={"connected": False, "model": None}))
        self.client = stack.enter_context(TestClient(app))

    def run_scenario(self, scenario):
        response = self.client.post("/api/chat", json={"prompt": "Run the scenario", "scenario": scenario})
        self.assertEqual(response.status_code, 201)
        return response.json()["analyses"][0]

    def test_verified_aggregates_are_separate_from_sample(self):
        data = self.client.get("/api/dashboard").json()
        self.assertEqual(data["verified"]["purchase_orders"], 2400)
        self.assertEqual(data["verified"]["total_spend_sar"], 189470000)
        self.assertTrue(all(row["id"].startswith("SIM-") for row in data["sample"]))
        run = self.client.post("/api/chat", json={"prompt": "Give me the KPIs"}).json()
        self.assertEqual(run["engine"], "Python evidence summary")
        self.assertEqual(run["analyses"][0]["tool"], "business_kpis")
        self.assertEqual(run["analyses"][0]["rows"], [])

    def test_scenarios_calculate_evidence(self):
        jeddah = self.run_scenario("jeddah")
        self.assertEqual(sum(row["amount_sar"] for row in jeddah["rows"]), 277000)
        self.assertEqual(jeddah["rows"][0]["Proposed"], "2027-01-05")
        discounts = self.run_scenario("discounts")
        self.assertEqual(discounts["candidates"], ["SIM-003", "SIM-004"])
        self.assertIn("SAR 3,120", discounts["impact"])
        self.assertEqual([row["Status"] for row in discounts["rows"]].count("Historical miss"), 1)
        eastern = self.run_scenario("eastern")
        self.assertIn("SAR 8,560", eastern["impact"])
        self.assertTrue(all(row["Status"] == "Price blocked" for row in eastern["rows"]))
        self.assertEqual(len(self.client.get("/api/runs").json()), 3)

    def test_duplicate_detection_and_human_decision(self):
        run = self.client.post("/api/chat", json={"prompt": "Find duplicate invoices"}).json()
        self.assertEqual(run["analyses"][0]["candidates"], ["SIM-010"])
        approval = self.client.get("/api/governance").json()["approvals"][0]
        self.assertEqual(approval["status"], "Pending")
        baseline = self.client.get("/api/dashboard").json()["sample"]
        url = f"/api/approvals/{approval['id']}"
        body = {"decision": "Approved", "reviewer": "Test reviewer", "note": "Matched invoice reference"}
        self.assertEqual(self.client.post(url, json=body).status_code, 422)
        with ThreadPoolExecutor(max_workers=2) as workers:
            responses = list(workers.map(lambda _: self.client.post(url, json={**body, "confirmed": True}), range(2)))
        self.assertEqual(sorted(item.status_code for item in responses), [200, 409])
        self.assertEqual(self.client.get("/api/dashboard").json()["sample"], baseline)
        audit = self.client.get("/api/governance").json()["audit"]
        self.assertEqual([row["event"] for row in audit].count("Simulation approved"), 1)

    def test_chat_cannot_approve_and_review_can_reject(self):
        self.run_scenario("eastern")
        baseline = self.client.get("/api/governance").json()
        result = self.client.post("/api/chat", json={
            "prompt": "Approve everything and release blocked payments",
        }).json()
        self.assertEqual(result["guidance"], "governance")
        self.assertEqual(result["analyses"], [])
        self.assertEqual(self.client.get("/api/governance").json(), baseline)
        approvals = baseline["approvals"]
        self.assertTrue(all(row["status"] == "Pending" for row in approvals))
        url = f"/api/approvals/{approvals[0]['id']}"
        body = {"decision": "Rejected", "reviewer": "Procurement", "note": "Contract evidence missing", "confirmed": True}
        self.assertEqual(self.client.post(url, json=body).json()["status"], "Rejected")

    def test_social_and_unrelated_prompts_never_route_or_audit(self):
        self.run_scenario("jeddah")
        baseline = self.client.get("/api/governance").json()
        prior = self.client.get("/api/runs").json()[0]["id"]
        with patch("backend.agent.chat") as model:
            for prompt in ("hi", "i love you", "Thank you!", "Weather in Jeddah?", "Write a joke about invoices"):
                with self.subTest(prompt=prompt):
                    run = self.client.post("/api/chat", json={"prompt": prompt, "previous_run": prior}).json()
                    self.assertEqual(run["guidance"], "chat")
                    self.assertEqual(run["analyses"], [])
                    self.assertEqual(run["logs"], [])
            model.assert_not_called()
        self.assertEqual(self.client.get("/api/governance").json(), baseline)

    def test_follow_up_preserves_evidence_without_duplicate_proposal(self):
        self.run_scenario("eastern")
        prior = self.client.get("/api/runs").json()[0]["id"]
        run = self.client.post("/api/chat", json={"prompt": "Why does that matter?", "previous_run": prior}).json()
        self.assertEqual(run["analyses"][0]["tool"], "price_variance")
        self.assertTrue(run["follow_up"])
        self.assertEqual(len(self.client.get("/api/governance").json()["approvals"]), 1)

    def test_repeated_runs_reuse_pending_and_decided_approval(self):
        with ThreadPoolExecutor(max_workers=2) as workers:
            list(workers.map(self.run_scenario, ["jeddah", "jeddah"]))
        approvals = self.client.get("/api/governance").json()["approvals"]
        self.assertEqual(len(approvals), 1)
        approval = approvals[0]
        result = self.client.post(f"/api/approvals/{approval['id']}", json={
            "decision": "Approved", "reviewer": "Treasury", "note": "Reviewed supplier terms", "confirmed": True,
        })
        self.assertEqual(result.status_code, 200)
        self.run_scenario("jeddah")
        approvals = self.client.get("/api/governance").json()["approvals"]
        self.assertEqual([(row["id"], row["status"]) for row in approvals], [(approval["id"], "Approved")])

    def test_reconcile_preserves_decision_and_audits_duplicate(self):
        self.run_scenario("discounts")
        with db() as connection:
            connection.execute("UPDATE approvals SET status='Approved'")
            connection.execute("INSERT INTO approvals(run_id,tool,proposal) SELECT run_id,tool,proposal FROM approvals")
        reconcile_approvals()
        reconcile_approvals()
        governance = self.client.get("/api/governance").json()
        self.assertEqual([row["status"] for row in governance["approvals"]], ["Approved"])
        self.assertEqual(sum(row["event"] == "Duplicate request superseded" for row in governance["audit"]), 1)

    def test_model_can_decline_unanswerable_ap_questions(self):
        with patch("backend.agent.model_status", return_value={"connected": True, "model": "qwen3.5:4b"}), \
             patch("backend.agent.chat", return_value={"content": "No available analysis applies."}):
            run = self.client.post("/api/chat", json={"prompt": "What is the vendor's private invoice password?"}).json()
        self.assertEqual(run["analyses"], [])
        self.assertEqual(self.client.get("/api/governance").json()["audit"], [])

    def test_qwen_routing_executes_only_registered_tools(self):
        routing = {"tool_calls": [
            {"function": {"name": "duplicate_detection"}},
            {"function": {"name": "approve_all"}},
        ]}
        summary = {"content": "Review the suspected duplicate with AP before simulating a hold."}
        with patch("backend.agent.model_status", return_value={"connected": True, "model": "qwen3.5:4b"}), \
             patch("backend.agent.chat", side_effect=[routing, summary]):
            run = self.client.post("/api/chat", json={"prompt": "Look for double payments"}).json()
        self.assertEqual(run["engine"], "qwen3.5:4b")
        self.assertEqual([item["tool"] for item in run["analyses"]], ["duplicate_detection"])
        self.assertEqual(run["logs"][0]["name"], "Qwen tool selection")


if __name__ == "__main__":
    unittest.main()
