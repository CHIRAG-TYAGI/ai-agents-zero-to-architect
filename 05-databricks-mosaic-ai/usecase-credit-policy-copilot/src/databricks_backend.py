"""Databricks Free Edition backend adapter (lazy-imported only in DATABRICKS_MODE=databricks).

Keeps the exact same interface as local_store.py so the agent switches cleanly
when connected to a live Databricks Free Edition workspace.
"""

from __future__ import annotations

import json
import os
from typing import Any

from .config import CopilotConfig


class DatabricksBackend:
    """Adapter for Unity Catalog SQL Functions, Vector Search, Foundation Models, and MLflow."""

    def __init__(self, config: CopilotConfig) -> None:
        self.config = config
        self._workspace_client = None

    def _active_profile(self) -> str | None:
        if os.getenv("DATABRICKS_APP_NAME"):
            return None
        return self.config.profile or None

    def _get_client(self):
        if self._workspace_client is None:
            from databricks.sdk import WorkspaceClient

            self._workspace_client = WorkspaceClient(profile=self._active_profile())
        return self._workspace_client

    def _resolve_warehouse_id(self) -> str:
        if self.config.sql_warehouse_id:
            return self.config.sql_warehouse_id
        client = self._get_client()
        warehouses = list(client.warehouses.list())
        if not warehouses:
            raise RuntimeError("No SQL Warehouse found in Databricks workspace.")
        return str(warehouses[0].id)

    def _execute_sql(self, statement: str, use_schema: bool = True) -> list[dict[str, Any]]:
        from databricks.sdk.service.sql import StatementState

        client = self._get_client()
        warehouse_id = self._resolve_warehouse_id()
        kwargs: dict[str, Any] = {
            "warehouse_id": warehouse_id,
            "statement": statement,
            "wait_timeout": "50s",
        }
        if use_schema:
            kwargs["catalog"] = self.config.catalog
            kwargs["schema"] = self.config.schema
        resp = client.statement_execution.execute_statement(**kwargs)
        if resp.status and resp.status.state != StatementState.SUCCEEDED:
            err = resp.status.error.message if resp.status.error else str(resp.status.state)
            raise RuntimeError(f"SQL execution failed: {err}")

        manifest = resp.manifest
        result = resp.result
        if not manifest or not manifest.schema or not result or not result.data_array:
            return []
        cols = [col.name for col in manifest.schema.columns]
        return [dict(zip(cols, row)) for row in result.data_array]

    def get_applicant_risk_profile(self, applicant_id: str) -> dict[str, Any]:
        """Call Unity Catalog SQL function get_applicant_risk_profile."""
        safe_id = applicant_id.strip().upper().replace("'", "")
        fq_fn = f"{self.config.catalog}.{self.config.schema}.get_applicant_risk_profile"
        rows = self._execute_sql(f"SELECT * FROM {fq_fn}('{safe_id}')")
        if not rows:
            raise KeyError(f"Applicant {applicant_id!r} not found in Unity Catalog.")
        row = rows[0]
        for num_col in ("monthly_income_inr", "existing_monthly_emi_inr", "requested_limit_inr"):
            row[num_col] = float(row[num_col])
        for int_col in ("credit_score", "account_tenure_months"):
            row[int_col] = int(row[int_col])
        return row

    def calculate_foir_eligibility(
        self,
        monthly_income_inr: float,
        existing_monthly_emi_inr: float,
        requested_limit_inr: float,
    ) -> dict[str, Any]:
        """Call Unity Catalog SQL function calculate_foir_eligibility."""
        fq_fn = f"{self.config.catalog}.{self.config.schema}.calculate_foir_eligibility"
        sql = (
            f"SELECT TO_JSON({fq_fn}({float(monthly_income_inr)}, "
            f"{float(existing_monthly_emi_inr)}, {float(requested_limit_inr)})) AS res"
        )
        rows = self._execute_sql(sql)
        raw = rows[0]["res"]
        parsed = json.loads(raw) if isinstance(raw, str) else dict(raw)
        for key in ("estimated_new_emi", "total_emi", "foir_ratio", "max_standard_limit"):
            parsed[key] = float(parsed[key])
        return parsed

    def _get_vector_search_client(self):
        from databricks.vector_search.client import VectorSearchClient

        client = self._get_client()
        auth_header = client.config.authenticate().get("Authorization", "")
        token = auth_header.removeprefix("Bearer ").strip()
        return VectorSearchClient(
            workspace_url=client.config.host,
            personal_access_token=token or None,
            disable_notice=True,
        )

    def search_credit_policy(self, query: str, top_k: int = 3) -> list[dict[str, Any]]:
        """Query Mosaic AI Vector Search Delta Sync index (falls back to UC Delta table if still provisioning)."""
        try:
            endpoint_name = self.config.vs_endpoint
            if not endpoint_name:
                client = self._get_client()
                endpoints = list(client.vector_search_endpoints.list_endpoints())
                if not endpoints:
                    raise RuntimeError("No Vector Search endpoint found.")
                endpoint_name = str(endpoints[0].name)

            vsc = self._get_vector_search_client()
            index = vsc.get_index(
                endpoint_name=endpoint_name,
                index_name=self.config.vs_index,
            )
            resp = index.similarity_search(
                query_text=query,
                columns=["chunk_id", "policy_section", "title", "chunk_text"],
                num_results=top_k,
            )
            cols = [c["name"] for c in resp["manifest"]["columns"]]
            rows = resp.get("result", {}).get("data_array", [])
            out: list[dict[str, Any]] = []
            for row in rows:
                item = dict(zip(cols, row[:-1]))
                item["score"] = round(float(row[-1]), 4)
                out.append(item)
            return out
        except Exception:  # noqa: BLE001
            # While a new Vector Search endpoint finishes initial provisioning (~10-20 min),
            # read live policy chunks from Unity Catalog Delta table and rank with shared helper.
            from .local_store import rank_policy_chunks

            rows = self._execute_sql(
                f"SELECT chunk_id, policy_section, title, chunk_text "
                f"FROM {self.config.catalog}.{self.config.schema}.credit_policy_chunks"
            )
            return rank_policy_chunks(rows, query, top_k=top_k, source="uc_delta_fallback")

    def generate_narrative(self, prompt: str) -> str:
        """Call Databricks Foundation Model serving endpoint via WorkspaceClient."""
        from databricks.sdk.service.serving import ChatMessage, ChatMessageRole

        client = self._get_client()
        response = client.serving_endpoints.query(
            name=self.config.llm_endpoint,
            messages=[ChatMessage(role=ChatMessageRole.USER, content=prompt)],
            temperature=0.0,
            max_tokens=300,
        )
        return str(response.choices[0].message.content)

    def log_trace(self, trace_record: dict[str, Any]) -> None:
        """Log structured run parameters & decision metrics to Databricks MLflow."""
        import mlflow

        client = self._get_client()
        profile = self._active_profile()
        tracking_uri = f"databricks://{profile}" if profile else "databricks"
        mlflow.set_tracking_uri(tracking_uri)

        user_name = client.current_user.me().user_name
        exp_name = os.getenv(
            "MLFLOW_EXPERIMENT_NAME", f"/Users/{user_name}/{self.config.schema}_traces"
        )
        try:
            mlflow.set_experiment(exp_name)
            with mlflow.start_run(run_name=f"copilot_{trace_record['applicant_id']}"):
                mlflow.log_params(
                    {
                        "applicant_id": trace_record["applicant_id"],
                        "decision": trace_record["decision"],
                        "mode": "databricks",
                        "llm_endpoint": self.config.llm_endpoint,
                    }
                )
                mlflow.log_metrics(
                    {
                        "foir_ratio": float(trace_record["foir_ratio"]),
                        "recommended_limit_inr": float(trace_record["recommended_limit_inr"]),
                        "latency_ms": float(trace_record["latency_ms"]),
                    }
                )
                mlflow.log_dict(trace_record, "copilot_trace.json")
        except Exception as exc:  # noqa: BLE001
            # Keep UI responsive even if an App Service Principal lacks experiment write ACL
            print(f"[MLflow warning] Could not log trace to {exp_name}: {exc}")
