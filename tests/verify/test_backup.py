import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "cron_backup_refresh.sh"


def git(cwd, *args, minutes_ago=0):
    stamp = f"@{int(time.time()) - minutes_ago * 60} +0000"
    env = {**os.environ, "GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp}
    identity = ["-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
    subprocess.run(["git", *identity, *args], cwd=cwd, env=env, check=True, capture_output=True, timeout=30)


def run_backup(tmp_path, subject, minutes_ago):
    origin, clone = tmp_path / "origin", tmp_path / "clone"
    (origin / "scripts").mkdir(parents=True)
    shutil.copy(SCRIPT, origin / "scripts")
    (origin / "scripts" / "cron_online_refresh.sh").write_text("echo REFRESH $@\n")
    git(origin, "init", "-q", "-b", "main")
    git(origin, "add", "-A")
    git(origin, "commit", "-q", "-m", subject, minutes_ago=minutes_ago)
    git(tmp_path, "clone", "-q", str(origin), str(clone))
    result = subprocess.run(
        ["bash", str(clone / "scripts" / SCRIPT.name)], capture_output=True, text=True, check=True, timeout=30,
    )
    return "REFRESH --only-tvn" in result.stdout


@pytest.mark.scenario("Respaldo cuando rpi1 deja de publicar")
def test_respaldo_actua(tmp_path):
    refreshed = run_backup(tmp_path, "chore: refresh live URLs [rpi1]", minutes_ago=25)

    assert refreshed


@pytest.mark.scenario("Respaldo en espera")
@pytest.mark.parametrize("subject,minutes_ago", [
    ("chore: refresh live URLs [rpi1]", 10),
    ("chore: refresh live URLs [rpi2]", 5),
])
def test_respaldo_espera(tmp_path, subject, minutes_ago):
    refreshed = run_backup(tmp_path, subject, minutes_ago)

    assert not refreshed
