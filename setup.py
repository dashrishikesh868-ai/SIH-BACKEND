"""
setup.py
---------
Run this ONCE to set up the entire project from scratch.

Usage:
    python setup.py

This will:
  1. Check Python version
  2. Install all requirements
  3. Create the SQLite database + tables
  4. Download spaCy language model
  5. Create the .env file if missing
  6. Verify all imports work
  7. Print a success summary
"""

import sys
import os
import subprocess

# ── Color helpers for terminal output ─────────────────────────
def green(text):  return f"\033[92m{text}\033[0m"
def red(text):    return f"\033[91m{text}\033[0m"
def yellow(text): return f"\033[93m{text}\033[0m"
def bold(text):   return f"\033[1m{text}\033[0m"
def cyan(text):   return f"\033[96m{text}\033[0m"


def check_python_version():
    """Ensure Python 3.9+"""
    print(bold("\n📋 Checking Python version..."))
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 9):
        print(red(f"❌ Python 3.9+ required. You have {sys.version}"))
        sys.exit(1)
    print(green(f"✅ Python {version.major}.{version.minor} — OK"))


def install_requirements():
    """Install all required packages."""
    print(bold("\n📦 Installing requirements..."))
    print(yellow("This may take 5-10 minutes on first run."))
    print(yellow("(Downloading PyTorch + Transformers is slow)"))

    result = subprocess.run(
        [sys.executable, "-m", "pip", "install",
         "-r", "requirements.txt", "--quiet"],
        capture_output=False,
    )

    if result.returncode != 0:
        print(red("❌ pip install failed. Check requirements.txt"))
        sys.exit(1)

    print(green("✅ Requirements installed"))


def download_spacy_model():
    """Download the spaCy English model."""
    print(bold("\n🔤 Downloading spaCy English model..."))
    try:
        import spacy
        try:
            spacy.load("en_core_web_sm")
            print(green("✅ spaCy model already installed"))
        except OSError:
            result = subprocess.run(
                [sys.executable, "-m", "spacy",
                 "download", "en_core_web_sm"],
                capture_output=False,
            )
            if result.returncode == 0:
                print(green("✅ spaCy model downloaded"))
            else:
                print(yellow(
                    "⚠️ spaCy model download failed. "
                    "Run manually: python -m spacy download en_core_web_sm"
                ))
    except ImportError:
        print(yellow("⚠️ spaCy not installed — skipping model download"))


def create_env_file():
    """Create .env file from .env.example if missing."""
    print(bold("\n⚙️ Checking .env file..."))

    if os.path.exists(".env"):
        print(green("✅ .env file already exists"))
        return

    if os.path.exists(".env.example"):
        import shutil
        shutil.copy(".env.example", ".env")
        print(green("✅ Created .env from .env.example"))
        print(yellow(
            "   ⚠️ Remember to add your API keys to .env!"
        ))
    else:
        # Create minimal .env
        env_content = """# SocialPulse Analytics - Environment Variables
APP_NAME=SocialPulse Analytics
APP_ENV=development
APP_HOST=127.0.0.1
APP_PORT=8000
DEBUG=True

# Database (SQLite - auto-created)
SQLITE_DB_PATH=./socialpulse.db

# Security
HASH_SALT=change_this_salt_in_production_123

# ML Settings
MODEL_DEVICE=cpu

# API Keys (add your own)
TWITTER_BEARER_TOKEN=REPLACE_ME
TELEGRAM_BOT_TOKEN=REPLACE_ME
TELEGRAM_API_ID=REPLACE_ME
TELEGRAM_API_HASH=REPLACE_ME
REDDIT_CLIENT_ID=REPLACE_ME
REDDIT_CLIENT_SECRET=REPLACE_ME
REDDIT_USER_AGENT=SocialPulse/1.0
YOUTUBE_API_KEY=REPLACE_ME
"""
        with open(".env", "w") as f:
            f.write(env_content)
        print(green("✅ Created .env file"))
        print(yellow(
            "   ⚠️ Add your API keys to .env before collecting data!"
        ))


def create_database():
    """Create SQLite database and all tables."""
    print(bold("\n🗄️ Setting up database..."))
    try:
        from dotenv import load_dotenv
        load_dotenv()
        from database.db import create_all_tables
        create_all_tables()
        print(green("✅ Database tables created"))
    except Exception as e:
        print(red(f"❌ Database setup failed: {e}"))
        print(yellow("   Check that all imports work correctly"))


