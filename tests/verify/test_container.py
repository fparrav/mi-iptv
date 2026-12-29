import contextlib
import os
import shutil
import signal
import subprocess
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
ENTRYPOINT = SCRIPTS / "container_entrypoint.sh"
ORACLE_IP = "203.0.113.10"
HOME_IP = "198.51.100.20"
KUMA_URL = "http://kuma.test/api/push/abc"
EGRESS_URL = "http://egress.test/ip"
CONTAINER_VARS = {"ORACLE_PUBLIC_IP", "KUMA_PUSH_URL", "EGRESS_IP_URL", "INTERVAL_SECONDS", "MAX_CYCLES", "TZ", "PYTHON",
                  "SCRIPT_TIMEOUT_SECONDS"}

STUB_LIB = """#!/bin/bash
cycle() { echo $(( $(grep -c ' sleep ' "$FAKE_LOG") + 1 )); }
event() { echo "$(cycle) $*" >> "$FAKE_LOG"; }
pick() { local n; n=$(cycle); set -- $1; [ "$n" -gt $# ] && n=$#; echo "${!n}"; }
"""
STUBS = {
    "bin/curl": """case "$*" in
*"$FAKE_KUMA_URL"*)
  event push
  case " $* " in *" --max-time "[0-9]*) event push-max-time ;; esac
  exit "$(pick "$FAKE_PUSH_RC")" ;;
*"$FAKE_EGRESS_URL"*)
  answer=$(pick "$FAKE_EGRESS")
  case "$answer" in
    empty) exit 0 ;;
    down) exit 7 ;;
    error:*) echo "${answer#error:}"; exit 22 ;;
    *) echo "$answer" ;;
  esac ;;
*) event "curl $*" ;;
esac
""",
    "bin/date": """[ "$*" = "+%F_%H%M" ] || exec /bin/date "$@"
event "tz $TZ"
pick "$FAKE_DATES"
""",
    "bin/sleep": """event "sleep $*"
exec /bin/sleep "$FAKE_SLEEP"
""",
    "bin/timeout": """event "timeout $*"
exec "$FAKE_TIMEOUT" "$@"
""",
    "scripts/cron_online_refresh.sh": """event "refresh:$*"
/bin/sleep "$(pick "$FAKE_REFRESH_DURATION")"
event refresh-end
exit "$(pick "$FAKE_REFRESH_RC")"
""",
    "scripts/cron_update.sh": """event update
/bin/sleep "$(pick "$FAKE_UPDATE_DURATION")"
event update-end
exit "$(pick "$FAKE_UPDATE_RC")"
""",
}


def write_executable(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(0o755)


class Container:
    def __init__(self, tmp_path):
        self.repo = tmp_path / "repo"
        self.log = tmp_path / "events.log"
        self.output_file = tmp_path / "output.txt"
        self.log.touch()
        for name, body in STUBS.items():
            write_executable(self.repo / name, STUB_LIB + body)

    def environment(self, cycles, fakes, overrides):
        env = {k: v for k, v in os.environ.items() if k not in CONTAINER_VARS}
        env.update(
            PATH=f"{self.repo / 'bin'}:{env['PATH']}", FAKE_LOG=str(self.log), FAKE_KUMA_URL=KUMA_URL,
            FAKE_EGRESS_URL=EGRESS_URL, FAKE_EGRESS=HOME_IP, FAKE_DATES="2026-12-28_0600",
            FAKE_REFRESH_RC="0", FAKE_UPDATE_RC="0", FAKE_PUSH_RC="0",
            FAKE_REFRESH_DURATION="0", FAKE_UPDATE_DURATION="0", FAKE_SLEEP="0.02",
            FAKE_TIMEOUT=shutil.which("timeout") or "/usr/bin/timeout",
            ORACLE_PUBLIC_IP=ORACLE_IP, KUMA_PUSH_URL=KUMA_URL, EGRESS_IP_URL=EGRESS_URL,
        )
        env.update({f"FAKE_{key.upper()}": value for key, value in fakes.items()})
        if cycles is not None:
            env["MAX_CYCLES"] = str(cycles)
        env.update(overrides or {})
        return {k: v for k, v in env.items() if v is not None}

    def run(self, cycles=1, env=None, cwd=None, until=None, terminate=False, **fakes):
        assert ENTRYPOINT.is_file(), "falta scripts/container_entrypoint.sh"
        shutil.copy(ENTRYPOINT, self.repo / "scripts")
        with self.output_file.open("w") as output:
            process = subprocess.Popen(
                ["bash", str(self.repo / "scripts" / ENTRYPOINT.name)], cwd=cwd or self.repo,
                env=self.environment(cycles, fakes, env), stdin=subprocess.DEVNULL,
                stdout=output, stderr=subprocess.STDOUT, start_new_session=True,
            )
            try:
                if until is None:
                    return process.wait(timeout=20)
                deadline = time.monotonic() + 20
                while process.poll() is None and not until() and time.monotonic() < deadline:
                    time.sleep(0.05)
                if terminate:
                    process.terminate()
                    return process.wait(timeout=5)
                return process.poll()
            finally:
                with contextlib.suppress(ProcessLookupError, PermissionError):
                    os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)

    @property
    def events(self):
        return [line.split(" ", 1)[1] for line in self.log.read_text().splitlines()]

    @property
    def output(self):
        return self.output_file.read_text()

    def cycles_with(self, event):
        lines = (line.split(" ", 1) for line in self.log.read_text().splitlines())
        return [int(cycle) for cycle, name in lines if name == event]


