"""
server/app.py — OpenEnv required entry point
This file is the [project.scripts] entry point for openenv validate.
It imports and re-exports the main FastAPI app from main.py.
"""

import sys
import os

# Add project root to path so imports work
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import app
import uvicorn


def main():
    """Entry point for 'serve' script defined in pyproject.toml"""
    port = int(os.environ.get("PORT", 7860))
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=port,
        log_level="info",
    )


if __name__ == "__main__":
    main()
