#!/usr/bin/env python3

import concurrent.futures
import hashlib
import json
import os
import re
import sys
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin, urlparse

import requests


def _load_channel_mapping() -> Dict[str, Any]:
    base_dir = Path(os.path.dirname(__file__)).parent / "configs"
    path = base_dir / "chilean-channels.json"
    if not path.exists():
        print(f"[WARN] Channel mapping file not found: {path}")
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _strip_diacritics(text: str) -> str:
    import unicodedata
    nfkd = unicodedata.normalize("NFD", text)
    return "".join(
        ch for ch in nfkd if unicodedata.category(ch)[0] != "M"
    )


def _normalize_for_lookup(text: str) -> str:
    if not text:
        return ""
    normalized = _strip_diacritics(text.lower().strip())
    normalized = re.sub(r'\s*\|\s*', '|', normalized)
    return normalized


def match_family(channel: "Channel", mapping: Dict[str, Any]) -> Optional[str]:
    if not mapping or not channel.name:
        return None

    normalized = _normalize_for_lookup(channel.name)
    families = mapping.get("families", {})
    for slug, family_data in families.items():
        aliases = [_normalize_for_lookup(a) for a in family_data.get("aliases", [])]
        if normalized in aliases:
            return family_data.get("canonical_id")
    return None


def is_excluded(channel: "Channel", mapping: Dict[str, Any]) -> bool:
    if not mapping or not channel.name:
        return False

    tvg_id = (channel.tvg_id or "").lower()
    excluded_name = (channel.name or "").lower()
    exclusion_data = mapping.get("exclusions", {})
    for key, rule in exclusion_data.items():
        pattern = (rule.get("pattern") or "").lower()
        tvg_hint = (rule.get("tvg_id_hint") or "").strip(".")

        if tvg_hint and tvg_hint not in tvg_id:
            continue
        elif tvg_hint and tvg_hint in tvg_id:
            return True

        if pattern and pattern in excluded_name:
            return True
    return False


@dataclass
class Channel:
    name: str = ""
    tvg_id: str = ""
    tvg_name: str = ""
    tvg_logo: str = ""
    group_title: str = ""
    country: str = ""
    url: str = ""
    original_source: str = ""
    channel_id: str = ""
    is_dynamic: bool = False

    def to_m3u_line(self) -> str:
        attrs = []
        if self.tvg_id:
            attrs.append(f'tvg-id="{self.tvg_id}"')
        if self.tvg_name and not self.tvg_id:
            attrs.append(f'tvg-name="{self.tvg_name}"')
        if self.tvg_logo:
            attrs.append(f'tvg-logo="{self.tvg_logo}"')
        if self.group_title:
            attrs.append(f'group-title="{self.group_title}"')

        extinf = f'#EXTINF:-1 {" ".join(attrs)}, {self.name}'
        return f"{extinf}\n{self.url}"

    def to_dict(self) -> dict:
        return asdict(self)


def fetch_source(url: str, timeout: int = 30) -> Optional[str]:
    try:
        resp = requests.get(url, timeout=timeout, headers={
            "User-Agent": "IPTV-Aggregator/1.0"
        })
        resp.raise_for_status()
        return resp.text
    except requests.RequestException as e:
        print(f"   [WARN] Failed to fetch {url}: {e}")
        return None


def fetch_tvn_live(meta: dict) -> list["Channel"]:
    name = meta.get("tvg_name", "TVN")
    headers = {
        "User-Agent": UA_BROWSER,
        "Referer": "https://www.tvn.cl/en-vivo",
        "Origin": "https://www.tvn.cl",
    }
    try:
        resp = requests.get("https://live.tvn.cl", timeout=15, headers=headers)
        resp.raise_for_status()
        token_match = re.search(r"access_token:\s*'([^']+)'", resp.text)
        id_match = re.search(r"id:\s*'([0-9a-f]{24})'", resp.text)
        if not token_match:
            print("   [WARN] TVN live: access_token not found in live.tvn.cl")
            return []
        token = token_match.group(1)
        stream_id = id_match.group(1) if id_match else "57a498c4d7b86d600e5461cb"
        mdstrm_url = f"https://mdstrm.com/live-stream-playlist/{stream_id}.m3u8?access_token={token}"
    except requests.RequestException as e:
        print(f"   [WARN] TVN live scraper failed: {e}")
        return []

    base = dict(
        tvg_id=meta.get("tvg_id", ""),
        tvg_name=name,
        tvg_logo=meta.get("tvg_logo", ""),
        group_title=meta.get("group_title", "Chile"),
        country=meta.get("country", "CL"),
    )
    channels = []

    try:
        r = requests.get(
            mdstrm_url, timeout=15,
            headers={"User-Agent": UA_BROWSER, "Referer": "https://live.tvn.cl/"},
        )
        r.raise_for_status()
        variants = []
        res = None
        for line in r.text.splitlines():
            line = line.strip()
            rm = re.search(r"RESOLUTION=(\d+)x(\d+)", line)
            if rm:
                res = (int(rm.group(1)), int(rm.group(2)))
            elif res and line.startswith("http"):
                variants.append((*res, line))
                res = None
    except requests.RequestException as e:
        print(f"   [WARN] TVN DAI master failed: {e}")
        return channels

    for w, h in meta.get("resolutions", [[1920, 1080], [1280, 720], [854, 480]]):
        url = next((u for rw, rh, u in variants if (rw, rh) == (w, h)), None)
        if not url:
            print(f"   [WARN] TVN: no variant {w}x{h}")
            continue
        channels.append(Channel(name=f"{name} ({h}p)", url=url, **base))
    return channels


