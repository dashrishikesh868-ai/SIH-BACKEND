"""
Single entry point to start the SocialPulse Analytics backend API.
"""

import os
import uvicorn
from dotenv import load_dotenv

load_dotenv()

if __name__ == "__main__":
    uvicorn.run(
        "gateway.main:app",
        host=os.getenv("APP_HOST", "127.0.0.1"),
        port=int(os.getenv("APP_PORT", 8000)),
        reload=os.getenv("APP_ENV") == "development",
        log_level="debug" if os.getenv("DEBUG") == "True" else "info",
        workers=1,
    )
