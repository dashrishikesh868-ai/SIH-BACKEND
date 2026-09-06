"""
run.py
-------
Main entry point for SocialPulse Analytics backend.

Usage:
    python run.py              # Start normally
    python run.py --port 8080  # Custom port
    python run.py --no-reload  # Production mode

Make sure to run setup.py first if this is your first time!
"""

import sys
import os
import argparse
from dotenv import load_dotenv

# Configure stdout encoding for Windows console support
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Load .env FIRST before any other imports
load_dotenv()


def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="SocialPulse Analytics Backend"
    )
    parser.add_argument(
        "--host",
        default=os.getenv("APP_HOST", os.getenv("HOST", "0.0.0.0")),
        help="Host to bind to (default: 0.0.0.0)"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.getenv("PORT", os.getenv("APP_PORT", 8000))),
        help="Port to listen on (default: 8000 or $PORT)"
    )
    parser.add_argument(
        "--no-reload",
        action="store_true",
        help="Disable auto-reload (use in production)"
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=1,
        help="Number of worker processes (default: 1)"
    )
    return parser.parse_args()


def check_setup():
    """
    Checks if basic setup has been done.
    If not, suggests running setup.py first.
    """
    issues = []

    # Check .env exists
    if not os.path.exists(".env"):
        issues.append("  ❌ .env file missing → run: python setup.py")

    # Check database exists (or will be created)
    db_path = os.getenv("SQLITE_DB_PATH", "./socialpulse.db")
    if not os.path.exists(db_path):
        issues.append(
            f"  ⚠️  Database not found at {db_path} "
            f"(will be created on startup)"
        )

    # Check logs directory
    if not os.path.exists("logs"):
        os.makedirs("logs", exist_ok=True)

    if issues:
        print("\n⚠️  Setup issues detected:")
        for issue in issues:
            print(issue)
        print(
            "\n💡 Run 'python setup.py' to fix these issues.\n"
        )


def print_banner(host: str, port: int, reload: bool):
    """Prints startup banner with useful info."""
    env = os.getenv("APP_ENV", "development")

    print("\n" + "="*58)
    print("  📊 SocialPulse Analytics API")
    print("="*58)
    print(f"  🌐 URL:      http://{host}:{port}")
    print(f"  📖 Docs:     http://{host}:{port}/docs")
    print(f"  ❤️  Health:   http://{host}:{port}/health")
    print(f"  ⚙️  Env:      {env}")
    print(f"  🔄 Reload:   {'Yes (dev mode)' if reload else 'No'}")
    print("="*58)
    print("\n  📥 Ingestion:    /api/v1/ingestion")
    print("  💬 Sentiment:    /api/v1/sentiment")
    print("  👥 Demographics: /api/v1/demographics")
    print("  📈 Trends:       /api/v1/trends")
    print("  🕸️  Network:      /api/v1/network")
    print("\n" + "="*58)
    print("  Press Ctrl+C to stop the server")
    print("="*58 + "\n")


if __name__ == "__main__":
    args  = parse_args()
    check_setup()

    is_dev    = os.getenv("APP_ENV", "development") == "development"
    do_reload = is_dev and not args.no_reload

    print_banner(args.host, args.port, do_reload)

    try:
        import uvicorn
        uvicorn.run(
            "gateway.main:app",
            host      = args.host,
            port      = args.port,
            reload    = do_reload,
            log_level = "info",
            workers   = 1,  # Always 1 with reload
        )
    except ImportError:
        print("❌ uvicorn not installed. Run: pip install uvicorn")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n👋 SocialPulse stopped. Goodbye!")
