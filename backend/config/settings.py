import os
from dotenv import load_dotenv

load_dotenv()
Groq_API_KEY = os.getenv("groq_api_key")
Groq_MODEL = os.getenv("groq_model", "openai/gpt-oss-20b")
Groq_FALLBACK_API_KEY = os.getenv("groq_fallback_api_key") or Groq_API_KEY
Groq_FALLBACK_MODEL = os.getenv("groq_fallback_model")
PostgreSQL_URL = os.getenv("postgresql_url")
JWT_SECRET_KEY = os.getenv("jwt_secret_key_here")
JWT_ALGORITHM = os.getenv("jwt_algorithm_here")
