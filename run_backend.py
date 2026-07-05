"""Wrapper — clears system AGENT_API_KEY before config loads."""
import os
os.environ.pop("AGENT_API_KEY", None)
import uvicorn
uvicorn.run("backend.main:app", host="127.0.0.1", port=8020)
