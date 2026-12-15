#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Валидатор схемы sla-budgets/1 для ops/sla/budgets.json (change sla-budgets-1).

Один источник трактовки схемы (design D4): импортируется гейтом
SLA_BUDGETS_INVALID в scripts/flow_check.py, pre-run проверкой
scripts/sla_prober.py (exit 2) и unit-тестами. Ничего не исполняет и не
знает устройства проекта: pure-функции от данных (NFR-3). Проверка
tier=loadtest на файл-сценарий НТ — у гейта flow_check (M-2: она с
контекстом репо tests/**), не здесь. Любое несоответствие данных —
проблема в возвращаемом списке, не исключение (review-impl-001 #1):
гейт обязан выдавать FLOW-ERROR в стандартном формате, prober — exit 2
«невалидный вход», а не ложный «алертный» exit 1 (NFR-5).

Python 3.11+, stdlib only (NFR-1).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

SCHEMA = "sla-budgets/1"

# Перечень tier'ов (design D1).
TIERS = ("probe", "ci-smoke", "drill", "loadtest", "declared")

# Матрица метрика x допустимые tier (design D2, M-3: probe — только
# availability/latency).
METRIC_TIERS = {
    "availability": ("probe",),
    "backup_rpo_h": ("drill",),
    "latency_p95_ms": ("probe", "ci-smoke", "loadtest"),
    "latency_p99_ms": ("probe", "ci-smoke", "loadtest"),
    "throughput": ("ci-smoke", "drill", "loadtest", "declared"),
    "queue_ready_p95_s": ("ci-smoke", "drill", "loadtest", "declared"),
    "rto_min": ("ci-smoke", "drill", "loadtest", "declared"),
}

# Обязательные ключи target по метрике (design D1, FR-2).
METRIC_TARGET_KEYS = {
    "availability": ("percent", "window_days"),
    "latency_p95_ms": ("ms",),
    "latency_p99_ms": ("ms",),
    "throughput": ("rps",),
    "queue_ready_p95_s": ("seconds",),
    "backup_rpo_h": ("hours",),
    "rto_min": ("minutes",),
}

SERVICE_KEYS = ("id", "budgets", "probe", "alerts")
BUDGET_KEYS = ("metric", "target", "tier")
ALERT_KEYS = ("consecutive_failures", "channel")

SERVICE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


def load(path: str | Path) -> object:
    """Прочитать и разобрать budgets.json.

    Файл не читается или JSON не разбирается — ValueError/OSError наверх:
    вызывающий (гейт, prober) решает сам (гейт — FLOW-ERROR, prober — exit 2).
    """
    return json.loads(Path(path).read_text(encoding="utf-8"))


def budget_id(service_id: str, metric: str) -> str:
    """Детерминированный ID бюджета `<service_id>/<metric>` (FR-1)."""
    return f"{service_id}/{metric}"


def validate(data: object) -> list[str]:
    """Валидировать разобранный budgets.json. Пустой список — валидно.

    Человекочитаемые проблемы, детерминированный порядок (обход структур
    в порядке следования, ключи — отсортированные).
    """
    if not isinstance(data, dict):
        return ["root: budgets.json — не словарь"]
    problems: list[str] = []
    if data.get("schema") != SCHEMA:
        problems.append(
            f"root: schema {data.get('schema')!r} — ожидалась {SCHEMA!r}")
    unknown = sorted(k for k in data if k not in ("schema", "services"))
    if unknown:
        problems.append(
            f"root: неизвестные ключи (strict): {', '.join(unknown)}")
    if "services" not in data:
        problems.append("root: нет ключа services")
        return problems
    services = data["services"]
    if not isinstance(services, list):
        problems.append("root: services — не список")
        return problems
    seen_ids: set[str] = set()
    for i, svc in enumerate(services):
        problems.extend(_validate_service(svc, f"services[{i}]", seen_ids))
    return problems


def _num(value: object) -> bool:
    """Число (bool числом не считается)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _int_pos(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _validate_service(svc: object, where: str, seen_ids: set[str]) -> list[str]:
    if not isinstance(svc, dict):
        return [f"{where}: сервис — не словарь"]
    problems: list[str] = []
    unknown = sorted(k for k in svc if k not in SERVICE_KEYS)
    if unknown:
        problems.append(
            f"{where}: неизвестные ключи сервиса (strict): {', '.join(unknown)}")
    sid = svc.get("id")
    if not isinstance(sid, str) or not SERVICE_ID_RE.match(sid):
        problems.append(
            f"{where}: id {sid!r} не slug [a-z0-9][a-z0-9_-]* (FR-1)")
    else:
        if sid in seen_ids:
            problems.append(
                f"{where}: дубликат id сервиса {sid!r} — ID бюджета "
                "<service_id>/<metric> перестает быть детерминированным")
        seen_ids.add(sid)
    budgets = svc.get("budgets")
    if not isinstance(budgets, list) or not budgets:
        problems.append(
            f"{where}: budgets — непустой список обязателен (FR-1)")
        budgets = []
    metrics: list[str] = []
    need_probe = False
    for j, budget in enumerate(budgets):
        problems.extend(_validate_budget(budget, f"{where}.budgets[{j}]"))
        if isinstance(budget, dict):
            metric = budget.get("metric")
            if isinstance(metric, str):
                if metric in metrics:
                    problems.append(
                        f"{where}: дубликат метрики {metric!r} в сервисе — "
                        f"ID {budget_id(str(sid), metric)} не детерминирован (FR-1)")
                metrics.append(metric)
            if budget.get("tier") == "probe":
                need_probe = True
    if "probe" not in svc and need_probe:
        problems.append(
            f"{where}: нет probe — сервис с бюджетом tier=probe обязан нести "
            "probe (design D1)")
    if "probe" in svc:
        problems.extend(_validate_probe(svc["probe"], where))
    if "alerts" in svc:
        problems.extend(_validate_alerts(svc["alerts"], where))
    return problems


def _validate_budget(budget: object, where: str) -> list[str]:
    if not isinstance(budget, dict):
        return [f"{where}: бюджет — не словарь"]
    problems: list[str] = []
    unknown = sorted(k for k in budget if k not in BUDGET_KEYS)
    if unknown:
        problems.append(
            f"{where}: неизвестные ключи бюджета (strict): {', '.join(unknown)}")
    metric = budget.get("metric")
    metric_is_str = isinstance(metric, str)
    if not metric_is_str:
        # dict/list-метрика (unhashable) из JSON — проблема в перечне, а не
        # TypeError: dict-ключ в METRIC_TIERS/METRIC_TARGET_KEYS ронял бы
        # валидатор исключением — гейт терял бы формат FLOW-ERROR, prober
        # возвращал бы ложный «алертный» exit 1 (review-impl-001 #1, NFR-5).
        problems.append(
            f"{where}: метрика {metric!r} — не строка (FR-1)")
    elif metric not in METRIC_TIERS:
        problems.append(
            f"{where}: метрика {metric!r} неизвестна "
            f"(перечень: {', '.join(METRIC_TIERS)})")
    tier = budget.get("tier")
    if tier not in TIERS:  # кортеж: сравнение, unhashable tier безопасен
        problems.append(
            f"{where}: tier {tier!r} вне перечня {', '.join(TIERS)} (FR-2)")
    elif metric_is_str and metric in METRIC_TIERS \
            and tier not in METRIC_TIERS[metric]:
        problems.append(
            f"{where}: метрика {metric} не сочетается с tier {tier} "
            f"(матрица design D2: допустимо {', '.join(METRIC_TIERS[metric])})")
    if "target" not in budget or budget["target"] is None:
        problems.append(
            f"{where}: target не задан — никаких дефолтных чисел (FR-3)")
    elif metric_is_str and metric in METRIC_TARGET_KEYS:
        problems.extend(_validate_target(budget["target"], metric, where))
    return problems


def _validate_target(target: object, metric: str, where: str) -> list[str]:
    keys = METRIC_TARGET_KEYS[metric]
    if not isinstance(target, dict):
        return [f"{where}: target метрики {metric} — не словарь "
                f"(ожидались ключи: {', '.join(keys)})"]
    problems: list[str] = []
    missing = [k for k in keys if k not in target]
    if missing:
        problems.append(
            f"{where}: target метрики {metric} без ключей: {', '.join(missing)}")
    unknown = sorted(k for k in target if k not in keys)
    if unknown:
        problems.append(
            f"{where}: target метрики {metric}: неизвестные ключи (strict): "
            f"{', '.join(unknown)}")
    for key in keys:
        if key not in target:
            continue
        value = target[key]
        if key == "percent":
            if not (_num(value) and 0 < value <= 100):
                problems.append(
                    f"{where}: target.percent метрики {metric} — число 0<x<=100, "
                    f"получено {value!r}")
        elif key == "window_days":
            if not _int_pos(value):
                problems.append(
                    f"{where}: target.window_days метрики {metric} — целое >0, "
                    f"получено {value!r}")
        elif not (_num(value) and value > 0):
            problems.append(
                f"{where}: target.{key} метрики {metric} — число >0, "
                f"получено {value!r}")
    return problems


def _validate_probe(probe: object, where: str) -> list[str]:
    if not isinstance(probe, dict):
        return [f"{where}: probe — не словарь"]
    ptype = probe.get("type")
    if ptype == "http":
        allowed = ("type", "url", "timeout_s")
    elif ptype == "tcp":
        allowed = ("type", "host", "port", "timeout_s")
    else:
        return [f"{where}: probe.type {ptype!r} вне перечня http|tcp"]
    problems: list[str] = []
    unknown = sorted(k for k in probe if k not in allowed)
    if unknown:
        problems.append(
            f"{where}: probe: неизвестные ключи (strict): {', '.join(unknown)}")
    timeout = probe.get("timeout_s")
    if not (_num(timeout) and timeout > 0):
        problems.append(
            f"{where}: probe.timeout_s — число >0, получено {timeout!r}")
    if ptype == "http":
        url = probe.get("url")
        if not isinstance(url, str) or not url.strip():
            problems.append(f"{where}: probe типа http без url")
    else:
        host = probe.get("host")
        if not isinstance(host, str) or not host.strip():
            problems.append(f"{where}: probe типа tcp без host")
        port = probe.get("port")
        if not (isinstance(port, int) and not isinstance(port, bool)
                and 0 < port <= 65535):
            problems.append(
                f"{where}: probe.port — целое 1-65535, получено {port!r}")
    return problems


def _validate_alerts(alerts: object, where: str) -> list[str]:
    if not isinstance(alerts, dict):
        return [f"{where}: alerts — не словарь"]
    problems: list[str] = []
    has_failures = "consecutive_failures" in alerts
    has_channel = "channel" in alerts
    if has_failures != has_channel:
        problems.append(
            f"{where}: alerts — оба ключа или ни одного "
            "(consecutive_failures/channel); задан только один")
    unknown = sorted(k for k in alerts if k not in ALERT_KEYS)
    if unknown:
        problems.append(
            f"{where}: alerts: неизвестные ключи (strict): {', '.join(unknown)}")
    if has_failures:
        failures = alerts["consecutive_failures"]
        if not _int_pos(failures):
            problems.append(
                f"{where}: alerts.consecutive_failures — целое >0, "
                f"получено {failures!r}")
    if has_channel:
        channel = alerts["channel"]
        if not isinstance(channel, str) or not channel.strip():
            problems.append(
                f"{where}: alerts.channel — непустая строка, получено {channel!r}")
    return problems


if __name__ == "__main__":  # ручная проверка: python3 scripts/sla_budgets.py <path>
    import sys

    if len(sys.argv) != 2:
        print("usage: sla_budgets.py <budgets.json>", file=sys.stderr)
        raise SystemExit(2)
    try:
        raw = load(sys.argv[1])
    except (OSError, ValueError) as exc:
        print(f"не читается/не разбирается: {exc}", file=sys.stderr)
        raise SystemExit(2)
    found = validate(raw)
    for line in found:
        print(f"- {line}")
    raise SystemExit(1 if found else 0)
