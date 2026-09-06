<div align="center">

```ascii
 ███████╗ ██████╗  ██████╗██╗ █████╗ ██╗     ██████╗ ██╗   ██╗██╗     ███████╗
 ██╔════╝██╔═══██╗██╔════╝██║██╔══██╗██║     ██╔══██╗██║   ██║██║     ██╔════╝
 ███████╗██║   ██║██║     ██║███████║██║     ██████╔╝██║   ██║██║     ███████╗
 ╚════██║██║   ██║██║     ██║██╔══██║██║     ██╔═══╝ ██║   ██║██║     ╚════██║
 ███████║╚██████╔╝╚██████╗██║██║  ██║███████╗██║     ╚██████╔╝███████╗███████║
 ╚══════╝ ╚═════╝  ╚═════╝╚═╝╚═╝  ╚═╝╚══════╝╚═╝      ╚═════╝ ╚══════╝╚══════╝
```

### `[ PROJECT CODENAME: SOCIALPULSE // OMNI-SURVEILLANCE ENGINE ]`
#### **AUTONOMOUS MULTI-VECTOR OSINT & PSYCHOMETRIC WARFARE PLATFORM**

> *"Nothing remains hidden. No whisper goes unheard. No network survives untracked."*

<br/>

[![Classification](https://img.shields.io/badge/CLEARANCE-TOP%20SECRET%20%2F%2F%20SCI-red?style=for-the-badge&logo=target)](https://github.com)
[![Status](https://img.shields.io/badge/THREAT%20LEVEL-DEFCON%201-critical?style=for-the-badge&logo=shield)](https://github.com)
[![Tests](https://img.shields.io/badge/COMBAT%20TESTS-133%2F133%20PASSING-00ff66?style=for-the-badge&logo=checkmarx)](https://github.com)
[![Zero Broker Architecture](https://img.shields.io/badge/ARCHITECTURE-ZERO%20BROKER%20%7C%20LETHAL%20SPEED-black?style=for-the-badge&logo=lightning)](https://github.com)
[![Python](https://img.shields.io/badge/ENGINE-PYTHON%203.11%2B%20ASYNC-blueviolet?style=for-the-badge&logo=python)](https://github.com)

<br/>

[⚔️ CAPABILITIES](#-threat-capabilities--tactical-modules) • 
[⚡ FAST LAUNCH](#-strike-readiness--deployment-protocol) • 
[🎯 API MATRIX](#-command--control-api-grid) • 
[🔬 DIAGNOSTICS](#-combat-testing--verification) • 
[🛡️ SECURITY PROTOCOL](#-cryptographic-containment)

---

</div>

<br/>

## ⚠️ SYSTEM CLASSIFICATION NOTICE

> **WARNING**: SocialPulse is an industrial-grade intelligence, sentiment extraction, and social network penetration engine designed for real-time information dominance. Built from the ground up to bypass bloated message brokers—**zero Docker, zero Redis, zero Celery, zero Kafka**—engineered with pure, unadulterated asynchronous Python and high-throughput vector processing.

---

## 💀 THREAT CAPABILITIES // TACTICAL MODULES

<div align="center">

```mermaid
flowchart TB
    subgraph INGESTION["01. MULTI-VECTOR RECONNAISSANCE"]
        TW[Twitter/X Stream] --> NORM[PII Salted Hash & Normalizer]
        TG[Telegram Deep Channels] --> NORM
        RD[Reddit Sub-Infiltration] --> NORM
        YT[YouTube Signal Sweeper] --> NORM
    end

    NORM --> DB[(High-Throughput SQLite / Supabase Engine)]

    subgraph ANALYSIS["02. PSYCHOMETRIC & GRAPH STRIKE SUITE"]
        DB --> SNT[Neural Sentiment & Emotion Dissection]
        DB --> DMG[Autonomous Demographic Profiling]
        DB --> TRD[Viral Velocity & Anomaly Radar]
        DB --> NET[Topological Network Domination]
    end

    subgraph C2["03. COMMAND & CONTROL APIS"]
        SNT --> API[/api/v1/sentiment]
        DMG --> API2[/api/v1/demographics]
        TRD --> API3[/api/v1/trends]
        NET --> API4[/api/v1/network]
    end
```

</div>

### 1. 📡 Multi-Vector Ingestion (`ingestion/`)
- **Omni-Platform Probes**: Real-time asynchronous collectors tapping **Twitter/X**, **Telegram channels**, **Reddit subreddits**, and **YouTube video comments**.
- **Cryptographic User Cloaking**: Reversible PII is instantly incinerated using **Salted SHA-256 HMAC** hashes (`user_id_hashed`). Identity cannot be decrypted by unauthorized interception.
- **Smart Adaptive Scheduling**: Lightweight background execution without Celery or Redis queues.

### 2. 🧠 Neural Sentiment & Mindset Warfare (`sentiment/`)
- **Polarity Gauge**: Continuous scalar evaluation from **-1.0 (Extreme Hostility)** to **+1.0 (Absolute Support)** with automated classification.
- **7-Dimensional Emotion Mapping**: Categorizes human emotion into **Anger, Anxiety, Sadness, Excitement, Supportive, Surprise, Neutral**.
- **Sarcasm Interception Engine**: Strips ironic masks and inverted polarity using lexical paradox detection.
- **Ideological Stance Detection**: Measures alignment on critical keywords to identify polarization and echo chambers.

### 3. 👁️ Autonomous Demographic Reconnaissance (`demographics/`)
- **Entity & Bio Deconstruction**: spaCy NLP pipelines parsing occupation signals, subcultures, languages, and behavioral markers.
- **Deep Generational Classifier**: Rule-based age-band inference (`<18`, `18-24`, `25-34`, `35-44`, `45+`).
- **Target Geo-Resolution**: Global gazetteer with Arabic & English location normalization and high-speed in-memory resolution cache.
- **Interest Taxonomy Clustering**: Groups isolated targets into high-cohesion behavioral clusters.

### 4. 🔥 Viral Trajectory & Anomaly Interception (`trends/`)
- **YAKE & N-Gram Extraction**: Autonomous keyword discovery without static keyword lists.
- **EWMA Velocity Tracking**: Exponentially Weighted Moving Average (`α=0.3`) calculating acceleration and momentum.
- **Anomaly Detection Radar**: Statistical **Z-Score** and **Isolation Forest** algorithms triggering immediate alerts on artificial astroturfing or viral contagion spikes.

### 5. 🕸️ Network Domination & Infection Simulation (`network/`)
- **Directed Graph Topologies**: Real-time graph construction from mentions, retweets, and interactions using NetworkX.
- **Key Opinion Leader (KOL) Extraction**: High-precision **PageRank** and **Betweenness Centrality** isolating informational bottlenecks and puppet masters.
- **Louvain Modularity Partitioning**: Exposes hidden factions and underground digital insurgencies.
- **Independent Cascade Model (ICM)**: Simulates viral idea dissemination and info-hazard propagation with Monte Carlo simulations.

---

## ⚡ STRIKE READINESS // DEPLOYMENT PROTOCOL

### Phase 1: Infiltration & Environment Setup

```bash
# 1. Clone the classified repository
git clone https://github.com/dashrishikesh868-ai/SIH-BACKEND.git
cd SIH-BACKEND/socialpulse-backend

# 2. Arm dependencies
pip install -r requirements.txt

# 3. Download the linguistic model
python -m spacy download en_core_web_sm

# 4. Initialize the operations hub (zero-config local SQLite)
python setup.py
```

### Phase 2: Configuration Vector (`.env`)

Configure your secret targeting parameters in `.env`:

```env
# ── Core Intelligence Grid ──────────────────────────────────
APP_NAME=SocialPulse Analytics
APP_ENV=development
APP_HOST=127.0.0.1
APP_PORT=8000
DEBUG=True

# ── Cryptographic Shield ────────────────────────────────────
SQLITE_DB_PATH=./socialpulse.db
HASH_SALT=TOP_SECRET_CRYPTOGRAPHIC_SALT_REPLACE_ME

# ── External Surveillance Feeds (Optional) ──────────────────
TWITTER_BEARER_TOKEN=your_token
TELEGRAM_BOT_TOKEN=your_token
REDDIT_CLIENT_ID=your_id
REDDIT_CLIENT_SECRET=your_secret
YOUTUBE_API_KEY=your_key
```

### Phase 3: Synthetic Intelligence Pre-Seeding

Generate hundreds of realistic multi-platform posts, demographic profiles, and interaction graphs for dark simulation:

```bash
python tools/demo_data_generator.py --posts 250
```

### Phase 4: Launching Command Center

```bash
python run.py
```

```
==========================================================
  📊 SocialPulse Analytics API
==========================================================
  🌐 URL:      http://127.0.0.1:8000
  📖 Docs:     http://127.0.0.1:8000/docs
  ❤️  Health:   http://127.0.0.1:8000/health
  ⚙️  Env:      development
  🔄 Reload:   Active
==========================================================
  📥 Ingestion:    /api/v1/ingestion
  💬 Sentiment:    /api/v1/sentiment
  👥 Demographics: /api/v1/demographics
  📈 Trends:       /api/v1/trends
  🕸️  Network:      /api/v1/network
==========================================================
```

- **Operations Dashboard (Swagger API)**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **Pulse Diagnostic**: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

---

## 🎯 COMMAND & CONTROL API GRID

| Vector | Method | Target Endpoint | Intelligence Delivered |
|---|:---:|---|---|
| **System** | `GET` | `/health` | Core system, database, and background scheduler pulse |
| **Ingest** | `POST` | `/api/v1/ingestion/collect` | Execute immediate data harvest on target platform |
| **Ingest** | `GET` | `/api/v1/ingestion/stats` | Reconnaissance payload counts by platform |
| **Psych** | `POST` | `/api/v1/sentiment/analyze` | Real-time polarity, 7 emotions & sarcasm breakdown |
| **Psych** | `GET` | `/api/v1/sentiment/summary` | Global macroscopic sentiment balance |
| **Target** | `POST` | `/api/v1/demographics/profile-user` | Perform psychographic profiling on specific user hash |
| **Target** | `GET` | `/api/v1/demographics/audience` | Macroscopic audience age/gender/geo distributions |
| **Radar** | `POST` | `/api/v1/trends/detect` | Execute EWMA momentum scoring & topic clustering |
| **Radar** | `GET` | `/api/v1/trends/anomalies` | Isolate high-frequency artificial spikes & anomalies |
| **Graph** | `GET` | `/api/v1/network/graph` | Export full node-edge topology (D3 / Sigma.js ready) |
| **Graph** | `GET` | `/api/v1/network/influencers` | Identify the highest-centrality network puppet masters |
| **Contagion** | `POST` | `/api/v1/network/propagate` | Run Independent Cascade Model infection simulation |
| **Supabase** | `GET` | `/api/v1/supabase/status` | Real-time Supabase PostgreSQL and SDK status |
| **Supabase** | `POST` | `/api/v1/supabase/test-connection` | Live DB ping & latency verification |
| **Supabase** | `POST` | `/api/v1/supabase/sync-schema` | Push & verify all 6 tables in Supabase |
| **Supabase** | `GET` | `/api/v1/supabase/tables` | Live record metrics across all analytical tables |

---

## 🔬 COMBAT TESTING & VERIFICATION

Our test matrix achieves 100% mission readiness with zero tolerated exceptions.

```bash
# Execute the full 133-test battle simulation
pytest tests/ -v
```

```
============================= test session starts =============================
platform win32 -- Python 3.13.14, pytest-9.1.1
collected 133 items

tests/test_api.py .........................                             [ 19%]
tests/test_database.py ..                                                [ 20%]
tests/test_demographics.py ..............................                [ 43%]
tests/test_ingestion.py ...............                                  [ 54%]
tests/test_network.py ..................                                 [ 68%]
tests/test_sentiment.py .................                                [ 80%]
tests/test_supabase.py .....                                             [ 84%]
tests/test_trends.py .....................                               [100%]

====================== 133 passed in 0.83s =======================
tests/test_database.py ..                                                [ 21%]
tests/test_demographics.py ..............................                [ 44%]
tests/test_ingestion.py ...............                                  [ 56%]
tests/test_network.py ..................                                 [ 70%]
tests/test_sentiment.py .................                                [ 83%]
tests/test_trends.py .....................                               [100%]

====================== 128 passed in 0.68s =======================
```

Run internal system telemetry check:
```bash
python tools/health_checker.py
```

---

## 🛡️ CRYPTOGRAPHIC CONTAINMENT

- **ZERO RAW IDENTIFIERS**: Usernames, phone numbers, email handles, and phone records are salted and irreversibly hashed before touching the persistence layer.
- **SOVEREIGN DATA RUNTIME**: Operates completely in-memory or in encrypted local SQLite, ensuring no data ever leaks to third-party cloud brokers without explicit clearance.
- **FAILSAFE OPERATION**: Every ML component contains fallback heuristic subroutines—even in isolated, offline, or air-gapped combat zones, SocialPulse refuses to crash.

---

<div align="center">

```ascii
[ SOCIALPULSE INTEL // MISSION ACCOMPLISHED // SYSTEM ARMED ]
```

**[ ⚡ TRANSMISSION TERMINATED ⚡ ]**

</div>
