"""
Azure Synapse MCP Server
Full CRUD + Pipeline + Spark support for Claude and other MCP clients.
Auth: Azure AD, Managed Identity, Service Principal, or SQL credentials.
"""

import os
import json
import struct
import logging
from typing import Any, Optional
from contextlib import asynccontextmanager

import pyodbc
from azure.identity import (
    DefaultAzureCredential,
    ClientSecretCredential,
    ManagedIdentityCredential,
)
from azure.synapse.artifacts import ArtifactsClient
from azure.synapse.spark import SparkClient
import mcp.server.stdio
import mcp.types as types
from mcp.server import Server

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("azure-synapse-mcp")

# ---------------------------------------------------------------------------
# Config (loaded from env)
# ---------------------------------------------------------------------------

SYNAPSE_WORKSPACE   = os.environ.get("SYNAPSE_WORKSPACE_NAME", "")       # e.g. myworkspace
SYNAPSE_SQL_ENDPOINT = os.environ.get("SYNAPSE_SQL_ENDPOINT", "")         # e.g. myworkspace.sql.azuresynapse.net
SYNAPSE_DEV_ENDPOINT = os.environ.get("SYNAPSE_DEV_ENDPOINT", "")         # e.g. https://myworkspace.dev.azuresynapse.net
SYNAPSE_SPARK_POOL   = os.environ.get("SYNAPSE_SPARK_POOL", "")           # e.g. sparkpool1
SYNAPSE_DATABASE     = os.environ.get("SYNAPSE_DATABASE", "default")

# Auth mode: "default" | "service_principal" | "managed_identity" | "sql"
AUTH_MODE = os.environ.get("SYNAPSE_AUTH_MODE", "default")

# Service Principal (only needed when AUTH_MODE=service_principal)
AZURE_TENANT_ID     = os.environ.get("AZURE_TENANT_ID", "")
AZURE_CLIENT_ID     = os.environ.get("AZURE_CLIENT_ID", "")
AZURE_CLIENT_SECRET = os.environ.get("AZURE_CLIENT_SECRET", "")

# SQL auth (only needed when AUTH_MODE=sql)
SQL_USERNAME = os.environ.get("SYNAPSE_SQL_USERNAME", "")
SQL_PASSWORD = os.environ.get("SYNAPSE_SQL_PASSWORD", "")

# ---------------------------------------------------------------------------
# Credential helpers
# ---------------------------------------------------------------------------

def get_credential():
    if AUTH_MODE == "service_principal":
        return ClientSecretCredential(AZURE_TENANT_ID, AZURE_CLIENT_ID, AZURE_CLIENT_SECRET)
    elif AUTH_MODE == "managed_identity":
        return ManagedIdentityCredential()
    else:
        return DefaultAzureCredential()


def get_sql_connection(database: Optional[str] = None) -> pyodbc.Connection:
    """Return a pyodbc connection to Azure Synapse Dedicated/Serverless SQL."""
    db = database or SYNAPSE_DATABASE
    if AUTH_MODE == "sql":
        conn_str = (
            f"DRIVER={{ODBC Driver 18 for SQL Server}};"
            f"SERVER={SYNAPSE_SQL_ENDPOINT};"
            f"DATABASE={db};"
            f"UID={SQL_USERNAME};PWD={SQL_PASSWORD};"
            "Encrypt=yes;TrustServerCertificate=no;"
        )
        return pyodbc.connect(conn_str)
    else:
        # Azure AD token auth (works with DefaultAzureCredential, SP, MI)
        credential = get_credential()
        token = credential.get_token("https://database.windows.net/.default").token
        token_bytes = token.encode("utf-16-le")
        token_struct = struct.pack(f"<I{len(token_bytes)}s", len(token_bytes), token_bytes)
        SQL_COPT_SS_ACCESS_TOKEN = 1256
        conn_str = (
            f"DRIVER={{ODBC Driver 18 for SQL Server}};"
            f"SERVER={SYNAPSE_SQL_ENDPOINT};"
            f"DATABASE={db};"
            "Encrypt=yes;TrustServerCertificate=no;"
        )
        return pyodbc.connect(conn_str, attrs_before={SQL_COPT_SS_ACCESS_TOKEN: token_struct})


def get_artifacts_client() -> ArtifactsClient:
    return ArtifactsClient(SYNAPSE_DEV_ENDPOINT, get_credential())


def get_spark_client() -> SparkClient:
    return SparkClient(SYNAPSE_DEV_ENDPOINT, SYNAPSE_WORKSPACE, SYNAPSE_SPARK_POOL, get_credential())