UA_BROWSER = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36"

TVN_PAGES_BASE = "https://fparrav.github.io/mi-iptv/output"

CHANNEL_WRAPPERS = {
    "CHV (1080p)": "chv-live-1080.m3u8",
    "CHV (720p)": "chv-live-720.m3u8",
    "CHV (480p)": "chv-live-480.m3u8",
    "Canal 13 (720p)": "c13-live-720.m3u8",
    "Canal 13 (480p)": "c13-live-480.m3u8",
    "Canal 13 (360p)": "c13-live-360.m3u8",
    "Mega": "mega-live.m3u8",
}


def wrapper_attrs(name: str, url: str) -> str:
    res = {"1080": "1920x1080", "720": "1280x720", "480": "854x480", "360": "640x360"}
    h = re.search(r"\((\d+)p\)", name)
    if h and h.group(1) in res:
        bw = re.search(r"bandwidth/(\d+)", url)
        return f"BANDWIDTH={bw.group(1) if bw else '2500000'},RESOLUTION={res[h.group(1)]}"
    return "BANDWIDTH=2500000"
TVN_WRAPPERS = {
    "TVN (1080p)": "tvn-live-1080.m3u8",
    "TVN (720p)": "tvn-live-720.m3u8",
    "TVN (480p)": "tvn-live-480.m3u8",
}


def write_tvn_wrapper(path: "Path", stream_url: str, attrs: str = "BANDWIDTH=2500000") -> None:
    content = f"#EXTM3U\n#EXT-X-STREAM-INF:{attrs}\n{stream_url}\n"
    if not path.exists() or path.read_text() != content:
        path.write_text(content)
        print(f"TVN wrapper escrito: {path.name}")


def tvn_wrapper_attrs(name: str, url: str) -> str:
    tvn_res = {"1080": "1920x1080", "720": "1280x720", "480": "854x480"}
    h = re.search(r"\((\d+)p\)", name)
    if h and h.group(1) in tvn_res:
        bw = re.search(r"bandwidth/(\d+)", url)
        return f"BANDWIDTH={bw.group(1) if bw else '2500000'},RESOLUTION={tvn_res[h.group(1)]}"
    return "BANDWIDTH=2500000"


TVN_PROXY_PREFIX = "http://iptv.lan/cdn"


def tvn_proxy_url(url: str) -> str:
    m = re.match(r"https://[a-z0-9.-]+\.cdn\.mdstrm\.com(/.*)", url)
    return f"{TVN_PROXY_PREFIX}{m.group(1)}" if m else url


def resolve_dai_variants(event_id: str) -> list:
    master = requests.get(
        f"https://origin.dpsgo.com/ssai/event/{event_id}/master.m3u8",
        timeout=15,
        headers={"User-Agent": UA_BROWSER},
    )
    master.raise_for_status()
    variants = []
    res = None
    for line in master.text.splitlines():
        line = line.strip()
        rm = re.search(r"RESOLUTION=(\d+)x(\d+)", line)
        if rm:
            res = (int(rm.group(1)), int(rm.group(2)))
        elif res and line.startswith("http"):
            variants.append((*res, line))
            res = None
    return variants


