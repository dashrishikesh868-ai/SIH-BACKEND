# SocialPulse Analytics — Backend API

> **AI-Driven Cross-Platform Social Media Analytics Engine**  
> Local prototype (No Docker, No Celery, No Kafka, No Redis). Designed with FastAPI, SQLite / SQLAlchemy, HuggingFace Transformers, NetworkX, and BERTopic.

---

## 🚀 Key Features

- **📥 Multi-Platform Ingestion:** Connectors for Twitter/X (Tweepy), Telegram (Telethon), Reddit (PRAW), and YouTube (Google API) with privacy-preserving SHA-256 salted hashing.
- **💬 Multi-Task Sentiment Analysis:** Emotion detection, polarity classification (-1.0 to +1.0), sarcasm detection, and stance modeling with rule-based fallback.
- **👥 Demographic Profiling:** Bio parsing with spaCy, age group estimation, gender inference, rule-based country detection, and unsupervised interest clustering.
- **📈 Real-Time Trend & Topic Detection:** Multi-window rolling frequency trackers (1h, 6h, 24h), BERTopic topic discovery, EWMA trend scoring, and z-score anomaly detection.
- **🕸️ Network & Link Analysis:** Directed interaction graph construction, PageRank, betweenness, Louvain community detection, and Independent Cascade Model (ICM) simulation.

---

## 🛠️ Quick Start

### 1. Automated Setup
Run the single setup script to install dependencies, verify your environment, and initialize the SQLite database:
```bash
python setup.py
```

### 2. Configure Environment (.env)
Copy `.env.example` to `.env` if not already created, and configure your API keys (optional for demo data):
```ini
APP_NAME=SocialPulse Analytics
APP_ENV=development
APP_HOST=127.0.0.1
APP_PORT=8000
SQLITE_DB_PATH=./socialpulse.db
HASH_SALT=your_secure_salt_here
```

### 3. Generate Mock Demo Data (Instant Testing)
Populate your database with realistic mock data across all 4 platforms and analytics modules:
```bash
python tools/demo_data_generator.py --posts 300
```

### 4. Run the Server
Launch the FastAPI development server:
```bash
python run.py
```
Open your browser at:
- **Interactive Swagger Docs:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **ReDoc Documentation:** [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)
- **Health Check:** [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

---

## 🧪 Testing & Diagnostics

### System Health Diagnostic
Run the built-in system health checker:
```bash
python tools/health_checker.py
```

### Run Unit & Integration Tests
```bash
pytest tests/ -v
```

---

## 📡 API Overview

| Module | Prefix | Description |
| :--- | :--- | :--- |
| **Ingestion** | `/api/v1/ingestion` | Fetch from Twitter, Reddit, YouTube, Telegram, or trigger jobs |
| **Sentiment** | `/api/v1/sentiment` | Run polarity, emotion, sarcasm, and stance pipelines |
| **Demographics** | `/api/v1/demographics` | Profile users, inspect age/gender/location distribution |
| **Trends** | `/api/v1/trends` | Discover rising topics, calculate velocity, and detect spikes |
| **Network** | `/api/v1/network` | Graph visualization data, PageRank influencers, and communities |
