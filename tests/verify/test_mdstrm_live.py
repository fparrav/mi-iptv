import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import update

META = {
    "tvg_name": "TVN 24 Horas",
    "tvg_id": "cl-tvn-24horas",
    "page": "https://www.24horas.cl/envivo",
    "stream_id": "689ba606ecfe7915e1f8f741",
    "wrapper": "24h-live",
}

MASTER = """#EXTM3U
#EXT-X-STREAM-INF:BANDWIDTH=1790800,RESOLUTION=1280x720
https://cl-a5-i-e-qb1.cdn.mdstrm.com/live-stream/689/publish/media_1500.m3u8?ote=1
#EXT-X-STREAM-INF:BANDWIDTH=800000,RESOLUTION=854x480
https://cl-a5-i-e-qb1.cdn.mdstrm.com/live-stream/689/publish/media_500.m3u8?ote=1
"""

PAGE_WITHOUT_ID = "<html><body>player local</body></html>"
PAGE_WITH_ID = (
    "<html><body>var x = \"https://mdstrm.com/live-stream-playlist/"
    "aaaaaaaaaaaaaaaaaaaaaaaa.m3u8\";</body></html>"
)


class FakeResp:
    def __init__(self, text, url="https://mdstrm.com/live-stream-playlist/x.m3u8"):
        self.text = text
        self.url = url

    def raise_for_status(self):
        pass


@pytest.fixture
def http(monkeypatch):
    calls = []

    def fake_get(url, timeout=None, headers=None, params=None):
        calls.append(url)
        if url.startswith("https://www.24horas.cl"):
            return FakeResp(PAGE_WITHOUT_ID)
        return FakeResp(MASTER, url)

    monkeypatch.setattr(update.requests, "get", fake_get)
    return calls


@pytest.mark.scenario("Every quality the master offers becomes its own entry and wrapper")
def test_master_qualities_become_entries_and_wrappers(tmp_path, http):
    chans = update.fetch_mdstrm_live(META, out_dir=tmp_path)
    assert [c.name for c in chans] == [
        "TVN 24 Horas",
        "TVN 24 Horas (720p)",
        "TVN 24 Horas (480p)",
    ]
    assert [c.url for c in chans] == [
        f"{update.TVN_PAGES_BASE}/24h-live.m3u8",
        f"{update.TVN_PAGES_BASE}/24h-live-720.m3u8",
        f"{update.TVN_PAGES_BASE}/24h-live-480.m3u8",
    ]
    assert all(c.tvg_id == "cl-tvn-24horas" for c in chans)
    auto = (tmp_path / "24h-live.m3u8").read_text()
    assert "media_1500.m3u8" in auto and "media_500.m3u8" in auto
    per = (tmp_path / "24h-live-720.m3u8").read_text()
    assert "media_1500.m3u8" in per and "media_500.m3u8" not in per


@pytest.mark.scenario("Inner variant URLs are proxied for UA-gated CDNs")
def test_inner_urls_go_through_mdstrm_proxy(tmp_path, http):
    update.fetch_mdstrm_live(META, out_dir=tmp_path)
    body = (tmp_path / "24h-live.m3u8").read_text()
    inner = [l for l in body.splitlines() if l.startswith("http")]
    assert inner and all(u.startswith(update.TVN_PROXY_PREFIX) for u in inner)
    assert all(".cdn.mdstrm.com" not in u for u in inner)


@pytest.mark.scenario("A page-embedded stream id wins over the configured one")
def test_scraped_id_wins_and_failure_skips(tmp_path, monkeypatch):
    calls = []

    def fake_get(url, **kw):
        calls.append(url)
        if url.startswith("https://www.24horas.cl"):
            return FakeResp(PAGE_WITH_ID)
        return FakeResp(MASTER, url)

    monkeypatch.setattr(update.requests, "get", fake_get)
    update.fetch_mdstrm_live(META, out_dir=tmp_path)
    assert any("aaaaaaaaaaaaaaaaaaaaaaaa" in u for u in calls)

    def failing_master(url, **kw):
        if url.startswith("https://www.24horas.cl"):
            return FakeResp(PAGE_WITHOUT_ID)
        raise update.requests.RequestException("403")

    monkeypatch.setattr(update.requests, "get", failing_master)
    assert update.fetch_mdstrm_live(dict(META), out_dir=tmp_path / "empty") == []
    assert not (tmp_path / "empty").exists() or not list((tmp_path / "empty").glob("24h-live*.m3u8"))