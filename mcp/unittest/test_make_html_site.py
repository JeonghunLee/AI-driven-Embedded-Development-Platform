"""The site in one HTML file: scripts/make_html_site.py. The small site here needs no internet."""

import base64
import gzip
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from make_html_site import one_file  # noqa: E402

SETTINGS = '{"base": "%s", "features": ["navigation.instant", "content.tabs.link"], "search": "%s/search.js"}'


@pytest.fixture
def site(tmp_path: Path) -> dict:
    """Return the content of the file for a site with two pages, a picture, and the page of an old address."""
    for name in ("tools", "search"):
        (tmp_path / name).mkdir()
    (tmp_path / "logo.png").write_bytes(b"picture")
    (tmp_path / "search.js").write_text("search()", encoding="utf-8")
    (tmp_path / "style.css").write_text("body { background: url(logo.png) }", encoding="utf-8")
    (tmp_path / "search/search_index.json").write_text('{"docs": []}', encoding="utf-8")
    page = '<html><head><title>%s</title><link rel="stylesheet" href="%s/style.css"></head><body><a href="%s">Other</a><a href="#here">Here</a><img src="%s/logo.png"><script id="__config" type="application/json">%s</script></body></html>'
    (tmp_path / "index.html").write_text(page % ("Home", ".", "tools/one.html#part", ".", SETTINGS % (".", ".")), encoding="utf-8")
    (tmp_path / "tools/one.html").write_text(page % ("One", "..", "../index.html", "..", SETTINGS % ("..", "..")), encoding="utf-8")
    (tmp_path / "old.html").write_text('<script>location.replace("index.html")</script>', encoding="utf-8")
    data = re.search(r'<script id="data"[^>]*>([^<]+)</script>', one_file(tmp_path))
    return json.loads(gzip.decompress(base64.b64decode(data[1])))


def test_the_file_has_each_page_and_each_file_once(site):
    assert sorted(site["pages"]) == ["index.html", "tools/one.html"]  # not that of the old address
    assert len(site["files"]) == 4  # style, picture, search, and its index
    assert [base64.b64decode(entry["bytes"]) for entry in site["files"] if "bytes" in entry] == [b"picture"]


def test_links_lead_to_the_pages_inside(site):
    assert 'href="https://site.invalid/tools/one.html#part"' in site["pages"]["index.html"]
    assert 'href="https://site.invalid/index.html"' in site["pages"]["tools/one.html"]
    assert 'href="#here"' in site["pages"]["index.html"]


def test_a_page_needs_no_other_file(site):
    for page in site["pages"].values():
        assert not re.search(r'(?:src|href)="(?!https://site\.invalid/|asset:\d+:|#)', page)
    style = next(entry["text"] for entry in site["files"] if entry["type"] == "text/css")
    assert "url(\"data:application/octet-stream;base64," in style or "url(\"data:image/png;base64," in style


def test_the_pages_do_not_ask_a_server(site):
    settings = json.loads(re.search(r'<script id="__config"[^>]*>(.*?)</script>', site["pages"]["tools/one.html"])[1])
    assert settings["base"] == "https://site.invalid"
    assert settings["features"] == ["content.tabs.link"]
    assert settings["search"].startswith("asset:")


def test_a_folder_without_a_site_is_refused(tmp_path):
    with pytest.raises(SystemExit, match="run mkdocs build first"):
        one_file(tmp_path)
