"""
Configuration management with environment variable support
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file
ENV_PATH = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)

class Config:
    """Global configuration from environment variables"""
    
    # API & LLM
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
    LLM_MODEL = os.getenv("LLM_MODEL", "llama-3.1-8b-instant")
    LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.6"))
    LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "300"))
    
    # Rate limiting
    RATE_LIMIT_CALLS = int(os.getenv("RATE_LIMIT_CALLS", "12"))
    RATE_LIMIT_WINDOW = int(os.getenv("RATE_LIMIT_WINDOW", "60"))
    
    # Quiz
    MAX_QUIZ_OPTIONS = int(os.getenv("MAX_QUIZ_OPTIONS", "4"))
    
    # Evaluation
    EVAL_SAMPLE_SIZE = int(os.getenv("EVAL_SAMPLE_SIZE", "40"))
    EVAL_SHOW_DETAILS = os.getenv("EVAL_SHOW_DETAILS", "true").lower() == "true"
    
    @classmethod
    def validate(cls):
        """Validate critical configuration"""
        if not cls.GROQ_API_KEY:
            raise ValueError("❌ GROQ_API_KEY not set. Create .env file from .env.example")
        return True


# Validate on import
try:
    Config.validate()
except ValueError as e:
    print(str(e))
