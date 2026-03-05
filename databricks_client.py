import os
from typing import List, Dict, Any
from databricks import sql
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

load_dotenv()

from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
    
    databricks_server_hostname: str = ""
    databricks_http_path: str = ""
    databricks_personal_access_token: str = ""
    databricks_catalog: str = "main"
    databricks_schema: str = "default"
    use_mock: bool = True

    @property
    def cleaned_server_hostname(self) -> str:
        return self.databricks_server_hostname.replace("https://", "").replace("http://", "").split("/")[0]

    @property
    def cleaned_http_path(self) -> str:
        # If it's a full URL, extract the path part starting with /sql/
        path = self.databricks_http_path
        if "://" in path:
            path = "/" + "/".join(path.split("/")[3:])
        return path.rstrip("/")

    @property
    def is_configured(self) -> bool:
        return bool(self.databricks_server_hostname and self.databricks_http_path and self.databricks_personal_access_token)

settings = Settings()

# Force Mock if not configured
if not settings.is_configured:
    settings.use_mock = True

import sqlite3

class DatabricksClient:
    def __init__(self):
        self.mock_data = {
            "Products": [
                {"ProductID": 1, "ProductName": "Chai", "UnitPrice": 18.0, "UnitsInStock": 39},
                {"ProductID": 2, "ProductName": "Chang", "UnitPrice": 19.0, "UnitsInStock": 17},
                {"ProductID": 3, "ProductName": "Aniseed Syrup", "UnitPrice": 10.0, "UnitsInStock": 13},
                {"ProductID": 4, "ProductName": "Chef Anton's Gumbo Mix", "UnitPrice": 21.35, "UnitsInStock": 0},
            ],
            "Categories": [
                {"CategoryID": 1, "CategoryName": "Beverages", "Description": "Soft drinks, coffees, teas, beers, and ales"},
                {"CategoryID": 2, "CategoryName": "Condiments", "Description": "Sweet and savory sauces, relishes, spreads, and seasonings"},
            ],
            "Suppliers": [
                {"SupplierID": 1, "CompanyName": "Exotic Liquids", "ContactName": "Charlotte Cooper", "City": "London"},
                {"SupplierID": 2, "CompanyName": "New Orleans Cajun Delights", "ContactName": "Shelley Burke", "City": "New Orleans"},
            ]
        }
        self.mock_schema = {
            "Products": [
                {"column_name": "ProductID", "data_type": "int"},
                {"column_name": "ProductName", "data_type": "string"},
                {"column_name": "UnitPrice", "data_type": "double"},
                {"column_name": "UnitsInStock", "data_type": "int"},
            ],
            "Categories": [
                {"column_name": "CategoryID", "data_type": "int"},
                {"column_name": "CategoryName", "data_type": "string"},
                {"column_name": "Description", "data_type": "string"},
            ],
            "Suppliers": [
                {"column_name": "SupplierID", "data_type": "int"},
                {"column_name": "CompanyName", "data_type": "string"},
                {"column_name": "ContactName", "data_type": "string"},
                {"column_name": "City", "data_type": "string"},
            ]
        }
        
        # Initialize in-memory SQLite for mocks
        self._setup_mock_db()

    def _setup_mock_db(self):
        self.conn = sqlite3.connect(":memory:", check_same_thread=False)
        for table_name, rows in self.mock_data.items():
            if not rows: continue
            cols = ", ".join([f"`{k}`" for k in rows[0].keys()])
            placeholders = ", ".join(["?" for _ in rows[0].keys()])
            self.conn.execute(f"CREATE TABLE `{table_name}` ({cols})")
            self.conn.executemany(
                f"INSERT INTO `{table_name}` ({cols}) VALUES ({placeholders})",
                [tuple(row.values()) for row in rows]
            )
        self.conn.commit()

    def get_tables(self) -> List[str]:
        if settings.use_mock:
            return list(self.mock_schema.keys())
        
        with sql.connect(
            server_hostname=settings.cleaned_server_hostname,
            http_path=settings.cleaned_http_path,
            access_token=settings.databricks_personal_access_token
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute(f"SHOW TABLES IN {settings.databricks_catalog}.{settings.databricks_schema}")
                return [row.tableName for row in cursor.fetchall()]

    def get_table_schema(self, table_name: str) -> List[Dict[str, str]]:
        if settings.use_mock:
            return self.mock_schema.get(table_name, [])

        with sql.connect(
            server_hostname=settings.cleaned_server_hostname,
            http_path=settings.cleaned_http_path,
            access_token=settings.databricks_personal_access_token
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute(f"DESCRIBE TABLE {settings.databricks_catalog}.{settings.databricks_schema}.{table_name}")
                return [{"column_name": row.col_name, "data_type": row.data_type} for row in cursor.fetchall()]

    def execute_query(self, query: str) -> List[Dict[str, Any]]:
        if settings.use_mock:
            # SQLite handles backticks mostly fine, but we might need to strip the catalog/schema prefixes
            # that were added for Databricks.
            clean_query = query.replace(f"`{settings.databricks_catalog}`.`{settings.databricks_schema}`.", "")
            cursor = self.conn.execute(clean_query)
            columns = [desc[0] for desc in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]

        with sql.connect(
            server_hostname=settings.cleaned_server_hostname,
            http_path=settings.cleaned_http_path,
            access_token=settings.databricks_personal_access_token
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute(query)
                columns = [desc[0] for desc in cursor.description]
                return [dict(zip(columns, row)) for row in cursor.fetchall()]

db_client = DatabricksClient()
