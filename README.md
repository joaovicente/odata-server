# odata-server

This project provides a Python-based FastAPI server that dynamically exposes Databricks Unity Catalog tables as OData v4 services.

## Features

- **Dynamic Schema Discovery**: Automatically fetches table definitions from Databricks Unity Catalog.
- **OData $metadata**: Generates CSDL XML metadata on the fly.
- **SQL Translation**: Translates OData query options (`$filter`, `$select`, `$top`, `$skip`, `$orderby`) into Databricks SQL.
- **Mock Mode**: Built-in mock data support for testing without a live Databricks connection.

## Prerequisites

- Python 3.9+
- A Databricks workspace with a SQL Warehouse or Cluster (if not using Mock Mode).

## Installation

1. Clone the repository and navigate to the project directory.
2. Install the required dependencies and create a virtual environment:

   ```bash
   uv sync
   ```
   > [!TIP]
   > If the `uv` command is not recognized, you can use `python -m uv` instead.

## Configuration

1. Copy `.env.example` to `.env`:
   ```bash
   # Windows
   copy .env.example .env

   # macOS/Linux
   cp .env.example .env
   ```
2. Edit `.env` with your Databricks credentials:

   ```ini
   DATABRICKS_SERVER_HOSTNAME=your-hostname.cloud.databricks.com
   DATABRICKS_HTTP_PATH=/sql/1.0/warehouses/your-id
   DATABRICKS_PERSONAL_ACCESS_TOKEN=dapi...
   DATABRICKS_CATALOG=main
   DATABRICKS_SCHEMA=default
   USE_MOCK=true  # Set to false to connect to live Databricks
   ```

## Running the Server

Start the server using `uv run`:

```bash
uv run odata-server
```

The API will be available at `http://localhost:8000`.

## Testing the API

### 1. Service Root
Check if the server is running:
- `http://localhost:8000/`

### 2. OData Metadata
View the dynamically generated entity definitions:
- `http://localhost:8000/odata/$metadata`

### 3. Querying Data
Access a table (e.g., `Products` if in Mock Mode):
- `http://localhost:8000/odata/Products`

### 4. Advanced Queries
Try OData query parameters:
- **Filtering**: `http://localhost:8000/odata/Products?$filter=UnitPrice gt 20`
- **Projection**: `http://localhost:8000/odata/Products?$select=ProductName,UnitPrice`
- **Paging**: `http://localhost:8000/odata/Products?$top=1&$skip=1`
- **Ordering**: `http://localhost:8000/odata/Products?$orderby=ProductName desc`

### 5. Test it with LINQPad
![LINQPad](resources/linqpad.png)
https://www.linqpad.net/download.aspx

## Project Structure

- `src/odata_server/`: Principal package directory.
  - `main.py`: FastAPI application and routes.
  - `databricks.py`: Databricks and Mock data client.
  - `engine.py`: OData logic (XML metadata, SQL translation).
  - `config.py`: Configuration and environment settings.
- `pyproject.toml`: Modern project configuration and dependencies.
- `uv.lock`: Locked dependency versions.
