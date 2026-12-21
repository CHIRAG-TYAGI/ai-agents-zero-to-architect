"""Unit & FastAPI endpoint tests for 04-langchain-lcel-rag UI."""

import sys
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

MODULE_ROOT = Path(__file__).resolve().parents[1]
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

from ui.server import app


class TestLangChainUiApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_health_and_dashboard_html(self):
        r1 = self.client.get("/health")
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.json()["port"], 8081)
        r2 = self.client.get("/")
        self.assertEqual(r2.status_code, 200)
        self.assertIn("LangChain 1.x", r2.text)

    def test_lcel_endpoint_offline(self):
        r = self.client.post(
            "/api/lcel",
            json={"tickets": ["Order ORD-101 broken", "Block stolen card 4421"], "use_live_llm": False},
        )
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["count"], 2)
        self.assertEqual(data["results"][0]["category"], "refund")
        self.assertEqual(data["results"][1]["category"], "card_security")

    def test_structured_endpoint_offline(self):
        r = self.client.post(
            "/api/structured",
            json={"ticket_text": "My card 4421 had duplicate INR 4,500 charge, reverse urgently!", "use_live_llm": False},
        )
        self.assertEqual(r.status_code, 200)
        ext = r.json()["extracted"]
        self.assertEqual(ext["category"], "disputed_charge")
        self.assertEqual(ext["card_last4"], "4421")
        self.assertEqual(ext["amount_inr"], 4500.0)

    def test_rag_endpoint_offline(self):
        r = self.client.post(
            "/api/rag",
            json={"query": "Annual fee and CIBIL for Apex Horizon Travel Platinum", "use_live_llm": False},
        )
        self.assertEqual(r.status_code, 200)
        chunks = r.json()["retrieved_chunks"]
        self.assertGreaterEqual(len(chunks), 1)
        self.assertEqual(chunks[0]["doc_id"], "DOC-PLATINUM")


if __name__ == "__main__":
    unittest.main()
