import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import update

COVERED = {"0104", "0105", "0106", "0107"}
WRAPPER = update.TVN_PAGES_BASE + "chv-live-720.m3u8"


def chan(tvg_id, name, url):
    return update.Channel(name=name, tvg_id=tvg_id, url=url)


@pytest.mark.scenario("Multiple sources of the same family stay as separate playlist entries sharing one canonical ID")
def test_uncovered_family_keeps_each_source_url_as_its_own_entry():
    channels = [
        chan("0207", "CHV Noticias ✪ | CL", "https://redirector.rudo.video/hls-video/aaa/chvn.smil/playlist.m3u8"),
        chan("0207", "CHV Noticias [CL]", "https://mdstrm.com/live-stream-playlist/6491ced9/live.m3u8"),
        chan("0207", "CHV Noticias (1080p)", "https://other.host/noticias.m3u8"),
    ]
    kept = update.drop_redundant_source_entries(channels, COVERED)
    assert kept == channels


@pytest.mark.scenario("Source entries redundant with own dynamic coverage are dropped")
def test_covered_ids_drop_source_copies_but_keep_own_wrappers():
    channels = [
        chan("0106", "CHV ✪ | CL", "https://redirector.rudo.video/hls-video/aaa/chv.smil/playlist.m3u8"),
        chan("0106", "CHV (720p)", WRAPPER),
        chan("0107", "Canal 13", "https://redirector.dps.live/hls/13cl/playlist.m3u8?PlaylistM3UCL"),
        chan("0107", "Canal 13 (720p)", update.TVN_PAGES_BASE + "c13-live-720.m3u8"),
        chan("0104", "TVN (1080p)", update.TVN_PAGES_BASE + "tvn-live-1080.m3u8"),
        chan("Canal13Jalisco.mx@SD", "Canal 13 Jalisco (720p)", "http://example.com/jalisco.m3u8"),
        chan("99a3984a83b9889a", "Canal 13 (Señal de Pruebas) [CL]", "https://jireh-9-hls.example/prueba.m3u8"),
    ]
    kept = update.drop_redundant_source_entries(channels, COVERED)
    kept_urls = {ch.url for ch in kept}
    assert kept_urls == {
        WRAPPER,
        update.TVN_PAGES_BASE + "c13-live-720.m3u8",
        update.TVN_PAGES_BASE + "tvn-live-1080.m3u8",
        "http://example.com/jalisco.m3u8",
        "https://jireh-9-hls.example/prueba.m3u8",
    }
    assert update.drop_redundant_source_entries(channels, set()) == channels