def fetch_rudo_live(meta: dict) -> list["Channel"]:
    embed = meta["embed"]
    referer = meta.get("referer", "https://www.chilevision.cl/")
    name = meta.get("tvg_name", embed)
    stream_url = None
    try:
        resp = requests.get(
            f"https://rudo.video/live/{embed}?autostart=1",
            timeout=15,
            headers={"User-Agent": UA_BROWSER, "Referer": referer},
        )
        resp.raise_for_status()
        m = re.search(r"streamURL\s*=\s*'([^']+)'", resp.text, re.I)
        if m:
            stream_url = m.group(1)
    except requests.RequestException as e:
        print(f"   [WARN] rudo embed {embed}: {e}")
    if not stream_url and meta.get("event_id"):
        stream_url = f"https://origin.dpsgo.com/ssai/event/{meta['event_id']}/master.m3u8"
        print(f"   [WARN] rudo embed {embed} failed; using fallback event {meta['event_id']}")
    if not stream_url:
        return []
    if "origin.dpsgo.com/ssai/event/" in stream_url:
        ev = re.search(r"/event/([A-Za-z0-9_-]+)/", stream_url).group(1)
        try:
            variants = resolve_dai_variants(ev)
        except requests.RequestException as e:
            print(f"   [WARN] {name} DAI master failed: {e}")
            return []
        channels = []
        for w, h in meta.get("resolutions", [[1920, 1080], [1280, 720], [854, 480]]):
            url = next((u for rw, rh, u in variants if (rw, rh) == (w, h)), None)
            if not url:
                print(f"   [WARN] {name}: no variant {w}x{h}")
                continue
            channels.append(Channel(
                name=f"{name} ({h}p)",
                tvg_id=meta.get("tvg_id", ""),
                tvg_name=name,
                tvg_logo=meta.get("tvg_logo", ""),
                group_title=meta.get("group_title", "Chile"),
                country=meta.get("country", "CL"),
                url=url,
            ))
        return channels
    return [Channel(
        name=name,
        tvg_id=meta.get("tvg_id", ""),
        tvg_name=name,
        tvg_logo=meta.get("tvg_logo", ""),
        group_title=meta.get("group_title", "Chile"),
        country=meta.get("country", "CL"),
        url=stream_url,
    )]


def fetch_yt_live(meta: dict) -> list["Channel"]:
    import shutil
    import subprocess

    url = meta.get("url", "https://www.youtube.com/cnnchile/live")
    cmd = ["yt-dlp"] if shutil.which("yt-dlp") else [sys.executable, "-m", "yt_dlp"]
    try:
        out = subprocess.run(
            cmd + ["-g", "--no-warnings", "-f", "b[ext=m3u8]/best", url],
            capture_output=True, text=True, timeout=90,
        )
    except (subprocess.TimeoutExpired, OSError):
        return []
    m3u8 = next(
        (l.strip() for l in out.stdout.splitlines() if l.startswith("http")), None
    )
    name = meta.get("tvg_name", "CNN Chile")
    if not m3u8:
        print(f"   [INFO] {name}: no live en YouTube en esta corrida")
        return []
    return [Channel(
        name=name,
        tvg_id=meta.get("tvg_id", ""),
        tvg_name=name,
        tvg_logo=meta.get("tvg_logo", ""),
        group_title=meta.get("group_title", "Chile"),
        country=meta.get("country", "CL"),
        url=m3u8,
    )]


def fetch_hls_variants(meta: dict, out_dir: Optional[Path] = None) -> list["Channel"]:
    out_dir = out_dir or Path(__file__).parent.parent / "output"
    name = meta.get("tvg_name", "")
    try:
        r = requests.get(meta["url"], timeout=15, headers={"User-Agent": UA_BROWSER})
        r.raise_for_status()
    except requests.RequestException as e:
        print(f"   [WARN] {name} master failed: {e}")
        return []
    lines = [l.strip() for l in r.text.splitlines()]
    audio = [
        re.sub(r'URI="([^"]+)"', lambda m: f'URI="{urljoin(meta["url"], m.group(1))}"', l)
        for l in lines if l.startswith("#EXT-X-MEDIA:")
    ]
    channels = []
    for info, uri in zip(lines, lines[1:]):
        res = re.search(r"RESOLUTION=\d+x(\d+)", info)
        if not info.startswith("#EXT-X-STREAM-INF:") or not res:
            continue
        h = res.group(1)
        fname = f"{meta['wrapper']}-{h}.m3u8"
        content = "\n".join(["#EXTM3U", *audio, info, urljoin(meta["url"], uri)]) + "\n"
        (out_dir / fname).write_text(content)
        channels.append(Channel(
            name=f"{name} ({h}p)",
            tvg_id=meta.get("tvg_id", ""),
            tvg_name=name,
            tvg_logo=meta.get("tvg_logo", ""),
            group_title=meta.get("group_title", "Chile"),
            country=meta.get("country", "CL"),
            url=f"{TVN_PAGES_BASE}/{fname}",
        ))
    return channels


