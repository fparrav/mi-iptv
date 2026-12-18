#!/usr/bin/env python3
"""Limpia el XMLTV de puticastillo: deduplica bloques (channel, start).

El upstream (62 MB, 88k+ programme) trae bloques duplicados y slots
contradictos que despistan a UHF al elegir el programa "ahora". Este
paso mantiene la primera ocurrencia de cada (channel, start) y emite
un <tv> liviano solo con programmes, para servirlo desde rpi1.

Uso: clean_epg.py <salida.xml> [url_fuente]
"""

import sys
import tempfile
import xml.etree.ElementTree as ET

import requests

DEFAULT_URL = (
    "https://raw.githubusercontent.com/Puticastillo/EPGCL/main/"
    "smithers/guia-de-programacion.xml"
)


def main() -> int:
    out_path = sys.argv[1]
    url = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_URL

    with tempfile.NamedTemporaryFile(suffix=".xml", delete=False) as tmp:
        tmp_path = tmp.name
        r = requests.get(url, timeout=120, stream=True)
        r.raise_for_status()
        for chunk in r.iter_content(1 << 20):
            tmp.write(chunk)

    seen = set()
    kept = 0
    with open(out_path, "w", encoding="utf-8") as out:
        out.write('<?xml version="1.0" encoding="UTF-8"?>\n<tv>\n')
        for _, el in ET.iterparse(tmp_path, events=("end",)):
            if el.tag != "programme":
                continue
            key = (el.get("channel"), el.get("start"))
            if key not in seen:
                seen.add(key)
                out.write(ET.tostring(el, encoding="unicode"))
                out.write("\n")
                kept += 1
            el.clear()
        out.write("</tv>\n")
    print(f"clean_epg: {kept} programmes → {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())