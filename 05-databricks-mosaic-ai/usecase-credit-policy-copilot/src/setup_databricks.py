"""Provision Unity Catalog tables, UC SQL Functions, and 1 Vector Search index on Free Edition."""

from __future__ import annotations

import os
from pathlib import Path
import time

from .config import CopilotConfig
from .databricks_backend import DatabricksBackend


def _split_sql_statements(sql_text: str) -> list[str]:
    """Split SQL script into executable statements, ignoring comments and semicolons in quotes."""
    cleaned = "\n".join(
        line for line in sql_text.splitlines() if not line.strip().startswith("--")
    )
    statements: list[str] = []
    buf: list[str] = []
    in_single_quote = False
    i = 0
    while i < len(cleaned):
        ch = cleaned[i]
        if ch == "'":
            # Handle escaped '' inside SQL string literals
            if in_single_quote and i + 1 < len(cleaned) and cleaned[i + 1] == "'":
                buf.append("''")
                i += 2
                continue
            in_single_quote = not in_single_quote
            buf.append(ch)
        elif ch == ";" and not in_single_quote:
            stmt = "".join(buf).strip()
            if stmt:
                statements.append(stmt)
            buf = []
        else:
            buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        statements.append(tail)
    return statements


def main() -> None:
    cfg = CopilotConfig.from_env()
    backend = DatabricksBackend(cfg)
    client = backend._get_client()
    warehouse_id = backend._resolve_warehouse_id()
    print(f"Connected as: {client.current_user.me().user_name}")
    print(f"Using SQL Warehouse: {warehouse_id}")

    sql_path = Path(__file__).resolve().parent.parent / "sql" / "01_setup_unity_catalog.sql"
    statements = [
        s
        for s in _split_sql_statements(sql_path.read_text(encoding="utf-8"))
        if not s.upper().startswith(("USE CATALOG", "USE SCHEMA"))
    ]
    print(f"Executing {len(statements)} SQL statements from {sql_path.name}...")
    for idx, stmt in enumerate(statements, start=1):
        first_line = stmt.splitlines()[0][:70]
        print(f"  [{idx}/{len(statements)}] {first_line}...")
        use_schema = not stmt.upper().startswith("CREATE SCHEMA")
        backend._execute_sql(stmt, use_schema=use_schema)

    # Optional: test ai_query() enrichment on Free Edition
    try:
        print("Running ai_query() enrichment on credit_applicants...")
        backend._execute_sql(
            f"""
            UPDATE {cfg.catalog}.{cfg.schema}.credit_applicants
            SET ai_risk_tag = ai_query(
              '{cfg.llm_endpoint}',
              CONCAT('Reply with ONE tag only (LOW_RISK, KYC_HOLD, or HIGH_LEVERAGE) for: ', application_notes)
            )
            """
        )
        print("  ai_query() enrichment succeeded!")
    except Exception as exc:  # noqa: BLE001
        print(f"  ai_query() skipped/warning: {exc}")

    # Create 1 AI Search / Vector Search endpoint (Free Edition limit: 1 endpoint)
    vsc = backend._get_vector_search_client()
    endpoint_name = cfg.vs_endpoint or "credit_copilot_vs"
    existing_eps = [str(e.name) for e in client.vector_search_endpoints.list_endpoints()]
    if existing_eps:
        endpoint_name = existing_eps[0]
        print(f"Reusing existing Vector Search endpoint: {endpoint_name}")
    else:
        print(f"Creating Vector Search endpoint: {endpoint_name} (this can take ~2-5 mins)...")
        vsc.create_endpoint(name=endpoint_name, endpoint_type="STANDARD")

    # Wait until endpoint is ONLINE
    for attempt in range(40):
        ep = client.vector_search_endpoints.get_endpoint(endpoint_name)
        state = str(ep.endpoint_status.state) if ep.endpoint_status else "UNKNOWN"
        if "ONLINE" in state:
            print(f"Vector Search endpoint {endpoint_name} is ONLINE.")
            break
        print(f"  Waiting for endpoint {endpoint_name} ({state}) [{attempt + 1}/40]...")
        time.sleep(15)

    # Create Delta Sync Index on credit_policy_chunks
    index_name = f"{cfg.catalog}.{cfg.schema}.credit_policy_index"
    source_table = f"{cfg.catalog}.{cfg.schema}.credit_policy_chunks"
    try:
        vsc.get_index(endpoint_name=endpoint_name, index_name=index_name)
        print(f"Vector Search index already exists: {index_name}")
    except Exception:  # noqa: BLE001
        emb_model = os.getenv("DATABRICKS_EMB_ENDPOINT", "databricks-gte-large-en")
        print(f"Creating Delta Sync index {index_name} with {emb_model}...")
        vsc.create_delta_sync_index(
            endpoint_name=endpoint_name,
            index_name=index_name,
            source_table_name=source_table,
            pipeline_type="TRIGGERED",
            primary_key="chunk_id",
            embedding_source_column="chunk_text",
            embedding_model_endpoint_name=emb_model,
        )

    # Wait until index is ready & synced
    idx = vsc.get_index(endpoint_name=endpoint_name, index_name=index_name)
    for attempt in range(30):
        desc = idx.describe()
        status = desc.get("status", {})
        if status.get("ready"):
            print(f"Vector Search index {index_name} is READY!")
            break
        print(f"  Waiting for index sync ({status.get('message', 'initializing')}) [{attempt + 1}/30]...")
        time.sleep(10)

    print("\nProvisioning complete! Export these to run in databricks mode:")
    print(f"  $env:DATABRICKS_MODE = 'databricks'")
    print(f"  $env:DATABRICKS_SQL_WAREHOUSE_ID = '{warehouse_id}'")
    print(f"  $env:DATABRICKS_VS_ENDPOINT = '{endpoint_name}'")
    print(f"  $env:DATABRICKS_VS_INDEX = '{index_name}'")


if __name__ == "__main__":
    main()
