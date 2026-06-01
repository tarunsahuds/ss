from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Azure OpenAI (preferred). If azure_openai_api_key is set, agents use Azure.
    azure_openai_api_key: str = ""
    azure_openai_endpoint: str = ""
    azure_openai_api_version: str = "2024-12-01-preview"
    azure_openai_deployment: str = "gpt-4o"
    azure_openai_embed_deployment: str = "text-embedding-3-small"

    # Plain OpenAI (fallback if Azure not configured)
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_embed_model: str = "text-embedding-3-small"

    database_url: str = "sqlite:///./chennai_metro.db"
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origins(self) -> list[str]:
        # ALLOWED_ORIGINS may contain full URLs ("https://x.com"), bare
        # hostnames ("x.onrender.com" — the form Render's fromService yields),
        # or a mix. CORSMiddleware needs scheme+host, so we add https:// when
        # missing. Localhost is allowed via http://.
        out: list[str] = []
        for raw in self.allowed_origins.split(","):
            o = raw.strip().rstrip("/")
            if not o:
                continue
            if o.startswith(("http://", "https://")):
                out.append(o)
            elif o.startswith("localhost") or o.startswith("127.0.0.1"):
                out.append(f"http://{o}")
            else:
                out.append(f"https://{o}")
        return out

    @property
    def llm_configured(self) -> bool:
        return bool(self.azure_openai_api_key and self.azure_openai_endpoint) or bool(
            self.openai_api_key
        )

    @property
    def active_model_label(self) -> str:
        if self.azure_openai_api_key and self.azure_openai_endpoint:
            return f"azure:{self.azure_openai_deployment}"
        if self.openai_api_key:
            return f"openai:{self.openai_model}"
        return "(none, fallback heuristics)"


@lru_cache
def get_settings() -> Settings:
    return Settings()
