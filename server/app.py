"""
server/app.py — OpenEnv entry point
All script names point here: serve, server, start, app
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    import uvicorn
    port = int(os.environ.get("PORT", 7860))
    uvicorn.run("main:app", host="0.0.0.0", port=port)


# All aliases point to same function
serve  = main
server = main
start  = main

if __name__ == "__main__":
    main()