def drop_mirrors_of_own_channels(channels: list["Channel"]) -> list["Channel"]:
    own = {(ch.tvg_id, ch.name) for ch in channels if ch.is_dynamic}
    return [ch for ch in channels if ch.is_dynamic or (ch.tvg_id, ch.name) not in own]


def fetch_mdstrm_live(meta: dict, out_dir: Optional[Path] = None) -> list["Channel"]:
    out_dir = out_dir or Path(__file__).parent.parent / "output"
    name = meta["tvg_name"]
    page = meta.get("page", "https://www.24horas.cl/envivo")
    headers = {"User-Agent": UA_BROWSER, "Referer": f"{page}/"}
    stream_id = meta.get("stream_id", "")
    try:
        page_resp = requests.get(page, timeout=15, headers=headers)
        page_resp.raise_for_status()
        scraped = re.search(r"live-stream-playlist/([0-9a-f]{24})", page_resp.text)
        if scraped:
            stream_id = scraped.group(1)
        master_resp = requests.get(
            f"https://mdstrm.com/live-stream-playlist/{stream_id}.m3u8",
            timeout=15,
            headers=headers,
        )
        master_resp.raise_for_status()
    except requests.RequestException as e:
        print(f"   [WARN] {name} mdstrm live failed: {e}")
        return []

    lines = [l.strip() for l in master_resp.text.splitlines()]
    variants = []
    for info, uri in zip(lines, lines[1:]):
        res = re.search(r"RESOLUTION=\d+x(\d+)", info)
        if info.startswith("#EXT-X-STREAM-INF:") and res:
            variants.append((res[1], info, tvn_proxy_url(urljoin(master_resp.url, uri))))
    if not variants:
        print(f"   [WARN] {name}: no variants in mdstrm master")
        return []

    stem = meta["wrapper"]
    entries = [(name, stem, variants)]
    entries += [(f"{name} ({h}p)", f"{stem}-{h}", [(h, info, url)]) for h, info, url in variants]
    channels = []
    for title, wstem, chosen in entries:
        body = "".join(f"{info}\n{url}\n" for _, info, url in chosen)
        (out_dir / f"{wstem}.m3u8").write_text(f"#EXTM3U\n{body}")
        channels.append(Channel(
            name=title,
            tvg_id=meta.get("tvg_id", ""),
            tvg_name=name,
            tvg_logo=meta.get("tvg_logo", ""),
            group_title=meta.get("group_title", "Chile"),
            country=meta.get("country", "CL"),
            url=f"{TVN_PAGES_BASE}/{wstem}.m3u8",
        ))
    return channels


def drop_redundant_source_entries(channels: list["Channel"], canonical_ids: set) -> list["Channel"]:
    if not canonical_ids:
        return channels
    return [
        ch for ch in channels
        if not (ch.tvg_id in canonical_ids and not ch.url.startswith(TVN_PAGES_BASE))
    ]


def fetch_megamedia_live(meta: dict, out_dir: Optional[Path] = None) -> list["Channel"]:
    out_dir = out_dir or Path(__file__).parent.parent / "output"
    name, video = meta["tvg_name"], meta["video_id"]
    origin = meta.get("origin", "https://www.meganoticias.cl")
    headers = {"User-Agent": UA_BROWSER, "Referer": f"{origin}/", "Origin": origin}
    try:
        page = requests.get(f"{origin}/senal-en-vivo/{meta['slug']}/", timeout=15, headers=headers)
        page.raise_for_status()
        key = re.search(rf"serverKey\s*:\s*'(10{video}[^']+)'", page.text)
        if not key:
            print(f"   [WARN] {name}: serverKey not found")
            return []
        token = requests.get(
            "https://api-sitios.megamedia.cl/api/v1/mdstrm", timeout=15, headers=headers,
            params={"id": video, "type": "live", "process": "access_token", "key": key[1], "ua": UA_BROWSER},
        ).json()
        if not token or not token.get("access_token"):
            print(f"   [WARN] {name}: access_token refused")
            return []
        master = requests.get(
            f"https://mdstrm.com/live-stream-playlist/{video}.m3u8", timeout=15, headers=headers,
            params={"access_token": token["access_token"]},
        )
        master.raise_for_status()
    except (requests.RequestException, ValueError) as e:
        print(f"   [WARN] {name} live failed: {e}")
        return []

    lines = [l.strip() for l in master.text.splitlines()]
    variants = []
    for info, uri in zip(lines, lines[1:]):
        res = re.search(r"RESOLUTION=\d+x(\d+)", info)
        if info.startswith("#EXT-X-STREAM-INF:") and res:
            variants.append((res[1], info, tvn_proxy_url(urljoin(master.url, uri))))
    if not variants:
        return []

    entries = [(name, meta["wrapper"], variants)]
    entries += [(f"{name} ({h}p)", f"{meta['wrapper']}-{h}", [(h, info, url)]) for h, info, url in variants]
    channels = []
    for title, stem, chosen in entries:
        body = "".join(f"{info}\n{url}\n" for _, info, url in chosen)
        (out_dir / f"{stem}.m3u8").write_text(f"#EXTM3U\n{body}")
        channels.append(Channel(
            name=title,
            tvg_id=meta.get("tvg_id", ""),
            tvg_name=name,
            tvg_logo=meta.get("tvg_logo", ""),
            group_title=meta.get("group_title", "Chile"),
            country=meta.get("country", "CL"),
            url=f"{TVN_PAGES_BASE}/{stem}.m3u8",
        ))
    return channels


