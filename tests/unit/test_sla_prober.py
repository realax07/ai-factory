# -*- coding: utf-8 -*-
"""sla-budgets-1, задача 2.2: prober scripts/sla_prober.py (design D5).

Трассировка: FR-5, FR-8-не-здесь; sdd §3.2-3.3 (CLI run/report, SQLite,
ротация 90 дней, exit-коды 0/1/2). Unit-тесты без TC-ID (раскладка J66:
tests/unit — dev). Сетевые пробы — только на локальный http.server
127.0.0.1 (без внешней сети; ожидание готовности сервера — busy-wait с
дедлайном, без time.sleep — урок P18).

Сценарии:
  HTTP 200 → ok, 500 → не ok; TCP порт открыт/закрыт; run_cycle пишет пробы
  и ротирует записи старше 90 дней; run неуспешных проб — exit 0 (не ошибка);
  CLI run с невалидным budgets.json — exit 2 до старта проб, новых записей
  в хранилище нет; report: uptime/перцентили, нарушение бюджета — exit 1,
  в пределах — exit 0; alerts.consecutive_failures — N последних проб
  подряд неуспешны; нет данных — exit 0; бюджеты не-probe tier не вердилятся.
"""
from __future__ import annotations

import json
import socket
import sqlite3
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

FACTORY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FACTORY / "scripts"))

import sla_prober as sp  # noqa: E402

PROBER = FACTORY / "scripts" / "sla_prober.py"


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 (BaseHTTPRequestHandler API)
        status = 200 if self.path == "/health" else 500
        self.send_response(status)
        self.end_headers()
        self.wfile.write(b"ok" if status == 200 else b"boom")

    def log_message(self, *args) -> None:  # тишина в журнале прогона
        pass


@pytest.fixture()
def http_base() -> str:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()  # без serve_forever сервер не обрабатывает соединения
    deadline = time.monotonic() + 5.0
    while True:  # busy-wait до готовности, без sleep (P18)
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                break
        except OSError:
            if time.monotonic() > deadline:
                server.shutdown()
                server.server_close()
                raise RuntimeError("fixture http.server не поднялся за 5с")
    yield f"http://127.0.0.1:{port}"
    server.shutdown()
    server.server_close()
    thread.join(timeout=2)


def budgets_fixture(url: str) -> dict:
    return {
        "schema": "sla-budgets/1",
        "services": [
            {"id": "api",
             "probe": {"type": "http", "url": f"{url}/health", "timeout_s": 2},
             "budgets": [
                 {"metric": "availability",
                  "target": {"percent": 99.9, "window_days": 30},
                  "tier": "probe"},
                 {"metric": "latency_p99_ms", "target": {"ms": 500},
                  "tier": "probe"},
             ],
             "alerts": {"consecutive_failures": 3,
                        "channel": "telegram:main"}},
        ],
    }


def seed_rows(store: Path, rows: list[tuple[int, str, int, int]]) -> None:
    conn = sqlite3.connect(str(store))
    conn.execute(sp.SCHEMA_SQL)
    conn.executemany("INSERT INTO probes (ts, service, ok, latency_ms) "
                     "VALUES (?, ?, ?, ?)", rows)
    conn.commit()
    conn.close()


def store_rows(store: Path) -> list[tuple]:
    conn = sqlite3.connect(str(store))
    rows = conn.execute("SELECT ts, service, ok, latency_ms FROM probes "
                        "ORDER BY ts, rowid").fetchall()
    conn.close()
    return rows


# --- пробы -------------------------------------------------------------------

def test_probe_http_ok_and_fail(http_base) -> None:
    ok, latency = sp.probe_http(f"{http_base}/health", 2)
    assert ok is True and isinstance(latency, int) and latency >= 0
    ok, latency = sp.probe_http(f"{http_base}/fail", 2)
    assert ok is False and isinstance(latency, int) and latency >= 0


