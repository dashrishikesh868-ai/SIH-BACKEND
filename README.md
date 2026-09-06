# 📊 SocialPulse Analytics

> AI-Driven Social Media Analytics Framework  
> Analyzes sentiment, demographics, trends, and network influence across Twitter, Telegram, Reddit, and YouTube.

---

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- Node.js 18+ (for frontend)

### 1. Clone & Install

```bash
# Install Python dependencies
pip install -r requirements.txt

# Download spaCy language model
python -m spacy download en_core_web_sm

# Set up project (creates DB, checks packages)
python setup.py
```

### 2. Configure Environment (.env)

Edit `.env` and add your API keys:
```ini
APP_NAME=SocialPulse Analytics
APP_ENV=development
APP_HOST=127.0.0.1
APP_PORT=8000
DEBUG=True

# SQLite Database (auto-created)
SQLITE_DB_PATH=./socialpulse.db

# Privacy Salt
HASH_SALT=your_secure_salt_here

# API Keys (Optional - demo data available)
TWITTER_BEARER_TOKEN=your_token
TELEGRAM_API_ID=your_id
TELEGRAM_API_HASH=your_hash
REDDIT_CLIENT_ID=your_id
REDDIT_CLIENT_SECRET=your_secret
YOUTUBE_API_KEY=your_key
```

### 3. Generate Realistic Demo Data (Instant Testing)

If you don't have API keys yet, fill the database with demo posts, sentiments, demographics, and network interactions:
```bash
python tools/demo_data_generator.py --posts 200
```

### 4. Start the Backend

```bash
python run.py
```
- Interactive API Docs (Swagger): [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- Health Check: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

---

## 🏗️ Architecture & Modules

SocialPulse is built with **FastAPI**, **SQLAlchemy**, and zero external message brokers (no Kafka, Celery, Redis, or Docker needed for local development):

- **`ingestion/`**: Data connectors for Twitter, Reddit, YouTube, Telegram with deterministic, salted SHA-256 user hashing and PII masking.
- **`sentiment/`**: 4-tier NLP pipeline analyzing Polarity (-1.0 to +1.0), 7 Emotions, Sarcasm, and Topic Stance.
- **`demographics/`**: Privacy-preserving user profiling with bio NLP parsing, age group inference, gender extraction, location resolution, and interest taxonomy mapping.
- **`trends/`**: Trend discovery using YAKE keyword extraction, hashtag velocity tracking, EWMA trend scoring, topic clustering, and Z-score/IsolationForest anomaly spike detection.
- **`network/`**: Directed graph construction from interactions, PageRank & Betweenness influence calculation, Louvain community detection, and Independent Cascade Model (ICM) viral propagation simulation.

---

## 🧪 Testing

Run the comprehensive pytest suite:
```bash
pytest tests/ -v
```

Run system health diagnostics:
```bash
python tools/health_checker.py
```

---

## 📡 Key API Endpoints

| Category | Endpoint | Description |
|---|---|---|
| **System** | `GET /health` | System and DB connectivity status |
| **Ingestion** | `POST /api/v1/ingestion/collect` | Queue data collection for a platform |
| **Ingestion** | `GET /api/v1/ingestion/stats` | Ingestion statistics per platform |
| **Sentiment** | `POST /api/v1/sentiment/analyze` | Run real-time sentiment analysis on text |
| **Sentiment** | `GET /api/v1/sentiment/summary` | Sentiment summary breakdown |
| **Demographics** | `GET /api/v1/demographics/audience` | Audience demographic distribution |
| **Demographics** | `GET /api/v1/demographics/distribution` | Distribution filtered by age, gender, or location |
| **Trends** | `POST /api/v1/trends/detect` | Run trend detection on collected posts |
| **Trends** | `GET /api/v1/trends/current` | Get top trending topics |
| **Trends** | `GET /api/v1/trends/anomalies` | Detected viral spikes and anomalies |
| **Network** | `GET /api/v1/network/graph` | D3/Sigma.js formatted graph nodes and edges |
| **Network** | `GET /api/v1/network/influencers` | Top PageRank / composite influencers |
| **Network** | `GET /api/v1/network/communities` | Discovered community clusters |
