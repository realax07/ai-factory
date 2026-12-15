#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Пробы SLA-бюджетов (change sla-budgets-1, design D5, sdd §3.2-3.3).

Один цикл `run` для крона (одна проба на сервис с probe, запись в SQLite,
ротация 90 дней) и `report` — uptime и перцентили за окно дней с вердиктом
по каждому бюджету tier=probe (нарушение бюджета — exit 1). Битый/невалидный
budgets.json — exit 2 до старта проб, новых записей в хранилище нет.

Перцентили латентности (p95/p99) считаются ТОЛЬКО по успешным пробам
(ok=1): латентность неуспешной — время до ошибки/таймаута, а не latency
сервиса; учитывать ее — завышать перцентили (review-impl-001 #4). Доступность
оценивается отдельно (uptime по всем пробам).

Хранилище по умолчанию ops/sla/history.db, путь переопределяется --store.
python3 -m pip не нужен: stdlib only (NFR-1). Exit-коды: 0 — ок/нет данных; 1 — нарушение
бюджета; 2 — вход не валиден (битый JSON, не по схеме, --window-days < 1)
или неисправимая ошибка среды.

Обновление хранилища между версиями не требуется: схема таблицы создается
CREATE TABLE IF NOT EXISTS (sdd 3.3); старые записи старше 90 дней
вычищаются ротацией DELETE ... ts < now-90d после записи.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import socket
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sla_budgets as sb  # noqa: E402  (одна трактовка схемы, design D4)

DEFAULT_BUDGETS = "ops/sla/budgets.json"
DEFAULT_STORE = "ops/sla/history.db"
ROTATION_DAYS = 90
DEFAULT_WINDOW_DAYS = 30
USER_AGENT = "sla-prober/1"

SCHEMA_SQL = """CREATE TABLE IF NOT EXISTS probes (
    ts INTEGER NOT NULL,
    service TEXT NOT NULL,
    ok INTEGER NOT NULL,
    latency_ms INTEGER NOT NULL
)"""


def probe_http(url: str, timeout_s: float) -> tuple[bool, int]:
    """GET-проба: True, если финальный статус после редиректов 2xx/3xx.

    Любая сетевая ошибка (URL, DNS, таймаут, отказ) — неуспешная проба.
    """
    start = time.monotonic()
    ok = False
    try:
        req = urllib.request.Request(url, method="GET",
                                     headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            ok = 200 <= resp.status < 400
    except (urllib.error.URLError, urllib.error.HTTPError, OSError, ValueError):
        ok = False
    return ok, int((time.monotonic() - start) * 1000)


def probe_tcp(host: str, port: int, timeout_s: float) -> tuple[bool, int]:
    """TCP-проба: соединение установилось и закрылось чисто."""
    start = time.monotonic()
    ok = False
    try:
        with socket.create_connection((host, port), timeout=timeout_s):
            ok = True
    except OSError:
        ok = False
    return ok, int((time.monotonic() - start) * 1000)


def _probe(svc: dict) -> tuple[bool, int] | None:
    probe = svc.get("probe")
    if not isinstance(probe, dict):
        return None
    ptype = probe.get("type")
    if ptype == "http":
        return probe_http(probe["url"], probe["timeout_s"])
    if ptype == "tcp":
        return probe_tcp(probe["host"], probe["port"], probe["timeout_s"])
    return None


def run_cycle(data: object, store_path: str | Path,
              now: int | None = None) -> list[tuple[str, bool, int]]:
    """Один цикл проб: запись в SQLite, ротация 90 дней после записи.

    Пробуются только сервисы с probe. Возврат — [(service_id, ok, latency_ms)]
    в порядке budgets.json. now — параметр для детерминизма в тестах (NFR-3).
    """
    ts = int(time.time()) if now is None else int(now)
    store_path = Path(store_path)
    store_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(store_path))
    try:
        conn.execute(SCHEMA_SQL)
        results: list[tuple[str, bool, int]] = []
        for svc in data["services"]:
            outcome = _probe(svc)
            if outcome is None:
                continue
            ok, latency_ms = outcome
            conn.execute(
                "INSERT INTO probes (ts, service, ok, latency_ms) "
                "VALUES (?, ?, ?, ?)", (ts, svc["id"], int(ok), latency_ms))
            results.append((svc["id"], ok, latency_ms))
        conn.execute("DELETE FROM probes WHERE ts < ?",
                     (ts - ROTATION_DAYS * 86400,))
        conn.commit()
    finally:
        conn.close()
    return results


def _percentile(sorted_values: list[float], percent: float) -> float:
    """Линейная интерполяция между ближайшими порядковыми статистиками."""
    if not sorted_values:
        raise ValueError("пустой список")
    if len(sorted_values) == 1:
        return sorted_values[0]
    idx = (len(sorted_values) - 1) * percent / 100.0
    lo = int(idx)
    hi = min(lo + 1, len(sorted_values) - 1)
    frac = idx - lo
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * frac


def report(data: object, store_path: str | Path, window_days: int) -> tuple[list[str], bool]:
    """Строки отчета + флаг «есть нарушение бюджета».

    Учитываются только бюджеты tier=probe (остальные tier'ы проверяют НТ,
    ci-smoke и ревью — не пробы, design D2). alerts.consecutive_failures —
    N последних проб подряд неуспешны независимо от окна.

    Перцентили латентности и вердикты latency-бюджетов — по УСПЕШНЫМ пробам
    (ok=1): латентность неуспешной — время до ошибки, не latency сервиса
    (review-impl-001 #4); uptime — по всем пробам окна.
    """
    lines: list[str] = []
    violated = False
    conn = sqlite3.connect(str(store_path))
    try:
        conn.execute(SCHEMA_SQL)
        since = int(time.time()) - window_days * 86400
        rows = conn.execute(
            "SELECT ts, service, ok, latency_ms FROM probes "
            "WHERE ts >= ? ORDER BY ts, rowid", (since,)).fetchall()
    finally:
        conn.close()
    by_service: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for _ts, service, ok, latency_ms in rows:
        by_service[service].append((ok, latency_ms))
    for svc in data["services"]:
        sid = svc["id"]
        samples = by_service.get(sid, [])
        ok_count = sum(ok for ok, _lat in samples)
        total = len(samples)
        ok_latencies = sorted(float(lat) for ok, lat in samples if ok)
        if not total:
            lines.append(f"{sid}: нет проб за окно {window_days}д")
        elif ok_count:
            uptime = 100.0 * ok_count / total
            lines.append(
                f"{sid}: проб {total} за окно {window_days}д, "
                f"uptime {uptime:.2f}%, p95 {_percentile(ok_latencies, 95):.0f}ms, "
                f"p99 {_percentile(ok_latencies, 99):.0f}ms")
        else:
            lines.append(
                f"{sid}: проб {total} за окно {window_days}д, uptime 0.00% — "
                "успешных проб нет, латентность не измерена")
        for budget in svc.get("budgets", []):
            if budget.get("tier") != "probe":
                continue  # проверяются НТ/ci-smoke, не пробы (design D2)
            bid = sb.budget_id(sid, budget["metric"])
            metric = budget["metric"]
            target = budget["target"]
            if total:
                if metric == "availability":
                    actual = 100.0 * ok_count / total
                    limit = target["percent"]
                    if actual < limit:
                        violated = True
                        lines.append(f"  {bid}: НАРУШЕНИЕ — uptime {actual:.2f}% < {limit}%")
                    else:
                        lines.append(f"  {bid}: ок — uptime {actual:.2f}% >= {limit}%")
                elif metric in ("latency_p95_ms", "latency_p99_ms"):
                    if not ok_latencies:
                        lines.append(
                            f"  {bid}: нет успешных проб — вердикт латентности "
                            "не вынесен (доступность см. uptime)")
                    else:
                        pct = 95.0 if metric.endswith("p95_ms") else 99.0
                        actual = _percentile(ok_latencies, pct)
                        limit = target["ms"]
                        if actual > limit:
                            violated = True
                            lines.append(
                                f"  {bid}: НАРУШЕНИЕ — p{int(pct)} {actual:.0f}ms > {limit}ms")
                        else:
                            lines.append(
                                f"  {bid}: ок — p{int(pct)} {actual:.0f}ms <= {limit}ms")
                else:
                    # матрица D2 запрещает прочие метрики с tier=probe;
                    # битый budgets.json отсечен pre-run валидацией — сюда
                    # доходим только для совместимых метрик.
                    continue
            else:
                lines.append(f"  {bid}: нет данных — вердикт не вынесен")
        alerts = svc.get("alerts")
        if isinstance(alerts, dict) and "consecutive_failures" in alerts:
            need = alerts["consecutive_failures"]
            conn2 = sqlite3.connect(str(store_path))
            try:
                last = conn2.execute(
                    "SELECT ok FROM probes WHERE service = ? "
                    "ORDER BY ts DESC, rowid DESC LIMIT ?", (sid, need)).fetchall()
            finally:
                conn2.close()
            if len(last) >= need and all(row[0] == 0 for row in last):
                violated = True
                lines.append(
                    f"  alerts {sid}: НАРУШЕНИЕ — {need} последних проб подряд неуспешны")
    return lines, violated


def _load_and_validate(budgets_path: str) -> tuple[object | None, str | None]:
    """(data, None) или (None, причина) — pre-run валидация (design D5)."""
    try:
        data = sb.load(budgets_path)
    except (OSError, ValueError) as exc:
        return None, f"{budgets_path} не читается/не разбирается: {exc}"
    problems = sb.validate(data)
    if problems:
        return None, (f"{budgets_path} не по схеме {sb.SCHEMA}:\n  - "
                      + "\n  - ".join(problems))
    return data, None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="sla_prober.py",
        description="Пробы SLA-бюджетов: run (крон) и report (вердикты).")
    sub = parser.add_subparsers(dest="command", required=True)
    run_p = sub.add_parser("run", help="один цикл проб, записи в SQLite")
    report_p = sub.add_parser("report", help="uptime/перцентили за окно")
    for p in (run_p, report_p):
        p.add_argument("--budgets", default=DEFAULT_BUDGETS,
                       help=f"путь к budgets.json (по умолчанию {DEFAULT_BUDGETS})")
        p.add_argument("--store", default=DEFAULT_STORE,
                       help=f"путь к SQLite-хранилищу (по умолчанию {DEFAULT_STORE})")
    report_p.add_argument("--window-days", type=int, default=DEFAULT_WINDOW_DAYS,
                          help="окно отчета в днях (по умолчанию 30)")
    args = parser.parse_args(argv)

    data, cause = _load_and_validate(args.budgets)
    if data is None:
        print(f"sla_prober: {cause}", file=sys.stderr)
        return 2
    if args.command == "report" and args.window_days < 1:
        print("sla_prober: --window-days — целое >= 1", file=sys.stderr)
        return 2
    try:
        if args.command == "run":
            results = run_cycle(data, args.store)
            for sid, ok, latency_ms in results:
                print(f"{sid}: {'ок' if ok else 'НЕУСПЕХ'} {latency_ms}ms")
            print(f"проб: {len(results)}; хранилище: {args.store}")
            return 0
        lines, violated = report(data, args.store, args.window_days)
        for line in lines:
            print(line)
        if violated:
            print("Итог: нарушение SLA-бюджета (exit 1)")
            return 1
        print("Итог: нарушений нет (exit 0)")
        return 0
    except (OSError, sqlite3.Error) as exc:
        print(f"sla_prober: ошибка хранилища: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
