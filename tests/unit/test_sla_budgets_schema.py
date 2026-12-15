# -*- coding: utf-8 -*-
"""sla-budgets-1, задача 1.1: валидатор схемы sla-budgets/1 (scripts/sla_budgets.py).

Трассировка: R1 (requirements sla-budgets-1), FR-1..FR-3, design D1/D2 (M-3).
Unit-тесты без TC-ID (раскладка J66: tests/unit — dev, без кейсов).

Сценарии (fixtures таблицей — tasks.md 1.1):
  - валидный файл (design D1) → [] и ID api/availability, api/latency_p99_ms;
  - бюджет без target (null и отсутствие ключа) → «target не задан» (FR-3);
  - availability tier=declared → вне матрицы D2;
  - backup_rpo_h tier=drill → OK;
  - дубликат метрики в сервисе → «дубликат метрики» (FR-1);
  - битый tier («measurement») → вне перечня;
  - probe при tier=probe отсутствует → проблема;
  - throughput с tier=probe (M-3) → probe — только availability/latency;
  - шаблон templates/sla.budgets.template.json: JSON грузится, validate
    возвращает проблемы target (незаполненный не проходит, FR-4).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

FACTORY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FACTORY / "scripts"))

import sla_budgets as sb  # noqa: E402


def service(**overrides) -> dict:
    """Валидный сервис (design D1) с переопределениями."""
    svc = {
        "id": "api",
        "probe": {"type": "http", "url": "https://api.example.invalid/health",
                  "timeout_s": 2},
        "budgets": [
            {"metric": "availability",
             "target": {"percent": 99.9, "window_days": 30}, "tier": "probe"},
            {"metric": "latency_p99_ms", "target": {"ms": 500},
             "tier": "probe"},
        ],
        "alerts": {"consecutive_failures": 3, "channel": "telegram:main"},
    }
    svc.update(overrides)
    return svc


def budgets(*services) -> dict:
    return {"schema": "sla-budgets/1", "services": list(services)}


# --- валидные сценарии -------------------------------------------------------

def test_valid_d1_example_is_clean() -> None:
    """Валидный файл (design D1) — [] (R1, FR-1..FR-3 соблюдены)."""
    assert sb.validate(budgets(service())) == []


def test_rpo_drill_is_valid() -> None:
    """backup_rpo_h с tier=drill — валидно (матрица D2)."""
    svc = service(budgets=[
        {"metric": "backup_rpo_h", "target": {"hours": 24}, "tier": "drill"}])
    del svc["probe"], svc["alerts"]
    assert sb.validate(budgets(svc)) == []


def test_budget_id_is_deterministic() -> None:
    """ID бюджета — детерминированное `<service_id>/<metric>` (FR-1)."""
    assert sb.budget_id("api", "availability") == "api/availability"


def test_validate_is_deterministic() -> None:
    """NFR-3: validate — чистая функция, повторный вызов тот же результат."""
    data = budgets(service())
    assert sb.validate(data) == sb.validate(data)


def test_probe_service_without_probe_key_ok_when_no_probe_tier() -> None:
    """Сервис без probe допустим, если нет бюджета tier=probe."""
    svc = service(budgets=[
        {"metric": "throughput", "target": {"rps": 100}, "tier": "ci-smoke"}])
    del svc["probe"], svc["alerts"]
    assert sb.validate(budgets(svc)) == []


# --- матрица D2 и перечни ----------------------------------------------------

def test_availability_tier_declared_invalid() -> None:
    """availability с tier=declared — вне матрицы (только probe)."""
    svc = service(budgets=[
        {"metric": "availability",
         "target": {"percent": 99.9, "window_days": 30}, "tier": "declared"}])
    problems = sb.validate(budgets(svc))
    assert any("не сочетается с tier declared" in p for p in problems)


def test_broken_tier_invalid() -> None:
    """tier «measurement» — вне перечня (FR-2)."""
    svc = service(budgets=[
        {"metric": "availability",
         "target": {"percent": 99.9, "window_days": 30},
         "tier": "measurement"}])
    problems = sb.validate(budgets(svc))
    assert any("вне перечня" in p for p in problems)


def test_throughput_tier_probe_invalid_m3() -> None:
    """M-3: throughput с tier=probe — probe только availability/latency."""
    svc = service(budgets=[
        {"metric": "throughput", "target": {"rps": 100}, "tier": "probe"}])
    problems = sb.validate(budgets(svc))
    assert any("не сочетается с tier probe" in p for p in problems)


def test_unknown_metric_invalid() -> None:
    """Метрика вне перечня — проблема (strict, design D1)."""
    svc = service(budgets=[
        {"metric": "freshness_s", "target": {"seconds": 60}, "tier": "drill"}])
    problems = sb.validate(budgets(svc))
    assert any("неизвестна" in p for p in problems)


@pytest.mark.parametrize("metric", [
    {"nested": "dict"},
    ["list", "metric"],
    42,
])
def test_non_string_metric_is_problem_not_crash(metric) -> None:
    """Метрика не строка (в т.ч. unhashable dict/list из JSON) — проблема
    в списке, а не TypeError: иначе гейт теряет формат FLOW-ERROR, prober
    возвращает ложный «алертный» exit 1 (review-impl-001 #1, NFR-5)."""
    svc = service(budgets=[
        {"metric": metric, "target": {"ms": 100}, "tier": "probe"}])
    problems = sb.validate(budgets(svc))
    assert any("не строка" in p for p in problems)


def test_non_string_metric_target_not_checked() -> None:
    """При нестроковой метрике target-границы не проверяются (некому:
    ключи target неизвестны) — только проблема о самой метрике."""
    svc = service(budgets=[
        {"metric": {"nested": "dict"}, "target": "мусор", "tier": "probe"}])
    problems = sb.validate(budgets(svc))
    assert any("не строка" in p for p in problems)
    assert not any("target метрики" in p for p in problems)


# --- target (FR-2, FR-3) -----------------------------------------------------

@pytest.mark.parametrize("target", [
    None,
    {"percent": 99.9},  # нет window_days
])
def test_missing_target_invalid(target) -> None:
    """target null или без ключей — «target не задан»/без ключей (FR-3)."""
    svc = service(budgets=[
        {"metric": "availability", "target": target, "tier": "probe"}])
    problems = sb.validate(budgets(svc))
    assert any("target" in p for p in problems)


def test_absent_target_key_invalid() -> None:
    """Отсутствие ключа target — то же «никаких дефолтных чисел» (FR-3)."""
    svc = service(budgets=[{"metric": "latency_p99_ms", "tier": "probe"}])
    problems = sb.validate(budgets(svc))
    assert any("target не задан" in p for p in problems)


def test_percent_out_of_bounds_invalid() -> None:
    """target.percent — число 0<x<=100."""
    for bad in (0, 100.5, -1):
        svc = service(budgets=[
            {"metric": "availability",
             "target": {"percent": bad, "window_days": 30}, "tier": "probe"}])
        problems = sb.validate(budgets(svc))
        assert any("target.percent" in p for p in problems), bad


def test_window_days_must_be_int() -> None:
    """target.window_days — целое >0 (строка и float — нет)."""
    for bad in ("30", 30.5, 0, True):
        svc = service(budgets=[
            {"metric": "availability",
             "target": {"percent": 99.9, "window_days": bad}, "tier": "probe"}])
        problems = sb.validate(budgets(svc))
        assert any("window_days" in p for p in problems), bad


def test_ms_target_zero_invalid() -> None:
    """target.ms — число >0 (ноль — нет)."""
    svc = service(budgets=[
        {"metric": "latency_p99_ms", "target": {"ms": 0}, "tier": "probe"}])
    problems = sb.validate(budgets(svc))
    assert any("target.ms" in p for p in problems)


# --- структура сервисов и strict --------------------------------------------

def test_duplicate_metric_invalid() -> None:
    """Дубликат метрики в сервисе — «дубликат метрики» (FR-1)."""
    svc = service(budgets=[
        {"metric": "latency_p99_ms", "target": {"ms": 500}, "tier": "probe"},
        {"metric": "latency_p99_ms", "target": {"ms": 300}, "tier": "probe"},
    ])
    problems = sb.validate(budgets(svc))
    assert any("дубликат метрики" in p for p in problems)


def test_duplicate_service_id_invalid() -> None:
    """Дубликат id сервиса ломает детерминизм ID бюджета."""
    problems = sb.validate(budgets(service(), service()))
    assert any("дубликат id сервиса" in p for p in problems)


def test_empty_budgets_invalid() -> None:
    """budgets — непустой список обязателен (FR-1)."""
    problems = sb.validate(budgets(service(budgets=[])))
    assert any("непустой список обязателен" in p for p in problems)


def test_service_id_must_be_slug() -> None:
    """id — slug [a-z0-9][a-z0-9_-]* (FR-1)."""
    for bad in ("API", "-api", "api v2", "", 42):
        problems = sb.validate(budgets(service(id=bad)))
        assert any("не slug" in p for p in problems), bad


def test_strict_unknown_service_key() -> None:
    """Неизвестные ключи сервиса запрещены (strict)."""
    problems = sb.validate(budgets(service(extra_key=1)))
    assert any("неизвестные ключи сервиса" in p for p in problems)


def test_strict_unknown_budget_key() -> None:
    """Неизвестные ключи бюджета запрещены (strict)."""
    svc = service(budgets=[
        {"metric": "latency_p99_ms", "target": {"ms": 500},
         "tier": "probe", "owner": "team"}])
    problems = sb.validate(budgets(svc))
    assert any("неизвестные ключи бюджета" in p for p in problems)


def test_foreign_schema_invalid() -> None:
    """Чужая schema (при непустом services) — проблема."""
    problems = sb.validate({"schema": "sla-budgets/2",
                            "services": [service()]})
    assert any("ожидалась 'sla-budgets/1'" in p for p in problems)


def test_missing_services_key() -> None:
    """Нет ключа services — проблема (структура D1)."""
    problems = sb.validate({"schema": "sla-budgets/1"})
    assert any("нет ключа services" in p for p in problems)


def test_services_not_a_list() -> None:
    """services не список — проблема."""
    problems = sb.validate({"schema": "sla-budgets/1", "services": {}})
    assert any("services — не список" in p for p in problems)


def test_root_not_dict() -> None:
    """Корень не словарь — одна понятная проблема."""
    assert sb.validate([1, 2]) == ["root: budgets.json — не словарь"]


# --- probe (design D1) -------------------------------------------------------

def test_probe_required_for_probe_tier() -> None:
    """Сервис с бюджетом tier=probe без probe — проблема."""
    svc = service()
    del svc["probe"]
    problems = sb.validate(budgets(svc))
    assert any("нет probe" in p for p in problems)


def test_probe_http_requires_url() -> None:
    """probe типа http без url — проблема; url="" — тоже."""
    for bad in ({"type": "http", "timeout_s": 2},
                {"type": "http", "url": "", "timeout_s": 2}):
        svc = service(probe=bad)
        problems = sb.validate(budgets(svc))
        assert any("http без url" in p for p in problems), bad


def test_probe_tcp_requires_host_and_port() -> None:
    """probe типа tcp: host + порт 1-65535."""
    svc = service(probe={"type": "tcp", "timeout_s": 2})
    problems = sb.validate(budgets(svc))
    assert any("tcp без host" in p for p in problems)
    svc = service(probe={"type": "tcp", "host": "db", "port": 70000,
                         "timeout_s": 2})
    problems = sb.validate(budgets(svc))
    assert any("probe.port" in p for p in problems)


def test_probe_timeout_must_be_positive() -> None:
    """probe.timeout_s — число >0."""
    svc = service(probe={"type": "http", "url": "https://x.invalid",
                         "timeout_s": 0})
    problems = sb.validate(budgets(svc))
    assert any("probe.timeout_s" in p for p in problems)


def test_probe_unknown_type_invalid() -> None:
    """probe.type вне http|tcp — проблема."""
    svc = service(probe={"type": "grpc", "timeout_s": 2})
    problems = sb.validate(budgets(svc))
    assert any("вне перечня http|tcp" in p for p in problems)


def test_probe_strict_unknown_key() -> None:
    """Неизвестный ключ probe запрещен (strict)."""
    svc = service(probe={"type": "http", "url": "https://x.invalid",
                         "timeout_s": 2, "method": "HEAD"})
    problems = sb.validate(budgets(svc))
    assert any("probe: неизвестные ключи" in p for p in problems)


# --- alerts (design D1) ------------------------------------------------------

def test_alerts_need_both_keys() -> None:
    """alerts — оба ключа или ни одного."""
    svc = service(alerts={"channel": "telegram:main"})
    problems = sb.validate(budgets(svc))
    assert any("оба ключа или ни одного" in p for p in problems)


def test_alerts_absent_is_ok() -> None:
    """Без alerts (или пустой словарь) — валидно."""
    svc = service()
    del svc["alerts"]
    assert sb.validate(budgets(svc)) == []
    svc = service(alerts={})
    assert sb.validate(budgets(svc)) == []


def test_alerts_failures_must_be_int() -> None:
    """alerts.consecutive_failures — целое >0."""
    svc = service(alerts={"consecutive_failures": 0,
                          "channel": "telegram:main"})
    problems = sb.validate(budgets(svc))
    assert any("consecutive_failures" in p for p in problems)


# --- load() и шаблон (FR-4, задача 1.2) --------------------------------------

def test_load_broken_json_raises_value_error() -> None:
    """load() на неразбираемом JSON — ValueError (решает вызывающий)."""
    with pytest.raises(ValueError):
        sb.load(str(FACTORY / "scripts" / "sla_budgets.py"))


TEMPLATE = FACTORY / "templates" / "sla.budgets.template.json"
TEMPLATE_PENDING = "шаблон templates/** вне зоны dev (zone-guard) — файл ставит ПМ (дефект делегации, см. отчет impl-стадии)"


@pytest.mark.skipif(not TEMPLATE.is_file(), reason=TEMPLATE_PENDING)
def test_template_loads_and_fails_validation() -> None:
    """Шаблон (target=null) — валидный JSON, но validate находит проблемы
    target: незаполненный шаблон не проходит валидацию (FR-4, design D3)."""
    data = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    problems = sb.validate(data)
    assert problems, "незаполненный шаблон обязан не проходить валидацию"
    target_problems = [p for p in problems if "target" in p]
    assert len(target_problems) == len(problems), (
        "в шаблоне не должно быть иных проблем, кроме незаполненных target")
    # примеры шаблона соблюдают матрицу D2: у каждой проблемы виноват только
    # null-target, метрики и tier корректны
    assert all("target не задан" in p for p in problems)
