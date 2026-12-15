"""All settings are read from environment variables / a .env file.
Nothing secret is ever hard-coded here."""
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent  # .../backend


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(BASE_DIR.parent / ".env"), str(BASE_DIR / ".env")),
        extra="ignore",
    )

    # --- core ---
    database_url: str = f"sqlite:///{(BASE_DIR / 'nova.db').as_posix()}"
    secret_key: str = "change-me"          # signs login tokens + OTP hashes
    encryption_key: str = ""               # Fernet key for stored user API keys (optional)
    access_token_minutes: int = 720
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8501,http://127.0.0.1:8501"
    storage_dir: str = str(BASE_DIR / "storage")
    models_file: str = ""                  # optional path to your own models.json
    rate_limit_per_minute: int = 120

    # --- optional server-wide AI keys (users can also add their own in Settings) ---
    allow_server_keys: bool = True
    openai_api_key: str = ""
    gemini_api_key: str = ""
    anthropic_api_key: str = ""
    groq_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"

    # --- OTP delivery: email (SMTP) ---
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_use_tls: bool = True

    # --- OTP delivery: SMS (Twilio) ---
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""

    # --- OTP policy ---
    demo_otp_mode: bool = True  # LOCAL DEMO ONLY: return codes in API responses; never use in production
    otp_ttl_seconds: int = 300
    otp_max_attempts: int = 5
    otp_resend_cooldown_seconds: int = 60
    otp_max_per_hour: int = 5

    # --- uploads / voice ---
    max_upload_mb: int = 200
    stt_provider: str = "groq"             # groq | openai
    stt_model_groq: str = "whisper-large-v3-turbo"
    stt_model_openai: str = "whisper-1"
    tts_openai_model: str = "gpt-4o-mini-tts"

    # --- context window (characters, ~4 chars per token) ---
    context_char_budget: int = 24000


settings = Settings()
