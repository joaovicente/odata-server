from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv

load_dotenv()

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
