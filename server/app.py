"""
server/app.py
OpenEnv required entry point.
Exposes main() function referenced in pyproject.toml [project.scripts].
"""

import os
import sys

# Add project root to Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    """
    Entry point for the 'serve' script.
    Called by: pyproject.toml [project.scripts] serve = "server.app:main"
    """
    import uvicorn
    port = int(os.environ.get("PORT", 7860))
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=port,
        log_level="info",
    )


if __name__ == "__main__":
    main()
