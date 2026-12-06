import os
from dataclasses import dataclass

@dataclass
class Settings:
    app_env: str = os.getenv("APP_ENV", "dev")
    base_url: str = os.getenv("BASE_URL", "http://localhost:8000").rstrip("/")
    db_url: str = os.getenv("DB_URL", "sqlite:///./bucketlistt.db")
    # WhatsApp Cloud API
    wa_token: str = os.getenv("WHATSAPP_TOKEN", "")
    wa_phone_number_id: str = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
    wa_verify_token: str = os.getenv("WHATSAPP_VERIFY_TOKEN", "bucketlistt-verify")
    wa_api_version: str = os.getenv("WA_API_VERSION", "v21.0")
    # LLM (optional)
    llm_provider: str = os.getenv("LLM_PROVIDER", "none")   # openai | none
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_base_url: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    # Razorpay
    rzp_key_id: str = os.getenv("RAZORPAY_KEY_ID", "")
    rzp_key_secret: str = os.getenv("RAZORPAY_KEY_SECRET", "")
    rzp_webhook_secret: str = os.getenv("RAZORPAY_WEBHOOK_SECRET", "")
    # Ops
    agent_webhook_url: str = os.getenv("AGENT_WEBHOOK_URL", "")
    support_phone: str = os.getenv("SUPPORT_PHONE", "+91 98765 00000")
    tickets_dir: str = os.getenv("TICKETS_DIR", "./tickets")

    @property
    def wa_live(self) -> bool: return bool(self.wa_token and self.wa_phone_number_id)
    @property
    def rzp_live(self) -> bool: return bool(self.rzp_key_id and self.rzp_key_secret)
    @property
    def llm_live(self) -> bool: return self.llm_provider == "openai" and bool(self.openai_api_key)

S = Settings()