def test_probe_http_bad_url_not_ok() -> None:
    ok, latency = sp.probe_http("http://127.0.0.1:1/health", 0.3)
    assert ok is False and isinstance(latency, int) and latency >= 0


def test_probe_tcp_open_and_closed() -> None:
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]
    try:
        ok, latency = sp.probe_tcp("127.0.0.1", port, 1)
        assert ok is True and isinstance(latency, int) and latency >= 0
    finally:
        server.close()
    ok, latency = sp.probe_tcp("127.0.0.1", port, 1)  # порт закрыт
    assert ok is False and isinstance(latency, int) and latency >= 0


# --- run_cycle: записи и ротация ---------------------------------------------

def test_run_cycle_writes_and_rotates(http_base, tmp_path) -> None:
    data = budgets_fixture(http_base)
    store = tmp_path / "ops" / "sla" / "history.db"
    store.parent.mkdir(parents=True)
    now = 1_700_000_000
    seed_rows(store, [(now - 91 * 86400, "api", 1, 10)])  # старше 90 дней
    results = sp.run_cycle(data, store, now=now)
    assert results == [("api", True, results[0][2])]
    rows = store_rows(store)
    assert len(rows) == 1  # старая запись вычищена, новая одна
    ts, service, ok, latency_ms = rows[0]
    assert (ts, service, ok) == (now, "api", 1)


def test_run_cycle_failed_probe_still_recorded(http_base, tmp_path) -> None:
    data = budgets_fixture(http_base)
    data["services"][0]["probe"]["url"] = f"{http_base}/fail"
    store = tmp_path / "history.db"
    results = sp.run_cycle(data, store, now=1_700_000_000)
    assert results == [("api", False, results[0][2])]
    assert store_rows(store)[0][2] == 0


# --- CLI run / report --------------------------------------------------------

def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(PROBER), *args],
                          capture_output=True, text=True, timeout=120)


def test_cli_run_ok(tmp_path, http_base) -> None:
    budgets_file = tmp_path / "budgets.json"
    budgets_file.write_text(json.dumps(budgets_fixture(http_base)),
                            encoding="utf-8")
    store = tmp_path / "ops" / "sla" / "history.db"
    proc = run_cli("run", "--budgets", str(budgets_file), "--store", str(store))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    rows = store_rows(store)
    assert len(rows) == 1 and rows[0][2] == 1


def test_cli_run_invalid_budgets_no_writes(tmp_path) -> None:
    """exit 2 до старта проб; новых записей в хранилище нет."""
    budgets_file = tmp_path / "budgets.json"
    bad = budgets_fixture("http://127.0.0.1:1/health")
    bad["services"][0]["budgets"][1]["target"] = None  # не по схеме
    budgets_file.write_text(json.dumps(bad), encoding="utf-8")
    store = tmp_path / "history.db"
    seed_rows(store, [(int(time.time()), "api", 1, 10)])
    proc = run_cli("run", "--budgets", str(budgets_file), "--store", str(store))
    assert proc.returncode == 2
    assert len(store_rows(store)) == 1  # только сид, новых записей нет


def test_cli_run_unparseable_budgets(tmp_path) -> None:
    budgets_file = tmp_path / "budgets.json"
    budgets_file.write_text("{ не json", encoding="utf-8")
    proc = run_cli("run", "--budgets", str(budgets_file),
                   "--store", str(tmp_path / "history.db"))
    assert proc.returncode == 2


def test_cli_run_non_string_metric_exit_2_no_writes(tmp_path) -> None:
    """Метрика-словарь (unhashable) — вход не валиден: exit 2 до старта проб,
    хранилище даже не создается. «Алертный» exit 1 здесь — ложный SLA-алерт
    (review-impl-001 #1; спека artifacts: «Невалидный budgets.json — exit 2
    без проб»)."""
    budgets_file = tmp_path / "budgets.json"
    bad = budgets_fixture("http://127.0.0.1:1/health")
    bad["services"][0]["budgets"][1]["metric"] = {"nested": "dict"}
    budgets_file.write_text(json.dumps(bad), encoding="utf-8")
    store = tmp_path / "history.db"
    proc = run_cli("run", "--budgets", str(budgets_file), "--store", str(store))
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "не строка" in proc.stderr
    assert not store.exists()


