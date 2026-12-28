import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def git(cwd, *args):
    identity = ["-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
    result = subprocess.run(["git", *identity, *args], cwd=cwd, check=True, capture_output=True, text=True, timeout=30)
    return result.stdout.strip()


def publish(tmp_path, script, configured_email=None):
    origin, clone = tmp_path / "origin.git", tmp_path / "clone"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    git(tmp_path, "clone", "-q", str(origin), str(clone))
    for sub in ("scripts", "output", ".venv/bin"):
        (clone / sub).mkdir(parents=True)
    shutil.copy(SCRIPTS / script, clone / "scripts")
    (clone / "output" / "playlist.m3u").write_text("old\n")
    (clone / "output" / "x-live.m3u8").write_text("old\n")
    python = clone / ".venv" / "bin" / "python"
    python.write_text("#!/bin/sh\necho new > output/playlist.m3u\n[ \"$1\" != scripts/update_online_token.py ]\n")
    python.chmod(0o755)
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "base")
    git(clone, "push", "-q", "origin", "HEAD:main")
    if configured_email:
        git(clone, "config", "user.name", "Propio")
        git(clone, "config", "user.email", configured_email)
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "EMAIL"}
    env.update(HOME=str(tmp_path), XDG_CONFIG_HOME=str(tmp_path), GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="user.useConfigOnly", GIT_CONFIG_VALUE_0="true")
    subprocess.run(["bash", str(clone / "scripts" / script)], env=env, check=True, capture_output=True, timeout=60)
    return git(origin, "log", "-1", "--format=%an <%ae>", "main")


@pytest.mark.scenario("Máquina sin identidad")
@pytest.mark.parametrize("script", ["cron_online_refresh.sh", "cron_update.sh"])
def test_publica_sin_identidad(tmp_path, script):
    author = publish(tmp_path, script)

    assert author.startswith("IPTV Pipeline (")


@pytest.mark.scenario("Máquina con identidad")
def test_respeta_identidad_configurada(tmp_path):
    author = publish(tmp_path, "cron_online_refresh.sh", configured_email="yo@host")

    assert author == "Propio <yo@host>"
