# Scraper Website Chatbot

## 1. Project Name

**Scraper Website Chatbot** is a web app that crawls website content, indexes it,
and lets signed-in users ask questions about that content.

## 2. Features

- User sign-up and login with password hashing and JWT authentication.
- Crawl one page (`specific`) or linked pages across a site (`whole`).
- Whole-site crawling also discovers same-site pages listed in XML sitemaps.
- Extract visible page text, tables, image alt text and captions, form labels
  and public field values, titles, headings, contacts, and footer details.
- Image-caption questions are grounded in image/caption chunks; if multiple
  pages could match, the assistant asks which page or image you mean.
- Split text into overlapping chunks and create 384-dimensional embeddings.
- Answer questions with PostgreSQL full-text keyword search, cross-encoder
  reranking, and a Groq-hosted language model.
- Live voice conversations with LiveKit, Deepgram speech recognition, and
  spoken answers.
- View indexed pages and chat history.
- Optional Playwright Chromium crawling for JavaScript-heavy sites.

The scraper does not read text embedded inside images (OCR) or download linked
PDFs and other non-HTML documents. Hidden, password, and file-upload form fields
are excluded. A crawl is limited to 500 pages; pages that the server blocks or
does not return successfully are skipped. JavaScript-heavy sites may require
the optional Chromium crawler described below.

Chat and voice retrieval combine PostgreSQL full-text keyword search with
pgvector cosine-similarity search using reciprocal-rank fusion. Chat then
cross-encoder reranks the results. The standalone scraper menu has a separate
simple keyword search.

## 3. Architecture and Schema
## Architecture

![Architecture Diagram](docs/architecture.png)

## Database Diagram

![Database Diagram](docs/database.png)
## 4. Tech Stack

| Area | Technology |
| --- | --- |
| Frontend | Streamlit |
| API | FastAPI |
| Database | PostgreSQL, SQLAlchemy, pgvector |
| Authentication | PyJWT, Passlib, bcrypt |
| Scraping and extraction | HTTPX, BeautifulSoup, Trafilatura |
| JavaScript-enabled crawling | Playwright with Chromium (optional) |
| Embeddings | Sentence Transformers, `all-MiniLM-L6-v2` (384 dimensions) |
| Reranking | Sentence Transformers, `cross-encoder/ms-marco-MiniLM-L-6-v2` |
| Answer generation | Groq API |
| Voice interaction | Browser Web Speech API (speech recognition and synthesis) |

## 5. Installation Steps

### Requirements

- Python and pip
- PostgreSQL with the pgvector extension installed
- A Groq API key
- LiveKit project URL, API key, and API secret
- A Deepgram API key for speech recognition and speech generation

Run these commands in PowerShell from the project root:

```powershell
py -m venv .venv-backend
.\.venv-backend\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend\requirements.txt
pip install -r voice\requirements.txt
deactivate
py -m venv .venv-frontend
.\.venv-frontend\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r frontend\requirements.txt
```

Install each component's requirements file in its corresponding environment.

Create a `.env` file in the project root:

```dotenv
postgresql_url=postgresql+psycopg://USER:PASSWORD@localhost:5432/DATABASE
jwt_secret_key_here=replace-with-a-long-random-secret
groq_api_key=your-groq-api-key
LIVEKIT_URL=wss://your-livekit-project.livekit.cloud
LIVEKIT_API_KEY=your-livekit-api-key
LIVEKIT_API_SECRET=your-livekit-api-secret
DEEPGRAM_API_KEY=your-deepgram-api-key

# Optional settings
groq_model=openai/gpt-oss-20b
groq_fallback_api_key=your-fallback-api-key
groq_fallback_model=your-fallback-model
API_BASE_URL=http://127.0.0.1:8000
EMBEDDING_NUM_THREADS=1
```

The app enables the PostgreSQL `vector` extension during backend startup. If the
database user cannot create extensions, ask the database administrator to enable
pgvector first. Backend startup also creates a cosine HNSW index for vector
search; the first index build may take extra time on a large database. Keep
`.env` private and never commit real credentials.