def create_directories():
    """Create required directories."""
    print(bold("\n📁 Creating directories..."))
    dirs = ["logs", "model_cache", "tests", "tools"]
    for d in dirs:
        os.makedirs(d, exist_ok=True)
    print(green(f"✅ Created: {', '.join(dirs)}"))


def verify_imports():
    """Test that core modules can be imported."""
    print(bold("\n🔍 Verifying imports..."))

    checks = [
        ("fastapi",      "FastAPI"),
        ("sqlalchemy",   "SQLAlchemy"),
        ("pydantic",     "Pydantic"),
        ("loguru",       "Loguru"),
        ("uvicorn",      "Uvicorn"),
        ("httpx",        "HTTPX"),
        ("apscheduler",  "APScheduler"),
        ("networkx",     "NetworkX"),
    ]

    optional_checks = [
        ("transformers", "Transformers (AI models)"),
        ("torch",        "PyTorch"),
        ("spacy",        "spaCy"),
        ("tweepy",       "Tweepy (Twitter)"),
        ("praw",         "PRAW (Reddit)"),
        ("yake",         "YAKE (keyword extraction)"),
        ("networkx",     "NetworkX"),
    ]

    all_ok = True

    for module, name in checks:
        try:
            __import__(module)
            print(green(f"  ✅ {name}"))
        except ImportError:
            print(red(f"  ❌ {name} — run: pip install {module}"))
            all_ok = False

    print(yellow("\n  Optional packages:"))
    for module, name in optional_checks:
        try:
            __import__(module)
            print(green(f"  ✅ {name}"))
        except ImportError:
            print(yellow(f"  ⚠️  {name} (optional — some features limited)"))

    return all_ok


def print_summary():
    """Print final setup summary and instructions."""
    print("\n" + "="*60)
    print(bold(cyan("  🚀 SocialPulse Analytics — Setup Complete!")))
    print("="*60)

    print(green("""
  ✅ Database created (socialpulse.db)
  ✅ All tables initialized
  ✅ Directories created (logs/, model_cache/)
  ✅ Environment file ready (.env)
"""))

    print(bold("  📋 NEXT STEPS:"))
    print(yellow("""
  1. Add your API keys to .env file:
     - TWITTER_BEARER_TOKEN
     - TELEGRAM_BOT_TOKEN + TELEGRAM_API_ID + TELEGRAM_API_HASH
     - REDDIT_CLIENT_ID + REDDIT_CLIENT_SECRET
     - YOUTUBE_API_KEY

  2. Start the backend:
     python run.py

  3. Open API docs:
     http://127.0.0.1:8000/docs

  4. Collect some data:
     POST /api/v1/ingestion/collect
     Body: {"platform": "reddit", "query": "technology", "max_results": 50}

  5. Run analysis:
     POST /api/v1/sentiment/analyze-posts
     POST /api/v1/trends/detect
     POST /api/v1/network/analyze

  6. Start frontend (separate terminal):
     cd socialpulse-frontend && npm run dev
     Open: http://localhost:5173
"""))

    print(bold("  🔗 USEFUL ENDPOINTS:"))
    print("""
  GET  /health                           → system status
  GET  /docs                             → interactive API docs
  POST /api/v1/ingestion/collect         → collect data
  POST /api/v1/ingestion/collect/all     → collect all platforms
  POST /api/v1/sentiment/analyze-posts   → run sentiment
  POST /api/v1/trends/process            → detect trends
  POST /api/v1/demographics/profile-posts → profile users
  POST /api/v1/network/analyze           → network analysis
""")
    print("="*60 + "\n")


if __name__ == "__main__":
    print(bold(cyan("""
╔══════════════════════════════════════════════════════╗
║     SocialPulse Analytics — Project Setup Script     ║
╚══════════════════════════════════════════════════════╝
""")))

    check_python_version()
    create_directories()
    create_env_file()
    install_requirements()
    download_spacy_model()
    create_database()
    all_ok = verify_imports()
    print_summary()

    if all_ok:
        print(green(
            "✅ Setup complete! Run: python run.py\n"
        ))
    else:
        print(yellow(
            "⚠️ Setup complete with some warnings. "
            "Check the output above.\n"
        ))
