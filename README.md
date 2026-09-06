# SocialPulse Analytics Backend 🚀

AI-Driven Cross-Platform Social Media Analytics Prototype for Real-Time Trend Detection, Sentiment Analysis, Demographic Inference, and Influence Network Modeling.

---

## 📌 Architecture Overview

```text
socialpulse-backend/
├── .env.example                 # Configuration template
├── requirements.txt             # Pinned backend dependencies
├── run.py                       # Application bootstrap entry point
│
├── shared/                      # Shared system utilities & models
│   ├── constants.py             # App-wide topics, weights, and labels
│   ├── logger.py                # Loguru logging setup (console + file rotation)
│   ├── schemas.py               # Complete Pydantic v2 schemas
│   └── security.py              # SHA-256 salted hashing, text anonymizer, PII safety
│
├── database/                    # Async database clients & migration scripts
│   ├── postgres_client.py       # AsyncPG connection pool with retry & transaction manager
│   ├── mongo_client.py          # Motor AsyncIOMotorClient with TTL & index management
│   ├── redis_client.py          # Redis asyncio client with automatic in-memory fallback
│   └── migrations/
│       └── init_db.sql          # TimescaleDB / PostgreSQL hypertable schema
│
├── gateway/                     # FastAPI Application Gateway
│   └── main.py                  # API endpoints, health check, CORS, and WebSockets
│
├── ingestion/                   # Ingestion connectors (Twitter, Telegram, Reddit, etc.)
├── sentiment/                   # Sentiment, emotion, and sarcasm analysis pipeline
├── demographics/                # Demographic inference and audience segmentation
├── trends/                      # Trend ranking, velocity, and anomaly detection
└── network/                     # Graph centrality, Louvain communities & ICM propagation
```

---

## 🛠️ Quick Start

### 1. Prerequisites
- Python 3.10+
- PostgreSQL (with TimescaleDB optional)
- MongoDB 6.0+
- Redis (optional — client includes built-in in-memory fallback for local prototyping)

### 2. Installation
```bash
# Clone the repository
git clone https://github.com/dashrishikesh868-ai/SIH-BACKEND.git
cd SIH-BACKEND

# Create and activate virtual environment
python -m venv venv
# Windows:
.\venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Configuration
Copy the environment template:
```bash
cp .env.example .env
```
Update `.env` with your local database credentials and API keys as needed.

### 4. Database Setup
Execute the initialization migration on your PostgreSQL instance:
```bash
psql -U postgres -d socialpulse -f database/migrations/init_db.sql
```

### 5. Running the Application
```bash
python run.py
```
The API server will start at `http://127.0.0.1:8000`.

- **Swagger Interactive API Docs:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **ReDoc Documentation:** [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)
- **Health Check:** [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)
- **Live Trends WebSocket:** `ws://127.0.0.1:8000/ws/live-trends`