def test_cli_report_violation_exit_1(tmp_path) -> None:
    """uptime 99.0% < 99.9% — НАРУШЕНИЕ, exit 1."""
    budgets_file = tmp_path / "budgets.json"
    budgets_file.write_text(json.dumps(budgets_fixture("http://x.invalid/")),
                            encoding="utf-8")
    store = tmp_path / "history.db"
    now = int(time.time())
    seed_rows(store, [(now - i * 60, "api", 0 if i == 0 else 1, 100)
                      for i in range(100)])  # 99 ok / 1 fail
    proc = run_cli("report", "--budgets", str(budgets_file),
                   "--store", str(store), "--window-days", "30")
    assert proc.returncode == 1, proc.stdout
    assert "НАРУШЕНИЕ" in proc.stdout and "uptime 99.00%" in proc.stdout


def test_cli_report_within_budget_exit_0(tmp_path) -> None:
    """Все пробы ok, p99 в бюджете, alert не сработал — exit 0."""
    budgets_file = tmp_path / "budgets.json"
    budgets_file.write_text(json.dumps(budgets_fixture("http://x.invalid/")),
                            encoding="utf-8")
    store = tmp_path / "history.db"
    now = int(time.time())
    seed_rows(store, [(now - i * 60, "api", 1, 100) for i in range(100)])
    proc = run_cli("report", "--budgets", str(budgets_file),
                   "--store", str(store), "--window-days", "30")
    assert proc.returncode == 0, proc.stdout
    assert "нарушений нет" in proc.stdout


def test_cli_report_consecutive_failures(tmp_path) -> None:
    """alerts.consecutive_failures=3: 3 последних пробы подряд неуспешны →
    НАРУШЕНИЕ независимо от окна. Бюджет availability из фикстуры убран,
    чтобы exit 1 дал именно alert-канал (изоляция: uptime-вердикта нет,
    latency в бюджете)."""
    data = budgets_fixture("http://x.invalid/")
    data["services"][0]["budgets"] = [
        {"metric": "latency_p99_ms", "target": {"ms": 500}, "tier": "probe"}]
    budgets_file = tmp_path / "budgets.json"
    budgets_file.write_text(json.dumps(data), encoding="utf-8")
    store = tmp_path / "history.db"
    now = int(time.time())
    rows = [(now - (i + 3) * 60, "api", 1, 100) for i in range(97)]
    rows += [(now - 2 * 60, "api", 0, 100), (now - 60, "api", 0, 100),
             (now, "api", 0, 100)]
    seed_rows(store, rows)  # 97 ok / 3 последних fail
    proc = run_cli("report", "--budgets", str(budgets_file),
                   "--store", str(store), "--window-days", "30")
    assert proc.returncode == 1, proc.stdout
    assert "3 последних проб подряд неуспешны" in proc.stdout
    assert "НАРУШЕНИЕ" in proc.stdout


def test_cli_report_no_data_exit_0(tmp_path) -> None:
    """Пустое хранилище — exit 0, вердикты не выносятся."""
    budgets_file = tmp_path / "budgets.json"
    budgets_file.write_text(json.dumps(budgets_fixture("http://x.invalid/")),
                            encoding="utf-8")
    store = tmp_path / "history.db"
    Path(store).touch()
    proc = run_cli("report", "--budgets", str(budgets_file),
                   "--store", str(store), "--window-days", "30")
    assert proc.returncode == 0, proc.stdout
    assert "нет проб за окно" in proc.stdout
    assert "вердикт не вынесен" in proc.stdout