FOREIGN_COUNTRIES = {
    "bo": "Bolivia", "do": "República Dominicana", "hn": "Honduras",
    "pe": "Perú", "py": "Paraguay", "sv": "El Salvador", "us": "Estados Unidos",
}


def group_foreign_by_country(channels: list["Channel"], word: str) -> None:
    for ch in channels:
        cc = re.search(r"\.([a-z]{2})(?:@|$)", ch.tvg_id)
        if ch.group_title == "Chile" or not cc or not re.search(rf"\b{word}", ch.name, re.I):
            continue
        country = FOREIGN_COUNTRIES.get(cc.group(1))
        if country:
            ch.group_title = country
            ch.name = f"{ch.name} [{cc.group(1).upper()}]"


DYNAMIC_STREAM_FETCHERS = {
    "hls_variants": fetch_hls_variants,
    "megamedia_live": fetch_megamedia_live,
    "mdstrm_live": fetch_mdstrm_live,
    "tvn_live": fetch_tvn_live,
    "rudo_live": fetch_rudo_live,
    "yt_live": fetch_yt_live,
}


def fetch_dynamic_streams(dynamic_sources: list) -> list:
    channels = []
    for source in dynamic_sources:
        if not source.get("enabled", True):
            continue
        stype = source.get("type", "")
        fetcher = DYNAMIC_STREAM_FETCHERS.get(stype)
        if not fetcher:
            print(f"   [WARN] Unknown dynamic stream type: {stype}")
            continue
        print(f"Fetching dynamic: {source['name']} ({stype})")
        result = fetcher(source)
        if not result:
            print(f"  Skipped (fetch failed)")
            continue
        if isinstance(result, Channel):
            result = [result]
        for ch in result:
            ch.is_dynamic = True
        channels.extend(result)
        print(f"  Got {len(result)} channel(s): {result[0].url[:80]}...")
    return channels


def parse_m3u(content: str) -> list[Channel]:
    channels = []
    lines = content.strip().split("\n")
    current_channel = None

    i = 0
    while i < len(lines):
        line = lines[i].strip()

        if line.startswith("#EXTINF:"):
            current_channel = Channel()

            tvg_id_match = re.search(r'tvg-id="([^"]*)"', line)
            tvg_name_match = re.search(r'tvg-name="([^"]*)"', line)
            tvg_logo_match = re.search(r'tvg-logo="([^"]*)"', line)
            group_title_match = re.search(r'group-title="([^"]*)"', line)

            if tvg_id_match:
                current_channel.tvg_id = tvg_id_match.group(1)
            if tvg_name_match:
                current_channel.tvg_name = tvg_name_match.group(1)

            if tvg_logo_match:
                current_channel.tvg_logo = tvg_logo_match.group(1)
            if group_title_match:
                current_channel.group_title = group_title_match.group(1)

            comma_idx = line.rfind(",")
            if comma_idx != -1:
                current_channel.name = line[comma_idx + 1:].strip()
                current_channel.name = re.sub(
                    r'\[/?COLOR\s+\w+\]', '', current_channel.name
                ).strip()

            country_match = re.search(
                r'\|\s*(CL|AR|UY|PE|CO|MX|EC|VE|PY|BO|PY|PA|CR|SV|HN|GT|NI|DO|CU|PR|US|WW|Mundo)',
                current_channel.name
            )
            if country_match:
                current_channel.country = country_match.group(1)

        elif line and not line.startswith("#") and current_channel:
            current_channel.url = line
            current_channel.original_source = ""
            channels.append(current_channel)
            current_channel = None

        i += 1

    return channels


