import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import update

MASTER = """#EXTM3U
#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="a",URI="h/aud.m3u8"
#EXT-X-STREAM-INF:BANDWIDTH=1,RESOLUTION=512x288,AUDIO="a"
h/288.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=2,RESOLUTION=1920x1080,AUDIO="a"
h/1080.m3u8
"""


@pytest.fixture
def playlist(tmp_path, monkeypatch):
    class Response:
        text = MASTER

        def raise_for_status(self):
            pass

    monkeypatch.setattr(update.requests, "get", lambda *a, **k: Response())
    monkeypatch.setattr(update, "probe_stream", lambda *a, **k: True)
    monkeypatch.setattr(update, "fetch_source", lambda url: (
        "#EXTINF:-1, Mega (1) [CL]\nhttps://mirror.test/mega.m3u8\n"
        '#EXTINF:-1 tvg-id="MegaTV.pe@SD", Mega TV\nhttps://pe.test/mega.m3u8\n'
        "#EXTINF:-1, Meganoticias Ahora (1080p)\nhttps://news.test/live.m3u8\n"
    ))
    config = {
        "sources": [{"name": "s", "url": "u"}],
        "dynamic_streams": [{
            "name": "q", "type": "hls_variants", "url": "http://vtr.test/x/master.m3u8",
            "wrapper": "mega-live", "tvg_name": "Mega", "tvg_id": "0105",
        }],
    }
    mapping = update._load_channel_mapping()
    (tmp_path / "scripts").mkdir()
    (tmp_path / "configs").mkdir()
    (tmp_path / "output").mkdir()
    (tmp_path / "configs" / "sources.json").write_text(json.dumps(config))
    monkeypatch.setattr(update, "__file__", str(tmp_path / "scripts" / "update.py"))
    monkeypatch.setattr(update, "_load_channel_mapping", lambda: mapping)
    update.main()
    return tmp_path / "output"


@pytest.mark.scenario("Master disponible")
def test_master_disponible(playlist):
    text = (playlist / "playlist.m3u").read_text()

    assert "Mega (288p)" in text and "Mega (1080p)" in text
    assert "mirror.test" not in text
    wrapper = (playlist / "mega-live-288.m3u8").read_text()
    assert 'URI="http://vtr.test/x/h/aud.m3u8"' in wrapper
    assert "http://vtr.test/x/h/288.m3u8" in wrapper


@pytest.mark.scenario("Canal peruano")
def test_canal_peruano(playlist):
    text = (playlist / "playlist.m3u").read_text()

    assert 'group-title="Perú", Mega TV [PE]' in text


@pytest.mark.scenario("Mega con programación")
def test_mega_con_programacion(playlist):
    text = (playlist / "playlist.m3u").read_text()

    assert 'tvg-id="0105" group-title="Chile", Mega (288p)' in text
    assert "cl-mega\"" not in text


@pytest.mark.scenario("Meganoticias con programación")
def test_meganoticias_con_programacion(playlist):
    text = (playlist / "playlist.m3u").read_text()

    assert 'tvg-id="0208" group-title="Chile", Meganoticias Ahora (1080p)' in text


@pytest.mark.scenario("Señales de Megamedia por resolución")
def test_senales_megamedia(tmp_path, monkeypatch):
    class Response:
        url = "https://cl-a5.cdn.mdstrm.com/x/master.m3u8"
        text = "serverKey : '10abc12$k'\n#EXT-X-STREAM-INF:BANDWIDTH=1,RESOLUTION=640x360\nv/360.m3u8\n"

        def raise_for_status(self):
            pass

        def json(self):
            return {"access_token": "t"}

    monkeypatch.setattr(update.requests, "get", lambda *a, **k: Response())
    meta = {"slug": "s", "video_id": "abc", "wrapper": "s-live", "tvg_name": "Senal", "tvg_id": "0208"}

    channels = update.fetch_megamedia_live(meta, tmp_path)

    assert [c.name for c in channels] == ["Senal", "Senal (360p)"]
    assert "http://iptv.lan/cdn/x/v/360.m3u8" in (tmp_path / "s-live-360.m3u8").read_text()


@pytest.mark.scenario("Mega 2 y Mega Ficción con programación")
@pytest.mark.parametrize("name,guide_id", [("Mega 2 (1080p)", "0109"), ("Mega Ficcion (1080p)", "0121")])
def test_canales_hermanos_con_programacion(name, guide_id):
    mapping = update._load_channel_mapping()

    found = update.match_family(update.Channel(name=name), mapping)

    assert found == guide_id


@pytest.mark.scenario("Mega 2 desde la web oficial")
def test_mega2_desde_la_web_oficial(tmp_path, monkeypatch):
    requested = []

    class Response:
        url = "https://cl-a5.cdn.mdstrm.com/x/master.m3u8"
        text = "serverKey : '10abc12$k'\n#EXT-X-STREAM-INF:BANDWIDTH=1,RESOLUTION=640x360\nv/360.m3u8\n"

        def raise_for_status(self):
            pass

        def json(self):
            return {"access_token": "t"}

    monkeypatch.setattr(update.requests, "get", lambda url, **k: requested.append(url) or Response())
    meta = {"origin": "https://www.mega.cl", "slug": "senal-mega-2", "video_id": "abc",
            "wrapper": "mega2-live", "tvg_name": "Mega 2", "tvg_id": "0109"}

    channels = update.fetch_megamedia_live(meta, tmp_path)

    assert requested[0] == "https://www.mega.cl/senal-en-vivo/senal-mega-2/"
    assert [c.name for c in channels] == ["Mega 2", "Mega 2 (360p)"]


@pytest.mark.scenario("La señal propia reemplaza al espejo repetido")
def test_espejo_repetido_se_descarta():
    own = update.Channel(name="Mega 2 (1080p)", tvg_id="0109", url="own", is_dynamic=True)
    mirror = update.Channel(name="Mega 2 (1080p)", tvg_id="0109", url="mirror")
    other = update.Channel(name="Mega 2", tvg_id="0109", url="other")

    kept = update.drop_mirrors_of_own_channels([own, mirror, other])

    assert [c.url for c in kept] == ["own", "other"]
