"""Upload project scripts to Databricks Workspace and deploy as a Databricks App."""

from __future__ import annotations

from pathlib import Path

from databricks.sdk.service.apps import (
    App,
    AppDeployment,
    AppDeploymentMode,
    AppResource,
    AppResourceServingEndpoint,
    AppResourceServingEndpointServingEndpointPermission as SEP,
    AppResourceSqlWarehouse,
    AppResourceSqlWarehouseSqlWarehousePermission as SWP,
)
from databricks.sdk.service.workspace import ImportFormat

from .config import CopilotConfig
from .databricks_backend import DatabricksBackend

INCLUDE_FILES = (
    "README.md",
    "app.py",
    "app.yaml",
    "requirements.txt",
    "sql/01_setup_unity_catalog.sql",
    "src/__init__.py",
    "src/config.py",
    "src/local_store.py",
    "src/databricks_backend.py",
    "src/agent.py",
    "src/evaluate.py",
    "src/setup_databricks.py",
    "src/deploy_app.py",
    "tests/test_copilot.py",
)


def main() -> None:
    cfg = CopilotConfig.from_env()
    backend = DatabricksBackend(cfg)
    client = backend._get_client()
    user_name = client.current_user.me().user_name
    warehouse_id = backend._resolve_warehouse_id()

    project_root = Path(__file__).resolve().parent.parent
    ws_root = f"/Users/{user_name}/credit-policy-copilot"

    print(f"Uploading {len(INCLUDE_FILES)} files to Workspace path: {ws_root}")
    for rel in INCLUDE_FILES:
        local_file = project_root / rel
        ws_file = f"{ws_root}/{rel}"
        ws_parent = ws_file.rsplit("/", 1)[0]
        client.workspace.mkdirs(ws_parent)
        client.workspace.upload(
            path=ws_file,
            content=local_file.read_bytes(),
            format=ImportFormat.AUTO,
            overwrite=True,
        )
        print(f"  uploaded {rel}")

    app_name = "credit-policy-copilot"
    resources = [
        AppResource(
            name="sql-warehouse",
            sql_warehouse=AppResourceSqlWarehouse(id=warehouse_id, permission=SWP.CAN_USE),
        ),
        AppResource(
            name="llm-endpoint",
            serving_endpoint=AppResourceServingEndpoint(
                name=cfg.llm_endpoint, permission=SEP.CAN_QUERY
            ),
        ),
    ]

    try:
        app_obj = client.apps.get(app_name)
        print(f"Existing Databricks App found: {app_name}")
    except Exception:  # noqa: BLE001
        print(f"Creating Databricks App: {app_name} (allocating compute)...")
        app_obj = client.apps.create_and_wait(
            App(
                name=app_name,
                description="FinTech Credit & Policy Copilot (Free Edition)",
                default_source_code_path=f"/Workspace{ws_root}",
                resources=resources,
            )
        )

    sp_id = app_obj.service_principal_client_id
    if sp_id:
        print(f"Granting Unity Catalog access on {cfg.catalog}.{cfg.schema} to SP {sp_id}...")
        for sql in (
            f"GRANT USE CATALOG ON CATALOG {cfg.catalog} TO `{sp_id}`",
            f"GRANT USE SCHEMA ON SCHEMA {cfg.catalog}.{cfg.schema} TO `{sp_id}`",
            f"GRANT SELECT ON SCHEMA {cfg.catalog}.{cfg.schema} TO `{sp_id}`",
            f"GRANT EXECUTE ON SCHEMA {cfg.catalog}.{cfg.schema} TO `{sp_id}`",
        ):
            backend._execute_sql(sql, use_schema=False)

    print(f"Deploying {app_name} from /Workspace{ws_root}...")
    deployment = client.apps.deploy_and_wait(
        app_name=app_name,
        app_deployment=AppDeployment(
            source_code_path=f"/Workspace{ws_root}",
            mode=AppDeploymentMode.SNAPSHOT,
        ),
    )
    final_app = client.apps.get(app_name)
    print(f"Deployment status: {deployment.status.state if deployment.status else 'UNKNOWN'}")
    print(f"App URL: {final_app.url}")
    print(f"Workspace Files URL: {client.config.host.rstrip('/')}/#workspace{ws_root}")


if __name__ == "__main__":
    main()
