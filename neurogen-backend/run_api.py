"""Convenience script to run the FastAPI server (Render-compatible)."""
import os
import uvicorn

if __name__ == "__main__":
    # Read Render's injected PORT environment variable
    port = int(os.environ.get("PORT", 8000))

    # Do NOT use reload=True on Render (only for local dev)
    reload_mode = os.environ.get("DEV_RELOAD", "false").lower() in ("1", "true", "yes")

    uvicorn.run(
        "api.main:app",
        host="0.0.0.0",
        port=port,
        reload=reload_mode,
        log_level="info"
    )
