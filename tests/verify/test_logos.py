import json
from pathlib import Path

import pytest

SOURCES = Path(__file__).resolve().parents[2] / "configs" / "sources.json"


@pytest.mark.scenario("Canales con señal propia con logo visible")
def test_logos_propios_son_imagenes_que_la_app_dibuja():
    streams = json.loads(SOURCES.read_text())["dynamic_streams"]

    logos = [stream["tvg_logo"] for stream in streams if "tvg_logo" in stream]

    assert logos
    assert [u for u in logos if not u.lower().endswith((".png", ".jpg", ".jpeg"))] == []
