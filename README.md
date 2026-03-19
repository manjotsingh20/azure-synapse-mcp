# 🔷 Azure Synapse MCP Server

[![PyPI version](https://img.shields.io/pypi/v/azure-synapse-mcp.svg)](https://pypi.org/project/azure-synapse-mcp/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/)
[![MCP](https://img.shields.io/badge/MCP-compatible-green.svg)](https://modelcontextprotocol.io)

A **free, open-source** [Model Context Protocol (MCP)](https://modelcontextprotocol.io) server for **Azure Synapse Analytics** — giving Claude, Cursor, and any MCP-compatible AI client full access to your Synapse workspace.

> ✅ **No paid drivers. No Java. No vendor lock-in.**  
> Uses Microsoft's free ODBC Driver and official Azure Python SDKs.

---

## ✨ Features

| Category | Tools |
|---|---|
| **SQL / Data** | `list_databases`, `list_tables`, `describe_table`, `run_query`, `run_statement`, `get_table_stats` |
| **Pipelines** | `list_pipelines`, `run_pipeline`, `get_pipeline_run_status` |
| **Spark** | `list_spark_jobs`, `submit_spark_job` |
| **Notebooks** | `list_notebooks` |

### Why this vs the CData server?

| | **This server** | CData server |
|---|---|---|
| License | ✅ Free & open-source | ❌ Requires paid JDBC driver |
| Language | ✅ Python (pip install) | ❌ Java (Maven build required) |
| Auth | ✅ Azure AD, MI, SP, SQL | ❌ Connection string only |
| Write support | ✅ INSERT / UPDATE / DELETE / DDL | ❌ Read-only |
| Pipelines | ✅ List, trigger, monitor | ❌ Not supported |
| Spark | ✅ Submit and list jobs | ❌ Not supported |
| Notebooks | ✅ List notebooks | ❌ Not supported |

---

## 📋 Prerequisites

1. **Python 3.10+**
2. **Microsoft ODBC Driver 18 for SQL Server** — [install guide](https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server)
3. An Azure Synapse Analytics workspace
4. Appropriate Azure RBAC roles:
   - **Synapse SQL Administrator** (for SQL tools)
   - **Synapse Contributor** (for pipelines & notebooks)
   - **Synapse Spark Administrator** (for Spark tools)

---

## 🚀 Quickstart

### 1. Install

```bash
pip install azure-synapse-mcp
```

Or from source:

```bash
git clone https://github.com/YOUR_USERNAME/azure-synapse-mcp.git
cd azure-synapse-mcp
pip install -e .
```

### 2. Configure

```bash
cp .env.example .env
# Edit .env with your workspace details
```

The minimum required variables:

```env
SYNAPSE_WORKSPACE_NAME=myworkspace
SYNAPSE_SQL_ENDPOINT=myworkspace.sql.azuresynapse.net
SYNAPSE_DEV_ENDPOINT=https://myworkspace.dev.azuresynapse.net
SYNAPSE_DATABASE=default
SYNAPSE_AUTH_MODE=default   # uses az login / DefaultAzureCredential
```

### 3. Add to Claude Desktop

Edit `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS) or  
`%APPDATA%\Claude\claude_desktop_config.json` (Windows):

```json
{
  "mcpServers": {
    "azure-synapse": {
      "command": "python",
      "args": ["-m", "azure_synapse_mcp.server"],
      "env": {
        "SYNAPSE_WORKSPACE_NAME": "myworkspace",
        "SYNAPSE_SQL_ENDPOINT": "myworkspace.sql.azuresynapse.net",
        "SYNAPSE_DEV_ENDPOINT": "https://myworkspace.dev.azuresynapse.net",
        "SYNAPSE_DATABASE": "default",
        "SYNAPSE_AUTH_MODE": "default"
      }
    }
  }
}
```

Restart Claude Desktop — you'll see the Synapse tools appear. ✅

---

## 🔑 Authentication

### Option 1 — Azure CLI (easiest for local dev)

```bash
az login
# Set SYNAPSE_AUTH_MODE=default
```

### Option 2 — Service Principal

```env
SYNAPSE_AUTH_MODE=service_principal
AZURE_TENANT_ID=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
AZURE_CLIENT_ID=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
AZURE_CLIENT_SECRET=your-secret
```

### Option 3 — Managed Identity (for Azure-hosted apps)

```env
SYNAPSE_AUTH_MODE=managed_identity
```

### Option 4 — SQL Username / Password

```env
SYNAPSE_AUTH_MODE=sql
SYNAPSE_SQL_USERNAME=sqladminuser
SYNAPSE_SQL_PASSWORD=your-password
```

---

## 🛠 Available Tools

### SQL / Data

| Tool | Description |
|---|---|
| `list_databases` | List all databases in the workspace |
| `list_tables` | List tables/views, optionally filter by schema |
| `describe_table` | Get columns, types, and nullability |
| `run_query` | Execute a SELECT and return JSON results |
| `run_statement` | Execute INSERT / UPDATE / DELETE / DDL |
| `get_table_stats` | Get row count and size for a table |

### Pipelines

| Tool | Description |
|---|---|
| `list_pipelines` | List all pipelines in the workspace |
| `run_pipeline` | Trigger a pipeline run with optional parameters |
| `get_pipeline_run_status` | Monitor a run by its run ID |

### Spark

| Tool | Description |
|---|---|
| `list_spark_jobs` | List recent batch jobs on the Spark pool |
| `submit_spark_job` | Submit a PySpark script as a batch job |

### Notebooks

| Tool | Description |
|---|---|
| `list_notebooks` | List all notebooks in the workspace |

---

## 💬 Example Prompts

Once connected in Claude Desktop, try:

- *"List all tables in the sales database and describe the Orders table."*
- *"How many rows are in dbo.Transactions?"*
- *"Run the daily_etl pipeline and tell me when it finishes."*
- *"Submit the PySpark script at abfss://scripts@mystorage.dfs.core.windows.net/job.py"*
- *"Show me the last 10 failed Spark jobs."*

---

## 🤝 Contributing

PRs welcome! Please open an issue first for large changes.

```bash
pip install -e ".[dev]"
pytest tests/
```

---

## 📄 License

MIT — see [LICENSE](LICENSE).

---

## 🔗 Resources

- [Model Context Protocol docs](https://modelcontextprotocol.io)
- [Azure Synapse Analytics docs](https://learn.microsoft.com/en-us/azure/synapse-analytics/)
- [Microsoft ODBC Driver for SQL Server](https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server)
- [Submit to the MCP server registry](https://github.com/modelcontextprotocol/servers)
