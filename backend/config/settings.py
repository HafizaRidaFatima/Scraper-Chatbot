import os
from dotenv import load_dotenv

load_dotenv()
Groq_API_KEY = os.getenv("GROQ_API_KEY") or os.getenv("groq_api_key")
Groq_MODEL = os.getenv("groq_model", "openai/gpt-oss-20b")
Groq_FALLBACK_API_KEY = os.getenv("groq_fallback_api_key") or Groq_API_KEY
Groq_FALLBACK_MODEL = os.getenv("groq_fallback_model")
PostgreSQL_URL = os.getenv("postgresql_url")
JWT_SECRET_KEY = os.getenv("jwt_secret_key_here")
JWT_ALGORITHM = os.getenv("jwt_algorithm_here")
LIVEKIT_API_KEY = os.getenv("LIVEKIT_API_KEY") or os.getenv("livekit_api_key")
LIVEKIT_API_SECRET = os.getenv("LIVEKIT_API_SECRET") or os.getenv("livekit_api_secret")
LIVEKIT_SECRET_KEY = os.getenv("LIVEKIT_API_SECRET") or os.getenv("livekit_secret_key_here")
LIVEKIT_URL = os.getenv("LIVEKIT_URL") or os.getenv("livekit_url_here") or os.getenv("livekit_url")
LIVEKIT_URI = os.getenv("LIVEKIT_URL") or os.getenv("livekit_uri_here")
LIVEKIT_AGENT_NAME = "website-voice-agent"
DEEPGRAM_API_KEY = (
    os.getenv("DEEPGRAM_API_KEY")
    or os.getenv("DEEPGRAM")
    or os.getenv("DEEPGRAM_API_KEY_HERE")
    or os.getenv("deepgram_api_key_here")
)