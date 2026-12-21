"""Runtime configuration for switching between offline local mode and Databricks mode."""

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class CopilotConfig:
    """Configuration values loaded from environment variables."""

    mode: str
    llm_provider: str
    catalog: str
    schema: str
    sql_warehouse_id: str
    vs_endpoint: str
    vs_index: str
    llm_endpoint: str
    profile: str
    trace_log_path: str

    @classmethod
    def from_env(cls) -> "CopilotConfig":
        """Build configuration from environment variables with safe local defaults."""
        catalog = os.getenv("DATABRICKS_CATALOG", "workspace")
        schema = os.getenv("DATABRICKS_SCHEMA", "credit_copilot")
        return cls(
            mode=os.getenv("DATABRICKS_MODE", "local").strip().lower(),
            llm_provider=os.getenv("LLM_PROVIDER", "deterministic").strip().lower(),
            catalog=catalog,
            schema=schema,
            sql_warehouse_id=os.getenv("DATABRICKS_SQL_WAREHOUSE_ID", ""),
            vs_endpoint=os.getenv("DATABRICKS_VS_ENDPOINT", ""),
            vs_index=os.getenv("DATABRICKS_VS_INDEX", f"{catalog}.{schema}.credit_policy_index"),
            llm_endpoint=os.getenv(
                "DATABRICKS_LLM_ENDPOINT", "databricks-meta-llama-3-3-70b-instruct"
            ),
            profile=os.getenv("DATABRICKS_CONFIG_PROFILE", "free-ed"),
            trace_log_path=os.getenv("COPILOT_TRACE_LOG", ".local_traces.jsonl"),
        )
