"""Serve the prebuilt React client and API together on loopback."""
from pathlib import Path
import uvicorn
from fastapi.staticfiles import StaticFiles
from app.main import app

dist = Path(__file__).resolve().parents[1] / "frontend" / "dist"
if not (dist / "index.html").is_file():
    raise SystemExit("Missing web build. Run npm ci and npm run build in the frontend folder.")
app.mount("/", StaticFiles(directory=dist, html=True), name="web")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
