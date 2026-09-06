"""
run.py
------
Start the SocialPulse backend with this file:
    python run.py

Then open your browser at: http://127.0.0.1:8000/docs
"""

import uvicorn
from dotenv import load_dotenv
import os

# Load .env file before anything else
load_dotenv()

if __name__ == "__main__":
    host = os.getenv("APP_HOST", "127.0.0.1")
    port = int(os.getenv("APP_PORT", 8000))
    is_dev = os.getenv("APP_ENV", "development") == "development"

    print("\n" + "=" * 55)
    print("  🚀 SocialPulse Analytics API")
    print("=" * 55)
    print(f"  📡 URL:  http://{host}:{port}")
    print(f"  📖 Docs: http://{host}:{port}/docs")
    print("=" * 55 + "\n")

    uvicorn.run(
        "gateway.main:app",
        host=host,
        port=port,
        # Auto-restart when you edit files (development only)
        reload=is_dev,
        log_level="info",
    )
