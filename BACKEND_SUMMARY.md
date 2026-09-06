# 📊 Nexora / SocialPulse Backend — Architectural & Technical Summary

> **An Enterprise-Grade, AI-Powered Social Media Intelligence, Ingestion & Analytics Backend**  
> Built for the Smart India Hackathon (SIH) & High-Throughput OSINT / Social Intelligence Platforms.

---

## 🌐 1. Live Deployment & Quick Links

| Service / Interface | URL / Reference |
| :--- | :--- |
| **Cloud Host** | Render (`oregon` region) |
| **Live API Base URL** | [https://nexora-e196.onrender.com](https://nexora-e196.onrender.com) |
| **Interactive Swagger UI** | [https://nexora-e196.onrender.com/docs](https://nexora-e196.onrender.com/docs) |
| **ReDoc Documentation** | [https://nexora-e196.onrender.com/redoc](https://nexora-e196.onrender.com/redoc) |
| **OpenAPI Schema (JSON)** | [https://nexora-e196.onrender.com/openapi.json](https://nexora-e196.onrender.com/openapi.json) |
| **Health Check Endpoint** | [https://nexora-e196.onrender.com/health](https://nexora-e196.onrender.com/health) |
| **Supabase Status Endpoint** | [https://nexora-e196.onrender.com/api/v1/supabase/status](https://nexora-e196.onrender.com/api/v1/supabase/status) |
| **GitHub Repository** | [dashrishikesh868-ai/SIH-BACKEND](https://github.com/dashrishikesh868-ai/SIH-BACKEND.git) |

---

## 🏗️ 2. High-Level Architecture Overview

The backend is organized into decoupled, modular micro-layers following Clean Architecture principles:

```mermaid
flowchart TD
    subgraph Data_Sources ["🌐 Multi-Platform Ingestion"]
        TW["Twitter / X API (v1.1 + v2)"]
        TG["Telegram (Telethon)"]
        RD["Reddit (PRAW)"]
        YT["YouTube Data v3"]
    end

    subgraph Core_Ingestion ["📥 Ingestion & Normalization Layer"]
        NORM["Normalizer & Privacy Hasher\n(SHA-256 with Salt)"]
        SCHED["APScheduler & BackgroundTasks"]
    end

    subgraph Storage_Layer ["💾 Dual-Tier Database Layer"]
        SUPA[("Remote: Supabase Cloud PostgreSQL\n(Direct + Realtime SDK)")]
        SQLITE[("Fallback: Local SQLite\n(socialpulse.db)")]
    end

    subgraph AI_Engines ["🧠 Analytical & ML Pipelines"]
        SENT["💬 Sentiment Engine\n- Polarity (-1.0 to +1.0)\n- Emotion (Joy, Anger, etc.)\n- Sarcasm Detection\n- Stance Classification"]
        DEMO["👥 Demographics Engine\n- Age Inference (Regex + Lexical)\n- Gender Inference\n- Location Resolver (76 Global Hubs)\n- Interest Clusterer (K-Means/TF-IDF)"]
        TRND["📈 Trends Engine\n- Velocity & Volume Scorer\n- Spike Anomaly Detector\n- Topic Modeler"]
        NETW["🕸️ Network & Influence Engine\n- Centrality (Betweenness/PageRank)\n- Louvain Community Detection\n- ICM Influence Simulation"]
    end

    subgraph Gateway ["⚡ FastAPI Gateway"]
        ROUTERS["REST API Routers\n/ingestion | /sentiment | /demographics\n/trends | /network | /supabase"]
    end

    Data_Sources --> NORM
    NORM --> SCHED
    SCHED --> Storage_Layer
    Storage_Layer --> AI_Engines
    AI_Engines --> ROUTERS
    ROUTERS --> CLIENTS["📱 Web App & Analytics Dashboard"]
```

---

## 🧩 3. Directory & Package Structure

```
socialpulse-backend/
├── gateway/                        # REST API Layer (FastAPI)
│   ├── main.py                     # App lifespan, CORS, middleware, root routing
│   └── routers/
│       ├── ingestion_router.py     # Endpoints for scraping & platform queries
│       ├── sentiment_router.py     # Sentiment, emotion & sarcasm endpoints
│       ├── demographics_router.py  # User profile & persona clustering endpoints
│       ├── trends_router.py        # Spikes, velocity & anomaly alerts
│       ├── network_router.py       # Graph structures, communities & propagation
│       └── supabase_router.py      # Cloud database status & direct sync
│
├── ingestion/                      # Data Ingestion & Harvesting
│   ├── normalizer.py               # Standardizes raw payloads into RawPost schema
│   ├── scheduler.py                # Periodic automated background collection
│   └── connectors/
│       ├── twitter_connector.py    # Twitter v1.1 + v2 client with 403 graceful fallback
│       ├── telegram_connector.py   # Telethon async Telegram channel scraper
│       ├── reddit_connector.py     # PRAW Reddit subreddit & comment scraper
│       └── youtube_connector.py    # Google API Client for YouTube comments/transcripts
│
├── database/                       # Database Abstraction Layer
│   ├── db.py                       # SQLAlchemy engine, session maker & connection routing
│   ├── models.py                   # 10 DB Models (posts, profiles, sentiments, trends, edges)
│   └── supabase_client.py          # Native Supabase Python SDK client manager
│
├── sentiment/                      # Sentiment & Affective Computing
│   ├── pipeline.py                 # Multi-task sentiment analysis orchestrator
│   ├── preprocessor.py             # Slang normalization, emoji parsing, punctuation strip
│   └── models/
│       ├── polarity_model.py       # Rule/VADER + Transformer polarity scorer
│       ├── emotion_model.py        # 6-class emotion classifier (Joy, Anger, Fear, etc.)
│       ├── sarcasm_model.py        # Sarcasm / irony detector
│       └── stance_model.py         # Favor / Against / Neutral stance classifier
│
├── demographics/                   # Audience & Demographic Inference
│   ├── pipeline.py                 # Demographic orchestrator
│   ├── bio_parser.py               # Bio tokenization & entity extractor
│   └── models/
│       ├── age_inferencer.py       # Heuristic & lexical age bracket predictor
│       ├── gender_inferencer.py    # Name & pronoun gender probability estimator
│       ├── location_resolver.py    # Geographic dictionary mapping (76 global hubs)
│       └── interest_clusterer.py   # TF-IDF + K-Means topic interest segmentation
│
├── trends/                         # Trend & Anomaly Detection
│   ├── pipeline.py                 # Pipeline for real-time topic surge identification
│   ├── keyword_extractor.py        # YAKE + hashtag statistical extraction
│   ├── trend_scorer.py             # Velocity, acceleration, and engagement weighting
│   ├── topic_modeler.py            # Predefined & semantic topic modeling
│   └── anomaly_detector.py         # Z-Score & moving average spike detection
│
├── network/                        # Social Graph Analysis
│   ├── pipeline.py                 # Graph building & community analytics pipeline
│   ├── graph_builder.py            # Direct/Retweet/Mention graph construction (NetworkX)
│   ├── centrality.py               # Degree, Betweenness, Closeness & PageRank algorithms
│   ├── community_detector.py       # Louvain modularity community partitioning
│   └── influence_propagation.py    # Independent Cascade Model (ICM) spread simulation
│
├── shared/                         # Core Cross-Cutting Concerns
│   ├── schemas.py                  # Pydantic v2 validation models & DTOs
│   ├── constants.py                # Application-wide constants & enums
│   ├── security.py                 # SHA-256 salted anonymization for user privacy
│   └── logger.py                   # Loguru logging configuration
│
├── tests/                          # Complete Test Suite (133 Tests)
│   ├── test_api.py                 # End-to-end API integration tests
│   ├── test_database.py            # Database CRUD and model tests
│   ├── test_demographics.py        # Bio parsing & inference tests
│   ├── test_ingestion.py           # Ingestion connectors & normalization tests
│   ├── test_network.py             # Graph & community detection tests
│   ├── test_sentiment.py           # Sentiment & emotion model tests
│   ├── test_supabase.py            # Supabase cloud connectivity tests
│   └── test_trends.py              # Trend scoring & anomaly tests
│
├── .env.example                    # Environment variable template
├── .gitignore                      # Enforces credential and cache protection
├── .python-version                 # Pins Python 3.11.9 for cloud containers
├── render.yaml                     # Infrastructure-as-code declaration for Render
├── requirements.txt                # Production-pinned dependency list
├── run.py                          # Local CLI execution wrapper
└── setup.py                        # Automated database setup & synthetic data seeder
```

---

## 💾 4. Database Architecture & Schema

The backend supports automatic dual-mode database switching:
1. **Cloud Production (Active)**: **Supabase PostgreSQL** via connection pooling and the Supabase Python SDK.
2. **Local Development (Fallback)**: Zero-configuration **SQLite** (`socialpulse.db`).

### Core Database Tables:
| Table Name | Description | Key Attributes |
| :--- | :--- | :--- |
| `raw_posts` | Canonical social posts ingested from all platforms | `record_id`, `platform`, `post_id`, `user_id_hashed`, `content`, `likes`, `shares`, `collected_at` |
| `user_profiles` | Aggregated user metadata and demographic profiles | `user_id_hashed`, `platform`, `bio`, `follower_count`, `post_count`, `location_raw` |
| `demographic_inferences` | Inferred user demographics (never PII) | `user_id_hashed`, `age_bracket`, `age_confidence`, `gender`, `inferred_country`, `inferred_city` |
| `user_interests` | Clustered interest categories per user | `user_id_hashed`, `interest_category`, `weight` |
| `sentiment_results` | Polarity, emotion, and sarcasm analysis per post | `post_id`, `polarity_score`, `polarity_label`, `dominant_emotion`, `sarcasm_detected`, `stance` |
| `trend_keywords` | Extracted keywords and hashtags with velocity | `keyword`, `platform`, `mention_count`, `velocity_score`, `is_trending` |
| `trend_snapshots` | Periodic historical trend volume snapshots | `timestamp`, `platform`, `top_keywords_json`, `total_volume` |
| `trend_anomalies` | Detected velocity/volume spikes and anomalies | `keyword`, `z_score`, `baseline_mean`, `spike_detected_at` |
| `network_edges` | Interaction graph edges (retweets, mentions, replies) | `source_user_hashed`, `target_user_hashed`, `interaction_type`, `weight` |
| `network_metrics` | Computed graph centrality and community metadata | `user_id_hashed`, `degree_centrality`, `pagerank`, `betweenness`, `community_id` |

---

## 🧠 5. AI, NLP & Analytical Pipelines

### A. Sentiment & Emotion Analysis (`/api/v1/sentiment`)
- **Polarity**: Calculates compound polarity scores normalized between `-1.0` (extremely negative) and `+1.0` (extremely positive).
- **Emotion Recognition**: Classifies text into 6 core emotional dimensions: *Joy, Anger, Fear, Sadness, Surprise, and Love*.
- **Sarcasm Detection**: Flags linguistic markers where positive lexicon contradicts negative syntactic sentiment.
- **Stance Detection**: Determines whether a post is *In Favor*, *Against*, or *Neutral* towards specific entities or topics.

### B. Demographic Inference (`/api/v1/demographics`)
- **Privacy First**: Raw usernames and IDs are **never** stored. All identifiers are hashed using **SHA-256 with a secret application salt**.
- **Age Inference**: Classifies accounts into demographic cohorts (`<18`, `18-24`, `25-34`, `35-49`, `50+`).
- **Gender Inference**: Rule-based pronoun and honorific detection with confidence calibration.
- **Geographic Resolution**: Resolves ambiguous locations (e.g., "NYC", "London", "Bengaluru") to ISO countries and major hubs.
- **Interest Segmentation**: Clusters accounts by topics (Technology, Politics, Gaming, Finance, Entertainment, etc.).

### C. Trend & Anomaly Detection (`/api/v1/trends`)
- **Keyword Extraction**: Fast multi-lingual extraction of unigrams, bigrams, and hashtags using YAKE and regex extractors.
- **Velocity Scoring**: Measures the rate of change ($d(\text{mentions})/dt$) across sliding time windows.
- **Z-Score Anomaly Alerts**: Flags anomalous surges exceeding 3 standard deviations above baseline volume.

### D. Social Graph & Network Analysis (`/api/v1/network`)
- **Interaction Graph**: Builds directed, weighted networks connecting interacting users.
- **Centrality & Influence**: Computes PageRank and Betweenness Centrality to pinpoint key opinion leaders (KOLs) and information brokers.
- **Community Detection**: Partitions the graph into distinct sub-communities using the **Louvain Modularity Algorithm**.
- **Information Propagation**: Simulates message cascades using the **Independent Cascade Model (ICM)**.

---

## 🔌 6. API Route Inventory

### Ingestion (`/api/v1/ingestion`)
- `POST /collect`: Asynchronously start collection on a given platform and query.
- `POST /collect/all`: Trigger multi-platform concurrent data harvesting.
- `GET /recent`: Retrieve recently harvested posts with optional platform filter.
- `GET /stats`: Aggregated database statistics and platform post counts.
- `GET /connectors/twitter/test`: Live test Twitter API keys and verify account connection.

### Sentiment Analysis (`/api/v1/sentiment`)
- `POST /analyze/text`: Direct real-time analysis of raw input text.
- `POST /analyze/post/{post_id}`: Analyze a stored post by ID and persist results.
- `POST /analyze/batch`: High-throughput batch sentiment analysis.
- `GET /distribution`: Overview of positive, negative, and neutral sentiment ratios.
- `GET /emotions`: Emotion breakdown across social discourse.

### Demographics (`/api/v1/demographics`)
- `POST /infer/user`: Infer demographics for a single user profile.
- `GET /user/{user_id_hashed}`: Retrieve stored demographic inference.
- `GET /aggregate`: Global demographic distribution (age groups, genders, top countries).
- `GET /interests`: Distribution of audience interests.

### Trends (`/api/v1/trends`)
- `POST /detect`: Trigger on-demand keyword trend computation.
- `GET /current`: Current top trending topics and velocity rankings.
- `GET /anomalies`: Active volume spikes and anomaly notifications.
- `GET /topics`: Semantic topic clustering results.

### Network Analysis (`/api/v1/network`)
- `POST /build`: Construct the social graph from interaction history.
- `GET /graph`: Return nodes and edges for D3.js or Cytoscape visualization.
- `GET /communities`: Detected community clusters and modularity scores.
- `GET /top-connectors`: Top influential accounts ranked by PageRank.
- `POST /simulate-spread`: Simulate viral contagion and influence propagation.

### Supabase Management (`/api/v1/supabase`)
- `GET /status`: Live health and table count verification of the Supabase PostgreSQL database.
- `POST /seed`: Seed cloud database with 50+ posts, profiles, and network edges.

---

## 🔒 7. Security, Privacy & Compliance

1. **User Anonymization**: All public social handles are hashed with `HASH_SALT` via SHA-256 before insertion.
2. **Credential Safety**: Secrets are excluded from version control via `.gitignore`.
3. **CORS Configuration**: Configured with permissive development middleware, ready for domain whitelisting in production.
4. **Cloud Database Security**: Cloud traffic to Supabase is strictly forced over SSL (`sslmode=require`).

---

## 🧪 8. Test Suite Verification

The backend includes a comprehensive, automated test suite:
```bash
pytest tests/
```
**Results:** `133 passed in 15.97s` (100% test passing rate across all modules).