def extract_country_from_group(group: str) -> str:
    if not group:
        return ""

    group_upper = group.upper()
    country_map = {
        "CHILE": "CL", "CHILI": "CL", "ARGENTINA": "AR", "ARGENTIN": "AR",
        "URUGUAY": "UY", "PERU": "PE", "COLOMBIA": "CO",
        "MEXICO": "MX", "ECUADOR": "EC", "VENEZUELA": "VE",
        "PARAGUAY": "PY", "BOLIVIA": "BO", "PANAMA": "PA", "COSTA RICA": "CR",
        "EL SALVADOR": "SV", "HONDURAS": "HN", "GUATEMALA": "GT",
        "NICARAGUA": "NI", "REPUBLICA DOMINICANA": "DO", "CUBA": "CU",
        "PUERTO RICO": "PR", "USA": "US", "UNITED STATES": "US",
        "BRASIL": "BR", "BRAZIL": "BR", "WORLD": "WW", "MUNDO": "WW",
        "INTERNATIONAL": "WW",
    }

    for key, country_code in country_map.items():
        if key in group_upper:
            return country_code

    return ""


def is_placeholder(channel: Channel) -> bool:
    name = channel.name.lower().strip()
    if re.match(r'^-.*-$', name):
        return True
    if "actualizado" in name or "ultima" in name:
        return True
    if not channel.url or ("imgur.com" in channel.url and channel.url.endswith(".mp4")):
        return True
    return False


def filter_dead_hosts(
    channels: list[Channel],
    dead_hosts: list[str],
    dead_urls: list[str] = None,
) -> list[Channel]:
    dead = {h.strip().lower() for h in dead_hosts if h.strip()}
    dead_normalized = {normalize_url(u) for u in (dead_urls or []) if u.strip()}
    if not dead and not dead_normalized:
        return channels
    kept, removed = [], 0
    for ch in channels:
        host = (urlparse(ch.url).hostname or "").lower() if ch.url else ""
        if host in dead or normalize_url(ch.url) in dead_normalized:
            removed += 1
        else:
            kept.append(ch)
    if removed:
        parts = []
        if dead:
            parts.append(f"hosts: {', '.join(sorted(dead))}")
        if dead_normalized:
            parts.append(f"urls: {len(dead_normalized)}")
        print(f"Removed {removed} channels on dead entries ({'; '.join(parts)})")
    return kept


def filter_dead_streams(channels: list[Channel]) -> list[Channel]:
    targets = [
        ch for ch in channels
        if (ch.group_title == "Chile" or ch.country == "CL") and not ch.is_dynamic
    ]

    def is_alive(ch: Channel) -> bool:
        if probe_stream(ch.url):
            return True
        time.sleep(2)
        return probe_stream(ch.url)

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(is_alive, targets))

    dead = [ch for ch, alive in zip(targets, results) if not alive]
    if dead:
        kept = [ch for ch in channels if ch not in dead]
        print(f"Removed {len(dead)} dead Chilean stream(s):")
        for ch in dead:
            print(f"  - {ch.name}: {ch.url[:90]}")
        return kept
    print(f"Chilean probe: {len(targets)} streams OK")
    return channels


def probe_stream(url: str, timeout: int = 12) -> bool:
    try:
        r = requests.get(
            url, timeout=timeout,
            headers={"User-Agent": UA_BROWSER}, stream=True,
        )
        if r.status_code != 200:
            r.close()
            return False
        for chunk in r.iter_content(256):
            r.close()
            return chunk.lstrip()[:16].startswith(b"#EXTM3U")
        r.close()
        return False
    except requests.RequestException:
        return False


def normalize_url(url: str) -> str:
    if not url:
        return ""
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc.lower()}{parsed.path.rstrip('/')}"


def deduplicate(channels: list[Channel]) -> list[Channel]:
    seen = {}
    duplicates_removed = 0

    for ch in channels:
        key = normalize_url(ch.url)

        if key and key in seen:
            duplicates_removed += 1
            existing = seen[key]
            if (ch.tvg_id and not existing.tvg_id) or \
               (ch.tvg_logo and not existing.tvg_logo) or \
               (ch.group_title and not existing.group_title):
                seen[key] = ch
        elif key:
            seen[key] = ch

    result = list(seen.values())
    if duplicates_removed > 0:
        print(f"  Removed {duplicates_removed} duplicates")

    return result


def normalize_key(name: str) -> str:
    if not name:
        return ""
    key = name.lower().strip()
    key = re.sub(r'\s*\(\d+[ip]\)', '', key)
    key = re.sub(r'\s*\[.*?\]', '', key)
    key = re.sub(r'[^\w\s-]', '', key)
    key = re.sub(r'\s+', ' ', key)
    return key.strip()


