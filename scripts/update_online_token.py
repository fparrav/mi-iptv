#!/usr/bin/env python3
"""
Verifica y renueva las URLs en vivo de los canales con señal online en
output/playlist.m3u: TVN (token mdstrm), CHV y Canal 13 (Google DAI vía
rudo.video) y Mega (dps.live).

Modo verificación (pensado para rpi1, donde las IPs residenciales no reciben
403 de mdstrm/dps): sondea cada URL fijada en la playlist y solo re-extrae
y reescribe las que estén muertas, usando los mismos scrapers que update.py.

Exit codes:
  0 — todas las URLs vivas, sin cambios
  1 — se renovaron URLs (el llamador debe hacer git commit)
  2 — error irrecuperable
"""

import re
import sys
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
from update import (
    fetch_tvn_live,
    fetch_rudo_live,
    fetch_yt_live,
    UA_BROWSER,
    TVN_WRAPPERS,
    TVN_PAGES_BASE,
    tvn_wrapper_attrs,
    tvn_proxy_url,
)  # noqa: E402

PLAYLIST = REPO_ROOT / "output" / "playlist.m3u"

# (nombre, event id DAI, meta para fetch_rudo_live)
DAI_CHANNELS = [
    (
        "CHV",
        "R6cwOFyHQXaW6-kMcfWYKA",
        {
            "embed": "chv",
            "referer": "https://www.chilevision.cl/",
            "event_id": "R6cwOFyHQXaW6-kMcfWYKA",
            "resolutions": [[1920, 1080], [1280, 720], [854, 480]],
            "tvg_name": "CHV",
        },
    ),
    (
        "Canal 13",
        "nthipJzGQY-A-N0t6xCZhA",
        {
            "embed": "13cl",
            "referer": "https://www.13.cl/",
            "event_id": "nthipJzGQY-A-N0t6xCZhA",
            "resolutions": [[1280, 720], [854, 480], [640, 360]],
            "tvg_name": "Canal 13",
        },
    ),
]

MEGA_URL_RE = re.compile(r"https://[a-z0-9-]+\.dps\.live/mega/mega\.smil/playlist\.m3u8[^\s\"']*")


def probe(url: str, referer: str = "") -> bool:
    """True si la URL responde un playlist M3U válido."""
    headers = {"User-Agent": UA_BROWSER}
    if referer:
        headers["Referer"] = referer
    try:
        r = requests.get(url, timeout=12, headers=headers)
        return r.status_code == 200 and r.text.lstrip().startswith("#EXTM3U")
    except requests.RequestException:
        return False


def main() -> int:
    text = PLAYLIST.read_text()
    changed = False

    # --- TVN (token mdstrm detrás de wrappers estables tvn-live*.m3u8) ---
    chans = fetch_tvn_live({"tvg_name": "TVN", "tvg_id": "0104"})
    if not chans:
        print("[warn] TVN: scraper falló")
    else:
        for ch in chans:
            fname = TVN_WRAPPERS.get(ch.name)
            if not fname:
                continue
            wpath = REPO_ROOT / "output" / fname
            content = f"#EXTM3U\n#EXT-X-STREAM-INF:{tvn_wrapper_attrs(ch.name, ch.url)}\n{tvn_proxy_url(ch.url)}\n"
            if not wpath.exists() or wpath.read_text() != content:
                wpath.write_text(content)
                changed = True
                print(f"[fix]  TVN wrapper {fname}")
            stable = f"{TVN_PAGES_BASE}/{fname}"
            new_text = re.sub(
                rf'(#EXTINF:-1 tvg-id="0104"[^\n]*, {re.escape(ch.name)}\n)https://[^\s"\']+',
                rf"\g<1>{stable}",
                text,
            )
            if new_text != text:
                text = new_text
                changed = True
        print("[ok]   TVN")
        # wrapper auto aplanado (3 variantes → media) + entrada en playlist
        auto_lines = [
            (tvn_wrapper_attrs(c.name, c.url), tvn_proxy_url(c.url))
            for c in chans if c.name in TVN_WRAPPERS
        ]
        if auto_lines:
            content = "#EXTM3U\n" + "".join(f"#EXT-X-STREAM-INF:{a}\n{u}\n" for a, u in auto_lines)
            apath = REPO_ROOT / "output" / "tvn-live.m3u8"
            if not apath.exists() or apath.read_text() != content:
                apath.write_text(content)
                changed = True
            auto_entry = (
                '#EXTINF:-1 tvg-id="0104" tvg-logo="https://upload.wikimedia.org/'
                'wikipedia/commons/5/55/Canal_tvn.png" group-title="Chile", TVN\n'
                f"{TVN_PAGES_BASE}/tvn-live.m3u8\n"
            )
            if "tvn-live.m3u8" not in text:
                idx = text.find('#EXTINF:-1 tvg-id="0104"')
                if idx != -1:
                    text = text[:idx] + auto_entry + text[idx:]
                    changed = True

    # --- CHV / Canal 13 (Google DAI vía rudo) ---
    for name, event, meta in DAI_CHANNELS:
        urls = re.findall(
            rf"https://dai\.google\.com/linear/hls/pa/event/{event}/stream/[^\s\"']+", text
        )
        if not urls:
            print(f"[warn] {name}: sin URLs DAI en la playlist")
            continue
        if probe(urls[0]):
            print(f"[ok]   {name}")
            continue
        print(f"[dead] {name}: URLs DAI muertas")
        chans = fetch_rudo_live(meta)
        if not chans:
            continue
        fresh = {}
        for c in chans:
            bw = re.search(r"bandwidth/(\d+)", c.url)
            if bw:
                fresh[bw.group(1)] = c.url

        def repl(mo: re.Match) -> str:
            bw = re.search(r"bandwidth/(\d+)", mo.group(0))
            return fresh.get(bw.group(1), mo.group(0)) if bw else mo.group(0)

        new_text = re.sub(
            rf"https://dai\.google\.com/linear/hls/pa/event/{event}/stream/[^\s\"']+",
            repl,
            text,
        )
        if new_text != text:
            text = new_text
            changed = True
            print(f"[fix]  {name}: variantes DAI renovadas")

    # --- Mega (dps.live) ---
    m = MEGA_URL_RE.search(text)
    if m:
        if probe(m.group(0)):
            print("[ok]   Mega")
        else:
            print("[dead] Mega: feed dps.live muerto")
            chans = fetch_rudo_live(
                {"embed": "mega", "referer": "https://www.mega.cl/", "tvg_name": "Mega"}
            )
            if chans and chans[0].url != m.group(0):
                text = text.replace(m.group(0), chans[0].url)
                changed = True
                print("[fix]  Mega: feed renovado")
    else:
        print("[warn] Mega: sin URL dps.live en la playlist")

    # --- CNN Chile (live de YouTube; solo existe cuando el canal está en vivo) ---
    m = re.search(r"#EXTINF:-1 [^\n]*, CNN Chile\n(https://[^\s\"']+)", text)
    if m:
        if probe(m.group(1)):
            print("[ok]   CNN Chile")
        else:
            print("[dead] CNN Chile: live de YouTube muerto")
            chans = fetch_yt_live({
                "tvg_name": "CNN Chile",
                "url": "https://www.youtube.com/cnnchile/live",
            })
            if chans and chans[0].url != m.group(1):
                text = text.replace(m.group(1), chans[0].url)
                changed = True
                print("[fix]  CNN Chile: live renovado")
    else:
        print("[info] CNN Chile: ausente (no live en la corrida diaria)")

    if changed:
        PLAYLIST.write_text(text)
        print("[ok] playlist actualizada")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())