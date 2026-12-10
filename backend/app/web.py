"""Serve the built workspace at the same origin as the API."""

from pathlib import Path

from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


def serve_workspace(app, directory):
    root = Path(directory).resolve()
    index = root / "index.html"
    assets = root / "assets"
    if not index.is_file() or not assets.is_dir():
        raise RuntimeError("Workspace build is missing. Build the frontend before starting the service.")

    def workspace():
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    app.mount("/assets", StaticFiles(directory=assets), name="assets")
    for path in ("/", "/analysis"):
        app.add_api_route(path, workspace, methods=["GET"], include_in_schema=False)