@pytest.fixture
def container(tmp_path):
    return Container(tmp_path)


def git(cwd, *args):
    identity = ["-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
    result = subprocess.run(["git", *identity, *args], cwd=cwd, check=True, capture_output=True, text=True, timeout=30)
    return result.stdout.strip()


def fake_python(label, log):
    return (
        f"#!/bin/sh\necho {label} >> '{log}'\necho new > output/playlist.m3u\n"
        '[ "$1" != scripts/update_online_token.py ]\n'
    )


def run_cron(tmp_path, script, custom_python=False):
    origin, clone, log = tmp_path / "origin.git", tmp_path / "clone", tmp_path / "python.log"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    git(tmp_path, "clone", "-q", str(origin), str(clone))
    (clone / "scripts").mkdir()
    (clone / "output").mkdir()
    shutil.copy(SCRIPTS / script, clone / "scripts")
    (clone / "output" / "playlist.m3u").write_text("old\n")
    (clone / "output" / "x-live.m3u8").write_text("old\n")
    write_executable(clone / ".venv" / "bin" / "python", fake_python("venv", log))
    write_executable(tmp_path / "custom" / "python", fake_python("custom", log))
    write_executable(tmp_path / "bin" / "hostname", '#!/bin/sh\n[ "$1" = -s ] && echo caja || echo caja.larga.test\n')
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "base")
    git(clone, "push", "-q", "origin", "HEAD:main")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k not in CONTAINER_VARS}
    env.update(HOME=str(tmp_path), XDG_CONFIG_HOME=str(tmp_path), GIT_CONFIG_NOSYSTEM="1",
               PATH=f"{tmp_path / 'bin'}:{env['PATH']}")
    if custom_python:
        env["PYTHON"] = str(tmp_path / "custom" / "python")
    subprocess.run(["bash", str(clone / "scripts" / script)], env=env, check=True, capture_output=True, timeout=60)
    return set(log.read_text().split()), git(origin, "log", "-1", "--format=%s", "main")


@pytest.mark.scenario("Ciclo de refresco")
def test_primer_ciclo_refresca_sin_esperar_y_sin_argumentos(container):
    container.run(cycles=2)

    assert "refresh:" in container.events[:container.events.index("sleep 900")]


@pytest.mark.scenario("Ciclo de refresco")
def test_termina_bien_tras_el_numero_de_ciclos_pedido(container):
    returncode = container.run(cycles=3)

    assert returncode == 0
    assert container.cycles_with("refresh:") == [1, 2, 3]


@pytest.mark.scenario("Ciclo de refresco")
def test_sin_max_cycles_sigue_refrescando(container):
    returncode = container.run(cycles=None, until=lambda: len(container.cycles_with("refresh:")) >= 5)

    assert returncode is None
    assert container.cycles_with("refresh:")[:5] == [1, 2, 3, 4, 5]


@pytest.mark.scenario("Ciclo de refresco")
@pytest.mark.parametrize("configured,expected", [(None, "sleep 900"), ("42", "sleep 42")])
def test_espera_el_intervalo_entre_ciclos(container, configured, expected):
    container.run(cycles=2, env={"INTERVAL_SECONDS": configured})

    assert [event for event in container.events if event.startswith("sleep")][0] == expected


