"""
setup.py
---------
One-command setup script for SocialPulse Analytics.

Run this ONCE to set up the entire project:
    python setup.py

What it does:
  1. Creates the SQLite database and all tables
  2. Creates the logs/ directory
  3. Creates model_cache/ directory
  4. Verifies all required packages are installed
  5. Prints a quick-start guide
"""

import os
import sys
import subprocess
from pathlib import Path

# Fix Windows console charmap encoding issues with emojis
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def check_package(package_name: str, import_name: str = None) -> bool:
    """
    Checks if a Python package is installed.
    Returns True if available, False if not.
    """
    import_name = import_name or package_name
    try:
        __import__(import_name)
        return True
    except ImportError:
        return False


def create_directories():
    """Creates all required directories."""
    dirs = [
        "logs",
        "model_cache",
        "tests",
    ]
    for d in dirs:
        Path(d).mkdir(exist_ok=True)
        print(f"  ✅ Directory: ./{d}/")


def setup_database():
    """Creates SQLite database and all tables."""
    try:
        from dotenv import load_dotenv
        load_dotenv()

        from database.db import create_all_tables
        create_all_tables()
        print("  ✅ SQLite database created: ./socialpulse.db")
    except Exception as e:
        print(f"  ❌ Database setup failed: {e}")
        print("     Make sure you've run: pip install -r requirements.txt")


def check_packages():
    """Checks all required packages."""
    packages = [
        ("fastapi",              "fastapi"),
        ("uvicorn",              "uvicorn"),
        ("sqlalchemy",           "sqlalchemy"),
        ("pydantic",             "pydantic"),
        ("loguru",               "loguru"),
        ("httpx",                "httpx"),
        ("tweepy",               "tweepy"),
        ("praw",                 "praw"),
        ("transformers",         "transformers"),
        ("torch",                "torch"),
        ("sentence_transformers","sentence_transformers"),
        ("spacy",                "spacy"),
        ("langdetect",           "langdetect"),
        ("networkx",             "networkx"),
        ("community",            "community"),
        ("sklearn",              "sklearn"),
        ("yake",                 "yake"),
        ("apscheduler",          "apscheduler"),
        ("emoji",                "emoji"),
    ]

    print("\n  Checking required packages:")
    missing = []
    for package_name, import_name in packages:
        if check_package(package_name, import_name):
            print(f"    ✅ {package_name}")
        else:
            print(f"    ❌ {package_name} — NOT INSTALLED")
            missing.append(package_name)

    return missing


def check_spacy_model():
    """Checks if spaCy English model is downloaded."""
    try:
        import spacy
        spacy.load("en_core_web_sm")
        print("  ✅ spaCy model: en_core_web_sm")
        return True
    except (OSError, ImportError, ModuleNotFoundError):
        print("  ⚠️  spaCy model NOT installed / downloaded (optional)")
        return False


def check_env_file():
    """Checks if .env file exists with required keys."""
    env_path = Path(".env")
    if not env_path.exists():
        print("  ❌ .env file not found!")
        print("     Copy .env.example to .env and fill in your API keys")
        return False

    with open(env_path) as f:
        content = f.read()

    required_keys = [
        "HASH_SALT",
        "SQLITE_DB_PATH",
        "APP_HOST",
        "APP_PORT",
    ]

    all_ok = True
    for key in required_keys:
        if key in content:
            print(f"  ✅ .env: {key} is set")
        else:
            print(f"  ⚠️  .env: {key} is missing")
            all_ok = False

    api_keys = [
        "TWITTER_BEARER_TOKEN",
        "FACEBOOK_ACCESS_TOKEN",
        "INSTAGRAM_ACCESS_TOKEN",
        "YOUTUBE_API_KEY",
        "TELEGRAM_API_ID",
        "REDDIT_CLIENT_ID",
    ]

    print("\n  API Keys (optional but needed for data collection):")
    for key in api_keys:
        if f"{key}=REPLACE" in content or key not in content:
            print(f"  ⚠️  {key}: Not configured yet")
        else:
            print(f"  ✅ {key}: Configured")

    return all_ok


def print_quickstart():
    """Prints quick-start guide."""
    print("""
╔══════════════════════════════════════════════════════════════╗
║           🚀 SOCIALPULSE QUICK-START GUIDE                  ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║  1. START BACKEND:                                           ║
║     python run.py                                            ║
║     → Opens at: http://127.0.0.1:8000                       ║
║     → API Docs: http://127.0.0.1:8000/docs                  ║
║                                                              ║
║  2. START FRONTEND (separate terminal):                      ║
║     cd socialpulse-frontend                                  ║
║     npm run dev                                              ║
║     → Opens at: http://localhost:5173                        ║
║                                                              ║
║  3. COLLECT DATA:                                            ║
║     POST /api/v1/ingestion/collect                           ║
║     Body: {"platform":"reddit","query":"AI","max_results":50}║
║                                                              ║
║  4. ANALYZE DATA:                                            ║
║     POST /api/v1/sentiment/analyze-posts                     ║
║     POST /api/v1/demographics/profile-posts                  ║
║     POST /api/v1/trends/detect                               ║
║     POST /api/v1/network/analyze                             ║
║                                                              ║
║  5. VIEW RESULTS:                                            ║
║     GET /api/v1/sentiment/summary                            ║
║     GET /api/v1/demographics/audience                        ║
║     GET /api/v1/trends/current                               ║
║     GET /api/v1/network/influencers                          ║
║                                                              ║
╠══════════════════════════════════════════════════════════════╣
║  FULL DOCS: http://127.0.0.1:8000/docs                       ║
╚══════════════════════════════════════════════════════════════╝
    """)


if __name__ == "__main__":
    print("\n" + "="*60)
    print("  🔧 SocialPulse Analytics — Setup")
    print("="*60)

    # Step 1: Create directories
    print("\n📁 Creating directories...")
    create_directories()

    # Step 2: Check .env
    print("\n📋 Checking .env file...")
    check_env_file()

    # Step 3: Check packages
    missing = check_packages()

    # Step 4: Check spaCy model
    print("\n🧠 Checking AI models...")
    spacy_ok = check_spacy_model()

    # Step 5: Setup database
    print("\n🗄️  Setting up database...")
    setup_database()

    # Step 6: Print warnings
    print("\n" + "="*60)

    if missing:
        print(f"\n⚠️  Missing packages: {', '.join(missing)}")
        print("   Run: pip install -r requirements.txt")

    if not spacy_ok:
        print("\n⚠️  Download spaCy model:")
        print("   Run: python -m spacy download en_core_web_sm")

    print("\n✅ Setup complete!")
    print_quickstart()