def compute_channel_id(
    ch: Channel,
    epg_mapping: dict,
    channel_family_ids: Optional[dict] = None,
) -> str:
    candidate = epg_mapping.get(ch.tvg_name) or epg_mapping.get(ch.name)
    if candidate:
        return candidate

    if channel_family_ids is not None:
        canonical_id = match_family(
            ch, {"families": {}, "exclusions": {}}
        )
        if canonical_id and canonical_id in channel_family_ids.values():
            return canonical_id

    normalized = normalize_key(ch.name) if ch.name else ""
    group = (ch.group_title or "").strip().lower()
    key = f"{normalized}|{group}"
    if not key:
        key = "__unknown__"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def filter_channels(
    channels: list[Channel],
    country: Optional[str] = None,
    groups: Optional[list[str]] = None,
) -> list[Channel]:

    result = channels

    if country:
        result = [ch for ch in result if ch.country == country or ch.country == ""]

    if groups and groups != ["all"]:
        result = [ch for ch in result if ch.group_title in groups]

    return result


def sort_channels(channels: list[Channel]) -> list[Channel]:
    return sorted(channels, key=lambda ch: (
        ch.group_title or "ZZZ",
        ch.name.lower()
    ))


def write_m3u(channels: list[Channel], output_path: str, epg_urls: list[str] = None):
    with open(output_path, "w", encoding="utf-8") as f:
        header = "#EXTM3U"
        if epg_urls:
            header += f' url-tvg="{",".join(epg_urls)}"'
        f.write(header + "\n\n")
        for ch in channels:
            f.write(ch.to_m3u_line() + "\n\n")


def load_sources(config_path: str) -> dict:
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


