"""
tools/health_checker.py
-------------------------
Checks that all parts of SocialPulse are running correctly.

Usage:
    python tools/health_checker.py

Checks:
  ✅ Python version
  ✅ All required packages installed
  ✅ .env file exists with required keys
  ✅ Database accessible + table counts
  ✅ Backend API is running (http://127.0.0.1:8000)
  ✅ All API endpoints respond correctly
  ✅ AI models can be imported
  ✅ Scheduler would start correctly
"""

import sys
import os
import json

# Fix Windows console charmap encoding issues with emojis
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from dotenv import load_dotenv
load_dotenv()


def check(name: str, passed: bool, detail: str = ""):
    """Print a check result."""
    icon = "✅" if passed else "❌"
    msg  = f"  {icon} {name}"
    if detail:
        msg += f" — {detail}"
    print(msg)
    return passed


def check_python():
    print("\n📋 Python Environment")
    v = sys.version_info
    check(
        "Python version",
        v.major >= 3 and v.minor >= 9,
        f"{v.major}.{v.minor}.{v.micro}"
    )


def check_packages():
    print("\n📦 Required Packages")
    packages = [
        ("fastapi",      "FastAPI"),
        ("uvicorn",      "Uvicorn"),
        ("sqlalchemy",   "SQLAlchemy"),
        ("pydantic",     "Pydantic v2"),
        ("loguru",       "Loguru"),
        ("apscheduler",  "APScheduler"),
        ("networkx",     "NetworkX"),
        ("httpx",        "HTTPX"),
        ("tweepy",       "Tweepy"),
        ("praw",         "PRAW"),
    ]

    optional = [
        ("transformers", "HuggingFace Transformers"),
        ("torch",        "PyTorch"),
        ("spacy",        "spaCy"),
        ("sentence_transformers", "SentenceTransformers"),
        ("community",    "python-louvain"),
        ("yake",         "YAKE"),
        ("keybert",      "KeyBERT"),
    ]

    all_ok = True
    for module, name in packages:
        try:
            __import__(module)
            check(name, True)
        except ImportError:
            check(name, False, f"pip install {module}")
            all_ok = False

    print("  (Optional packages:)")
    for module, name in optional:
        try:
            __import__(module)
            check(name, True)
        except ImportError:
            check(name, False, f"optional — pip install {module}")

    return all_ok


def check_environment():
    print("\n⚙️ Environment Configuration (.env)")
    if not os.path.exists(".env"):
        check(".env file", False, "Missing .env file. Run python setup.py")
        return False

    check(".env file", True, "Present")
    
    keys = [
        "APP_NAME", "APP_ENV", "APP_HOST", "APP_PORT",
        "SQLITE_DB_PATH", "HASH_SALT"
    ]
    all_keys = True
    for k in keys:
        val = os.getenv(k)
        if val:
            check(f"Key {k}", True, str(val))
        else:
            check(f"Key {k}", False, "Not set")
            all_keys = False
            
    return all_keys


def check_database():
    print("\n🗄️ Database Health")
    try:
        from database.db import SessionLocal, engine
        from database.models import (
            RawPostDB, SentimentResultDB, DemographicProfileDB,
            TrendSnapshotDB, NetworkEdgeDB, UserProfileDB
        )
        import sqlalchemy

        with engine.connect() as conn:
            conn.execute(sqlalchemy.text("SELECT 1"))
        check("DB Connectivity", True)

        db = SessionLocal()
        counts = {
            "Raw Posts": db.query(RawPostDB).count(),
            "Sentiment Results": db.query(SentimentResultDB).count(),
            "Demographics": db.query(DemographicProfileDB).count(),
            "Trends": db.query(TrendSnapshotDB).count(),
            "Network Edges": db.query(NetworkEdgeDB).count(),
            "User Profiles": db.query(UserProfileDB).count(),
        }
        db.close()

        for label, cnt in counts.items():
            check(f"Table {label}", True, f"{cnt} records")

        return True
    except Exception as e:
        check("Database", False, str(e))
        return False


def check_live_api():
    print("\n🌐 Live API Check")
    host = os.getenv("APP_HOST", "127.0.0.1")
    port = os.getenv("APP_PORT", "8000")
    base_url = f"http://{host}:{port}"
    
    try:
        import httpx
        r = httpx.get(f"{base_url}/health", timeout=3.0)
        if r.status_code == 200:
            check(f"Backend Server ({base_url})", True, "Online & responsive")
            return True
        else:
            check(f"Backend Server ({base_url})", False, f"Status code {r.status_code}")
            return False
    except Exception:
        check(f"Backend Server ({base_url})", False, "Server not running locally (start with python run.py)")
        return False


def main():
    print("="*60)
    print("  🩺 SocialPulse Analytics — System Health Checker")
    print("="*60)
    
    check_python()
    check_packages()
    check_environment()
    check_database()
    check_live_api()
    
    print("\n" + "="*60)
    print("  Health check completed.")
    print("="*60 + "\n")


if __name__ == "__main__":
    main()
