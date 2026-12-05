"""Serving the built web app. On Vercel every file carries the same fixed date, so date and size can't tell builds apart."""

import os

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.web import WebFiles


def release(folder, asset):
    (folder / "assets").mkdir(exist_ok=True)
    (folder / "assets" / asset).write_text("body {}")
    page = folder / "index.html"
    page.write_text(f'<link href="/assets/{asset}">')
    os.utime(page, (1_540_000_000, 1_540_000_000))


def site(folder):
    app = FastAPI()
    app.mount("/", WebFiles(directory=folder, html=True))
    return TestClient(app)


def test_a_returning_browser_gets_the_new_page_after_a_release(tmp_path):
    release(tmp_path, "index-AAAA.css")
    client = site(tmp_path)
    first = client.get("/")
    release(tmp_path, "index-BBBB.css")  # same length, same date

    asked = {"If-Modified-Since": "Sun, 01 Nov 2026 00:00:00 GMT"}
    if "etag" in first.headers:
        asked["If-None-Match"] = first.headers["etag"]
    second = client.get("/", headers=asked)

    assert second.status_code == 200
    assert "index-BBBB.css" in second.text
    assert second.headers["cache-control"] == "no-cache"


def test_hashed_assets_are_cached_for_good(tmp_path):
    release(tmp_path, "index-AAAA.css")

    r = site(tmp_path).get("/assets/index-AAAA.css")

    assert r.headers["cache-control"] == "public, max-age=31536000, immutable"