def main():
    base_dir = Path(__file__).parent.parent
    config_path = base_dir / "configs" / "sources.json"
    output_path = base_dir / "output" / "playlist.m3u"

    config = load_sources(str(config_path))
    sources = [s for s in config["sources"] if s.get("enabled", True)]
    default_country = config.get("default_country", "CL")
    enabled_groups = config.get("enabled_groups", ["all"])
    epg_urls = config.get("epg_urls", [])
    streams = config.get("streams", [])

    epg_mapping_path = base_dir / "configs" / "epg-mapping.json"
    epg_mapping = {}
    if epg_mapping_path.exists():
        with open(epg_mapping_path, "r", encoding="utf-8") as f:
            raw = json.load(f)
            epg_mapping = {k: v for k, v in raw.items() if not k.startswith("_")}

    channel_mapping = _load_channel_mapping()

    print(f"{'='*50}")
    print(f"  IPTV Playlist Aggregator")
    print(f"{'='*50}")
    print(f"  Sources:        {len(sources)}")
    print(f"  Default country: {default_country}")
    print(f"  EPG URLs:       {epg_urls or 'none'}")
    if channel_mapping:
        n_families = len(channel_mapping.get("families", {}))
        n_exclusions = len(channel_mapping.get("exclusions", {}))
        print(
            f"  Channel mapping: {n_families} families, "
            f"{n_exclusions} exclusions"
        )
    print(f"{'='*50}")
    print()

    all_channels = []
    for source in sorted(sources, key=lambda s: s.get("priority", 99)):
        print(f"Fetching: {source['name']}")
        content = fetch_source(source["url"])
        if content is None:
            print(f"  Skipped (fetch failed)")
            continue

        channels = parse_m3u(content)
        for ch in channels:
            ch.original_source = source["name"]
            ch.channel_id = compute_channel_id(ch, epg_mapping)

        for ch in channels:
            if not ch.country and ch.group_title:
                ch.country = extract_country_from_group(ch.group_title)

        print(f"  Found {len(channels)} channels")
        all_channels.extend(channels)

    print(f"\nTotal channels fetched: {len(all_channels)}")

    dynamic_sources = config.get("dynamic_streams", [])
    if dynamic_sources:
        print(f"\nDynamic streams: {len(dynamic_sources)}")
        dynamic_channels = fetch_dynamic_streams(dynamic_sources)
        for ch in dynamic_channels:
            ch.channel_id = compute_channel_id(ch, epg_mapping)
        all_channels.extend(dynamic_channels)

    out_dir = output_path.parent
    auto_lines = []
    auto_ch = None
    for ch in all_channels:
        if ch.tvg_id == "0104" and ch.name in TVN_WRAPPERS:
            fname = TVN_WRAPPERS[ch.name]
            attrs = tvn_wrapper_attrs(ch.name, ch.url)
            purl = tvn_proxy_url(ch.url)
            write_tvn_wrapper(out_dir / fname, purl, attrs)
            auto_lines.append((attrs, purl))
            ch.url = f"{TVN_PAGES_BASE}/{fname}"

    if auto_lines:
        (out_dir / "tvn-live.m3u8").write_text(
            "#EXTM3U\n" + "".join(f"#EXT-X-STREAM-INF:{a}\n{u}\n" for a, u in auto_lines)
        )
        logo = next((ch.tvg_logo for ch in all_channels if ch.tvg_id == "0104"), "")
        auto_ch = Channel(
            name="TVN", tvg_id="0104", tvg_name="TVN", tvg_logo=logo,
            group_title="Chile", country="CL",
            url=f"{TVN_PAGES_BASE}/tvn-live.m3u8",
            is_dynamic=True,
        )
        all_channels.append(auto_ch)

    for ch in all_channels:
        fname = CHANNEL_WRAPPERS.get(ch.name)
        if not fname:
            continue
        inner = ch.url
        content = f"#EXTM3U\n#EXT-X-STREAM-INF:{wrapper_attrs(ch.name, inner)}\n{inner}\n"
        wp = out_dir / fname
        if not wp.exists() or wp.read_text() != content:
            wp.write_text(content)
        ch.url = f"{TVN_PAGES_BASE}/{fname}"

    if streams:
        print(f"\nAdding {len(streams)} streams")
        for s in streams:
            ch = Channel(
                name=s["name"],
                tvg_name=s.get("tvg_name", s["name"]),
                tvg_logo=s.get("tvg_logo", ""),
                group_title=s.get("group_title", ""),
                country=s.get("country", ""),
                url=s["url"],
            )
            ch.channel_id = compute_channel_id(ch, epg_mapping)
            all_channels.append(ch)

    all_channels = filter_dead_hosts(
        all_channels,
        config.get("dead_hosts", []),
        config.get("dead_urls", []),
    )

    all_channels = deduplicate(all_channels)
    print(f"After dedup: {len(all_channels)}")

    all_channels = [ch for ch in all_channels if not is_placeholder(ch)]
    print(f"After placeholder filter: {len(all_channels)}")

    filtered = filter_channels(all_channels, default_country, enabled_groups)
    print(f"After filtering: {len(filtered)}")

    assigned = 0
    for ch in all_channels:
        if not ch.tvg_id:
            ch.tvg_id = ch.channel_id
            assigned += 1
    if assigned:
        print(f"tvg-id assigned to {assigned} channels (EPG mapping + hash fallback)")

    remapped = 0
    regrouped = 0
    if channel_mapping:
        families = channel_mapping.get("families", {})
        exclusions = channel_mapping.get("exclusions", {})
        for ch in all_channels:
            if is_excluded(ch, {"exclusions": exclusions}):
                continue

            canonical_id = match_family(
                ch, {"families": families, "exclusions": {}}
            )
            if canonical_id:
                if ch.tvg_id != canonical_id:
                    ch.tvg_id = canonical_id
                    remapped += 1
                if ch.group_title != "Chile":
                    ch.group_title = "Chile"
                    regrouped += 1
        print(f"Remapped {remapped} channels to canonical IDs (alias mapping)")

    chile_sources = {"m3u.cl", "iptv-org-cl"}
    for ch in all_channels:
        if ch.group_title != "Chile" and (
            ch.original_source in chile_sources or ch.country == "CL"
        ):
            ch.group_title = "Chile"
            regrouped += 1
    if regrouped:
        print(f"Regrouped {regrouped} channels under 'Chile'")

    mega_logo = ""
    for ds in config.get("dynamic_streams", []):
        if ds.get("tvg_id") == "0105":
            mega_logo = ds.get("tvg_logo", "")
            break
    relabeled = 0
    for ch in all_channels:
        if ch.tvg_id == "0208" and "/mega/mega.smil" in ch.url:
            ch.name = "Mega"
            ch.tvg_id = "0105"
            if mega_logo:
                ch.tvg_logo = mega_logo
            relabeled += 1
    if relabeled:
        print(f"Relabeled {relabeled} Meganoticias -> Mega (feed mega.smil)")

    if any(ch.tvg_id == "0105" and ch.is_dynamic and "/mega-live-" in ch.url
           for ch in filtered):
        filtered = [ch for ch in filtered if ch.tvg_id != "0105" or ch.is_dynamic]

    filtered = drop_redundant_source_entries(
        filtered, set(config.get("drop_source_entries_for", []))
    )

    filtered = drop_mirrors_of_own_channels(filtered)

    group_foreign_by_country(filtered, "mega")

    filtered = filter_dead_streams(filtered)

    filtered = sort_channels(filtered)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    write_m3u(filtered, str(output_path), epg_urls)
    print(f"\n{'='*50}")
    print(f"  Output:   {output_path}")
    print(f"  Channels: {len(filtered)}")
    print(f"{'='*50}")


if __name__ == "__main__":
    main()