# ---------------------------------------------------------------------------
# SQL helpers
# ---------------------------------------------------------------------------

def rows_to_dict(cursor: pyodbc.Cursor) -> list[dict]:
    columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def execute_query(sql: str, database: Optional[str] = None) -> list[dict]:
    with get_sql_connection(database) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            if cur.description:
                return rows_to_dict(cur)
            conn.commit()
            return [{"rowcount": cur.rowcount}]


# ---------------------------------------------------------------------------
# MCP Server
# ---------------------------------------------------------------------------

app = Server("azure-synapse-mcp")


@app.list_tools()
async def list_tools() -> list[types.Tool]:
    return [
        # ── SQL / Data ───────────────────────────────────────────────────
        types.Tool(
            name="list_databases",
            description="List all databases in the Azure Synapse workspace.",
            inputSchema={"type": "object", "properties": {}, "required": []},
        ),
        types.Tool(
            name="list_tables",
            description="List all tables (and views) in a Synapse database.",
            inputSchema={
                "type": "object",
                "properties": {
                    "database": {"type": "string", "description": "Database name (default: SYNAPSE_DATABASE env var)"},
                    "schema": {"type": "string", "description": "Filter by schema name (optional)"},
                },
            },
        ),
        types.Tool(
            name="describe_table",
            description="Get column names, types, and nullability for a table.",
            inputSchema={
                "type": "object",
                "properties": {
                    "table": {"type": "string", "description": "Table name, optionally schema-qualified (e.g. dbo.Sales)"},
                    "database": {"type": "string"},
                },
                "required": ["table"],
            },
        ),
        types.Tool(
            name="run_query",
            description="Execute a SQL SELECT query and return results as JSON.",
            inputSchema={
                "type": "object",
                "properties": {
                    "sql": {"type": "string", "description": "SQL SELECT statement"},
                    "database": {"type": "string"},
                },
                "required": ["sql"],
            },
        ),
        types.Tool(
            name="run_statement",
            description="Execute a DML or DDL statement (INSERT, UPDATE, DELETE, CREATE, DROP). Returns rowcount.",
            inputSchema={
                "type": "object",
                "properties": {
                    "sql": {"type": "string", "description": "SQL statement to execute"},
                    "database": {"type": "string"},
                },
                "required": ["sql"],
            },
        ),
        types.Tool(
            name="get_table_stats",
            description="Get row count and size statistics for a table.",
            inputSchema={
                "type": "object",
                "properties": {
                    "table": {"type": "string"},
                    "database": {"type": "string"},
                },
                "required": ["table"],
            },
        ),
        # ── Pipelines ────────────────────────────────────────────────────
        types.Tool(
            name="list_pipelines",
            description="List all pipelines in the Synapse workspace.",
            inputSchema={"type": "object", "properties": {}, "required": []},
        ),
        types.Tool(
            name="run_pipeline",
            description="Trigger a pipeline run. Returns the run ID.",
            inputSchema={
                "type": "object",
                "properties": {
                    "pipeline_name": {"type": "string"},
                    "parameters": {"type": "object", "description": "Key-value pipeline parameters (optional)"},
                },
                "required": ["pipeline_name"],
            },
        ),
        types.Tool(
            name="get_pipeline_run_status",
            description="Check the status of a pipeline run by run ID.",
            inputSchema={
                "type": "object",
                "properties": {"run_id": {"type": "string"}},
                "required": ["run_id"],
            },
        ),
        # ── Spark ────────────────────────────────────────────────────────
        types.Tool(
            name="list_spark_jobs",
            description="List recent Spark batch jobs on the configured Spark pool.",
            inputSchema={"type": "object", "properties": {}, "required": []},
        ),
        types.Tool(
            name="submit_spark_job",
            description="Submit a PySpark script as a Spark batch job.",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Job display name"},
                    "file": {"type": "string", "description": "ABFSS path to the .py file, e.g. abfss://container@storage.dfs.core.windows.net/job.py"},
                    "args": {"type": "array", "items": {"type": "string"}, "description": "CLI args for the script"},
                    "executor_count": {"type": "integer", "default": 2},
                    "executor_size": {"type": "string", "default": "Small"},
                },
                "required": ["name", "file"],
            },
        ),
        # ── Notebooks ────────────────────────────────────────────────────
        types.Tool(
            name="list_notebooks",
            description="List all notebooks in the Synapse workspace.",
            inputSchema={"type": "object", "properties": {}, "required": []},
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[types.TextContent]:

    def ok(data: Any) -> list[types.TextContent]:
        return [types.TextContent(type="text", text=json.dumps(data, indent=2, default=str))]

    def err(msg: str) -> list[types.TextContent]:
        return [types.TextContent(type="text", text=json.dumps({"error": msg}))]

    try:
        # ── SQL / Data ───────────────────────────────────────────────────
        if name == "list_databases":
            rows = execute_query("SELECT name FROM sys.databases ORDER BY name")
            return ok(rows)

        elif name == "list_tables":
            db = arguments.get("database")
            schema_filter = arguments.get("schema")
            sql = (
                "SELECT TABLE_SCHEMA, TABLE_NAME, TABLE_TYPE "
                "FROM INFORMATION_SCHEMA.TABLES"
            )
            if schema_filter:
                sql += f" WHERE TABLE_SCHEMA = '{schema_filter}'"
            sql += " ORDER BY TABLE_SCHEMA, TABLE_NAME"
            return ok(execute_query(sql, db))

        elif name == "describe_table":
            table = arguments["table"]
            db = arguments.get("database")
            parts = table.split(".")
            if len(parts) == 2:
                schema, tname = parts
            else:
                schema, tname = "dbo", parts[0]
            sql = (
                f"SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, CHARACTER_MAXIMUM_LENGTH "
                f"FROM INFORMATION_SCHEMA.COLUMNS "
                f"WHERE TABLE_SCHEMA = '{schema}' AND TABLE_NAME = '{tname}' "
                f"ORDER BY ORDINAL_POSITION"
            )
            return ok(execute_query(sql, db))

        elif name == "run_query":
            return ok(execute_query(arguments["sql"], arguments.get("database")))

        elif name == "run_statement":
            return ok(execute_query(arguments["sql"], arguments.get("database")))

        elif name == "get_table_stats":
            table = arguments["table"]
            db = arguments.get("database")
            sql = (
                f"SELECT SUM(row_count) AS total_rows, "
                f"SUM(reserved_page_count * 8192) / 1024.0 / 1024.0 AS size_mb "
                f"FROM sys.dm_pdw_nodes_db_partition_stats "
                f"WHERE object_id = OBJECT_ID('{table}') AND index_id <= 1"
            )
            return ok(execute_query(sql, db))

        # ── Pipelines ────────────────────────────────────────────────────
        elif name == "list_pipelines":
            client = get_artifacts_client()
            pipelines = [p.name for p in client.pipeline.get_pipelines_by_workspace()]
            return ok(pipelines)

        elif name == "run_pipeline":
            client = get_artifacts_client()
            params = arguments.get("parameters", {})
            run = client.pipeline.create_pipeline_run(arguments["pipeline_name"], parameters=params)
            return ok({"run_id": run.run_id})

        elif name == "get_pipeline_run_status":
            client = get_artifacts_client()
            run = client.pipeline_run.get_pipeline_run(arguments["run_id"])
            return ok({
                "run_id": run.run_id,
                "status": run.status,
                "pipeline_name": run.pipeline_name,
                "run_start": run.run_start,
                "run_end": run.run_end,
                "duration_ms": run.duration_in_ms,
                "message": run.message,
            })

        # ── Spark ────────────────────────────────────────────────────────
        elif name == "list_spark_jobs":
            client = get_spark_client()
            jobs = client.spark_batch.get_spark_batch_jobs()
            return ok([{"id": j.id, "name": j.name, "state": j.state} for j in (jobs.sessions or [])])

        elif name == "submit_spark_job":
            from azure.synapse.spark.models import SparkBatchJobOptions
            client = get_spark_client()
            opts = SparkBatchJobOptions(
                name=arguments["name"],
                file=arguments["file"],
                args=arguments.get("args", []),
                executor_count=arguments.get("executor_count", 2),
                executor_size=arguments.get("executor_size", "Small"),
                driver_memory="4g",
                driver_cores=1,
                executor_memory="4g",
            )
            job = client.spark_batch.create_spark_batch_job(opts)
            return ok({"job_id": job.id, "state": job.state})

        # ── Notebooks ────────────────────────────────────────────────────
        elif name == "list_notebooks":
            client = get_artifacts_client()
            notebooks = [n.name for n in client.notebook.get_notebooks_by_workspace()]
            return ok(notebooks)

        else:
            return err(f"Unknown tool: {name}")

    except Exception as e:
        logger.exception(f"Tool {name} failed")
        return err(str(e))


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

async def main():
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