def test_cli_report_invalid_budgets_exit_2(tmp_path) -> None:
    budgets_file = tmp_path / "budgets.json"
    bad = budgets_fixture("http://x.invalid/")
    bad["services"][0]["budgets"][0]["tier"] = "declared"  # вне матрицы
    budgets_file.write_text(json.dumps(bad), encoding="utf-8")
    proc = run_cli("report", "--budgets", str(budgets_file),
                   "--store", str(tmp_path / "history.db"))
    assert proc.returncode == 2


def test_cli_report_bad_window_days(tmp_path) -> None:
    budgets_file = tmp_path / "budgets.json"
    budgets_file.write_text(json.dumps(budgets_fixture("http://x.invalid/")),
                            encoding="utf-8")
    proc = run_cli("report", "--budgets", str(budgets_file),
                   "--store", str(tmp_path / "history.db"),
                   "--window-days", "0")
    assert proc.returncode == 2


# --- вычисления --------------------------------------------------------------

def test_percentile_linear_interpolation() -> None:
    assert sp._percentile([100.0], 95) == 100.0
    assert sp._percentile([100.0, 200.0, 300.0], 95) == pytest.approx(290.0)
    assert sp._percentile([100.0, 200.0, 300.0], 99) == pytest.approx(298.0)


def test_report_skips_non_probe_tiers(tmp_path, http_base) -> None:
    """Бюджеты не-probe tier (ci-smoke/loadtest/...) вердилятся НТ и
    ci-smoke, не пробами: строки вердикта для них нет."""
    data = budgets_fixture(http_base)
    data["services"][0]["budgets"].append(
        {"metric": "latency_p95_ms", "target": {"ms": 100}, "tier": "ci-smoke"})
    store = tmp_path / "history.db"
    now = int(time.time())
    seed_rows(store, [(now - i * 60, "api", 1, 100) for i in range(100)])
    lines, violated = sp.report(data, store, 30)
    assert violated is False
    assert not any("api/latency_p95_ms" in line for line in lines)


def test_report_percentiles_over_successful_only(tmp_path) -> None:
    """Перцентили латентности — только по успешным пробам: латентность
    неуспешной — время до ошибки/таймаута (5000ms), не latency сервиса;
    иначе она завышает p99 и дает ложное НАРУШЕНИЕ (review-impl-001 #4)."""
    data = budgets_fixture("http://x.invalid/")
    data["services"][0]["budgets"] = [
        {"metric": "latency_p99_ms", "target": {"ms": 500}, "tier": "probe"}]
    store = tmp_path / "history.db"
    now = int(time.time())
    seed_rows(store, [(now - 60, "api", 1, 100), (now, "api", 0, 5000)])
    lines, violated = sp.report(data, store, 30)
    assert violated is False  # p99 успешных = 100 <= 500; таймаут-5000 не в счет
    assert any("p99 100ms" in line for line in lines)


def test_report_zero_successful_latency_verdict_not_issued(tmp_path) -> None:
    """Все пробы неуспешны: uptime 0.00% показан, вердикт латентности
    не вынесен (нет успешных проб — измерять нечего), НАРУШЕНИЯ нет
    (availability-бюджета в фикстуре нет — изоляция сценария)."""
    data = budgets_fixture("http://x.invalid/")
    data["services"][0]["budgets"] = [
        {"metric": "latency_p99_ms", "target": {"ms": 500}, "tier": "probe"}]
    data["services"][0]["alerts"] = {"consecutive_failures": 5,
                                     "channel": "telegram:main"}
    store = tmp_path / "history.db"
    now = int(time.time())
    seed_rows(store, [(now - 60, "api", 0, 2000), (now, "api", 0, 2000)])
    lines, violated = sp.report(data, store, 30)
    assert violated is False
    assert any("uptime 0.00%" in line and "успешных проб нет" in line
               for line in lines)
    assert any("вердикт латентности не вынесен" in line for line in lines)