For JavaScript-heavy sites, install the Chromium browser:

```powershell
.\.venv-backend\Scripts\Activate.ps1
python -m playwright install chromium
```

Then set `USE_BROWSER = True` in `backend/scraper/choose_mode.py` to use it.

## 6. Usage

Open two PowerShell terminals in the project root and activate the matching
virtual environment in each.

Terminal 1 - start the backend:

```powershell
.\.venv-backend\Scripts\Activate.ps1
uvicorn backend.main:app --reload
```

Terminal 2 - start the frontend:

```powershell
.\.venv-frontend\Scripts\Activate.ps1
python -m streamlit run frontend\app.py
```

Open `http://localhost:8501` in your browser, create an account, and log in.
Add a website to crawl; when its status is `ready`, select it and ask questions.
For voice interaction, start the LiveKit voice agent in a third terminal using
the backend environment:

```powershell
.\.venv-backend\Scripts\Activate.ps1
python -m voice.agent dev
```

Then tap the microphone button and speak: Deepgram STT transcribes the user's
speech, the assistant answers using the website context, and Deepgram TTS speaks
the answer. Allow microphone access when your browser asks. Regular text chat
continues to work without starting the voice agent.
The API documentation is available at `http://127.0.0.1:8000/docs`.

The frontend crawls a whole site by default. To run the standalone scraper
instead, use this command from the project root:

```powershell
.\.venv-backend\Scripts\Activate.ps1
python -m backend.scraper.choose_mode
```

The standalone scraper offers contact extraction, page names, full text, and
keyword search.

## 7. Folder Structure

```text
.
├── .env                              # Local settings and secrets (do not commit)
├── .gitignore                        # Files excluded from Git
├── README.md                         # Project documentation
├── frontend/
│   ├── requirements.txt              # Frontend dependencies
│   └── app.py                        # Streamlit user interface
├── backend/
│   ├── requirements.txt              # Backend dependencies
│   ├── __init__.py
│   ├── auth.py                       # Password hashing and JWT authentication
│   ├── main.py                       # FastAPI app, startup, and router registration
│   ├── config/
│   │   ├── __init__.py
│   │   └── settings.py               # Loads environment settings
│   ├── database/
│   │   ├── __init__.py
│   │   ├── connection.py             # SQLAlchemy engine and sessions
│   │   └── models.py                 # Database table models
│   ├── ingestion/
│   │   ├── __init__.py
│   │   ├── chunks.py                 # Splits extracted text into chunks
│   │   ├── embeddings.py             # Creates text embeddings
│   │   └── vector_store.py           # Saves and searches vectors in pgvector
│   ├── query/
│   │   ├── __init__.py
│   │   ├── answer.py                 # Builds context and requests LLM answers
│   │   ├── rerank.py                 # Reranks retrieved chunks
│   │   └── retrieve.py               # Retrieves relevant site chunks
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── chat.py                   # Chat jobs and chat responses
│   │   ├── history.py                # Chat history endpoint
│   │   ├── login.py                  # Signup and login endpoints
│   │   └── scraper.py                # Scraping and site endpoints
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── chat.py                   # Chat request/response schemas
│   │   ├── history.py                # History response schema
│   │   ├── login.py                  # Authentication schemas
│   │   └── scraper.py                # Scraper and site schemas
│   ├── scraper/
│   │   ├── __init__.py
│   │   ├── choose_mode.py            # Selects crawler and exposes scraper flow
│   │   ├── chromium.py               # Optional Playwright crawler
│   │   ├── extractor.py              # Extracts text and contact details
│   │   ├── fetcher.py                # HTTP crawler and link discovery
│   │   └── text_identify.py          # Cleans and identifies readable page text
├── voice/
│   ├── requirements.txt              # Voice agent and plugin dependencies
│   ├── __init__.py
│   ├── agent.py                      # LiveKit voice agent
│   └── retrieval.py                  # Voice-specific retrieval
```

## 8. License

No license has been specified for this project yet. Add a `LICENSE` file to
choose and document the terms for using, modifying, and distributing it.