@pytest.mark.scenario("Ciclo de refresco")
def test_ciclo_correcto_avisa_una_vez_despues_del_refresco(container):
    container.run()

    assert container.cycles_with("push") == [1]
    assert container.events.index("push") > container.events.index("refresh-end")


@pytest.mark.scenario("Ciclo de refresco")
def test_sin_kuma_push_url_refresca_sin_avisar(container):
    returncode = container.run(cycles=2, env={"KUMA_PUSH_URL": None})

    assert returncode == 0
    assert container.cycles_with("refresh:") == [1, 2]
    assert not [event for event in container.events if event.startswith(("push", "curl"))]


@pytest.mark.scenario("Ciclo de refresco")
def test_resuelve_los_scripts_desde_el_repo_del_entrypoint(container, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    for name in ("cron_online_refresh.sh", "cron_update.sh"):
        write_executable(elsewhere / "scripts" / name, STUB_LIB + "event decoy\n")

    container.run(cwd=elsewhere, dates="2026-12-28_0800")

    assert {"refresh:", "update"} <= set(container.events)
    assert "decoy" not in container.events


@pytest.mark.scenario("Ciclo de refresco")
def test_nunca_solapa_ejecuciones(container):
    container.run(cycles=2, dates="2026-12-28_0800", refresh_duration="0.3", update_duration="0.3")

    runs = [event for event in container.events if event.startswith(("refresh", "update"))]
    assert len(runs) == 6
    assert all(end == f"{start.rstrip(':')}-end" for start, end in zip(runs[::2], runs[1::2]))


@pytest.mark.scenario("Ciclo de refresco")
@pytest.mark.parametrize("oracle_ip", [None, ""])
def test_sin_ip_de_oracle_termina_con_error_sin_ejecutar_nada(container, oracle_ip):
    returncode = container.run(env={"ORACLE_PUBLIC_IP": oracle_ip})

    assert returncode != 0
    assert container.events == []


@pytest.mark.parametrize("script", [
    pytest.param("cron_online_refresh.sh", marks=pytest.mark.scenario("Ciclo de refresco")),
    pytest.param("cron_update.sh", marks=pytest.mark.scenario("Regeneración diaria")),
])
def test_cron_usa_el_interprete_de_python_en_vez_del_venv(tmp_path, script):
    interpreters, _ = run_cron(tmp_path, script, custom_python=True)

    assert interpreters == {"custom"}


@pytest.mark.scenario("Regeneración diaria")
def test_commit_de_regeneracion_lleva_el_hostname_corto(tmp_path):
    _, subject = run_cron(tmp_path, "cron_update.sh")

    assert subject == "chore: update IPTV playlist [caja]"


@pytest.mark.scenario("Regeneración diaria")
@pytest.mark.parametrize("hour,expected", [
    ("0000", []), ("0704", []), ("0705", [1]), ("0800", [1]), ("0930", [1]), ("2359", [1]),
])
def test_regenera_solo_desde_las_0705(container, hour, expected):
    container.run(dates=f"2026-12-28_{hour}")

    assert container.cycles_with("refresh:") == [1]
    assert container.cycles_with("update") == expected


@pytest.mark.scenario("Regeneración diaria")
def test_regenera_una_sola_vez_por_dia(container):
    container.run(cycles=4, dates="2026-12-28_0650 2026-12-28_0705 2026-12-28_0720 2026-12-28_2350")

    assert container.cycles_with("update") == [2]


@pytest.mark.scenario("Regeneración diaria")
def test_regenera_de_nuevo_al_dia_siguiente_desde_las_0705(container):
    container.run(cycles=4, dates="2026-12-28_0800 2026-12-29_0010 2026-12-29_0710 2026-12-29_0725")

    assert container.cycles_with("update") == [1, 3]


@pytest.mark.scenario("Regeneración diaria")
def test_regeneracion_fallida_se_reintenta_hasta_que_termina_bien(container):
    container.run(cycles=4, dates="2026-12-28_0800", update_rc="1 1 0")

    assert container.cycles_with("update") == [1, 2, 3]


@pytest.mark.scenario("Regeneración diaria")
@pytest.mark.parametrize("configured,expected", [
    (None, "tz America/Santiago"), ("Europe/Madrid", "tz Europe/Madrid"),
])
def test_consulta_la_hora_en_la_zona_configurada(container, configured, expected):
    container.run(env={"TZ": configured})

    assert {event for event in container.events if event.startswith("tz")} == {expected}


@pytest.mark.scenario("Túnel caído")
@pytest.mark.parametrize("egress", [
    ORACLE_IP, "empty", "down", f"error:{HOME_IP}",
    "<html>", "2001:db8::5", "198.51.100", f"{HOME_IP}.5", "999.51.100.20",
])
def test_sin_salida_por_casa_no_ejecuta_ni_avisa_y_registra_error(container, egress):
    container.run(egress=egress, dates="2026-12-28_0800")

    assert not {"refresh:", "update", "push"} & set(container.events)
    assert any("[error]" in line for line in container.output.splitlines())


@pytest.mark.scenario("Túnel caído")
def test_al_volver_el_tunel_refresca_regenera_y_avisa(container):
    container.run(cycles=2, egress=f"{ORACLE_IP} {HOME_IP}", dates="2026-12-28_0705 2026-12-28_0720")

    assert [container.cycles_with(event) for event in ("refresh:", "update", "push")] == [[2], [2], [2]]


@pytest.mark.scenario("Túnel caído")
def test_comprueba_la_ip_de_salida_en_cada_ciclo(container):
    container.run(cycles=3, egress=f"{HOME_IP} {ORACLE_IP} {HOME_IP}")

    assert container.cycles_with("refresh:") == [1, 3]


@pytest.mark.scenario("Ciclos fallidos")
def test_refresco_fallido_no_avisa_y_el_siguiente_ciclo_continua(container):
    container.run(cycles=3, refresh_rc="0 1 0")

    assert container.cycles_with("refresh:") == [1, 2, 3]
    assert container.cycles_with("push") == [1, 3]


@pytest.mark.scenario("Ciclos fallidos")
def test_regeneracion_fallida_no_avisa_y_el_siguiente_ciclo_continua(container):
    container.run(cycles=2, dates="2026-12-28_0800", update_rc="1 0")

    assert container.cycles_with("refresh:") == [1, 2]
    assert container.cycles_with("push") == [2]


@pytest.mark.scenario("Ciclos fallidos")
@pytest.mark.parametrize("script", ["refresh", "update"])
def test_corta_el_script_que_supera_el_limite_y_sigue(container, script):
    container.run(cycles=2, dates="2026-12-28_0800", env={"SCRIPT_TIMEOUT_SECONDS": "1"},
                  **{f"{script}_duration": "15 0"})

    assert container.cycles_with("refresh:") == [1, 2]
    assert container.cycles_with(f"{script}-end") == [2]
    assert container.cycles_with("push") == [2]


@pytest.mark.scenario("Ciclos fallidos")
@pytest.mark.parametrize("script", ["cron_online_refresh.sh", "cron_update.sh"])
def test_limite_por_defecto_de_cada_script_es_600_segundos(container, script):
    container.run(dates="2026-12-28_0800")

    calls = [event.split() for event in container.events if event.startswith("timeout") and script in event]
    assert len(calls) == 1
    assert {"600", "600s"} & set(calls[0])


@pytest.mark.scenario("Ciclos fallidos")
def test_aviso_fallido_no_detiene_el_proceso(container):
    container.run(cycles=2, push_rc="7 0")

    assert container.cycles_with("refresh:") == [1, 2]
    assert container.cycles_with("push") == [1, 2]


@pytest.mark.scenario("Ciclos fallidos")
def test_aviso_lleva_tiempo_maximo(container):
    container.run()

    assert container.cycles_with("push-max-time") == [1]


@pytest.mark.scenario("Ciclos fallidos")
def test_regenera_aunque_falle_el_refresco_del_mismo_ciclo(container):
    container.run(cycles=2, dates="2026-12-28_0800", refresh_rc="1 0")

    assert container.cycles_with("update") == [1]
    assert container.cycles_with("push") == [2]


@pytest.mark.scenario("Ciclo de refresco")
def test_sigterm_durante_la_espera_termina_en_menos_de_5_segundos(container):
    returncode = container.run(
        cycles=None, until=lambda: "sleep 900" in container.events, terminate=True, sleep="60",
    )

    assert "sleep 900" in container.events
    assert returncode >= 0
