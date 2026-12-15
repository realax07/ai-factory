# -*- coding: utf-8 -*-
"""sla-budgets-1, задача 2.1: SLA-гейты в scripts/flow_check.py.

Трассировка: FR-6..FR-9 (requirements sla-budgets-1), design D6/D7; сценарии
дельты deterministic-flow; M-2 (tier=loadtest проверяется гейтом, не
валидатором). Unit-тесты без TC-ID (раскладка J66: tests/unit — dev).

Сценарии (fixtures):
  битый tier / незаполненный target / availability tier=declared →
  SLA_BUDGETS_INVALID; пересечение сервисов в impact.md без блока ## SLA и
  блок без ID затронутых бюджетов → SLA_SECTION_MISSING; «конфликт» без
  правки budgets.json → FLOW-ERROR, с правкой — PASS; review-NNN без строки
  SLA: → SLA_REVIEW_MISSING, со строкой — PASS; поздний return отменяет
  старую строку; нет budgets.json (фабрика) / пустой services / чужая schema
  с пустым services → молчание (fallback I3); неразбираемый JSON —
  FLOW-ERROR (fallback не активирует); tier=loadtest без файла tests/** с
  loadtest в имени → SLA_BUDGETS_INVALID, с файлом — PASS, совпадение только
  по имени каталога не засчитывается (review-impl-001 #3); метрика не строка
  (unhashable) → SLA_BUDGETS_INVALID «не строка», не крэш (review-impl-001
  #1); нет пересечения — no-op; ключ SLA: ревью регистронезависим, значение —
  case-sensitive (review-impl-001 #2).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

FACTORY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FACTORY / "scripts"))

import flow_check as fc  # noqa: E402

VALID_BUDGETS = {
    "schema": "sla-budgets/1",
    "services": [
        {
            "id": "api",
            "probe": {"type": "http",
                      "url": "https://api.example.invalid/health",
                      "timeout_s": 2},
            "budgets": [
                {"metric": "availability",
                 "target": {"percent": 99.9, "window_days": 30},
                 "tier": "probe"},
                {"metric": "latency_p99_ms", "target": {"ms": 500},
                 "tier": "probe"},
            ],
            "alerts": {"consecutive_failures": 3,
                       "channel": "telegram:main"},
        }
    ],
}

SLA_BLOCK = """## SLA

- api/availability — соблюдается
- api/latency_p99_ms — соблюдается
"""

CHANGE_ID = "pkg-change"
PACKAGE_FILES = {
    "requirements.md": "# ТЗ\n\n- R1: что-то\n",
    "proposal.md": "# Предложение\n",
    "tasks.md": "- [ ] 1.1 [code][tests] задача\n",
    "sdd.md": "# SDD\n",
}


def write_budgets(repo: Path, data: object) -> None:
    dst = repo / "ops" / "sla" / "budgets.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(
        data if isinstance(data, str) else json.dumps(data, ensure_ascii=False),
        encoding="utf-8")


def make_repo(tmp_path: Path, *, budgets: object | None = None,
              impact: str = "Затрагивает api: обработчик запросов.\n",
              design: str | None = None,
              reviews: dict[str, str] | None = None,
              tests_files: dict[str, str] | None = None,
              change_id: str = CHANGE_ID) -> Path:
    """Fixture-репозиторий: активный change-пакет + (опц.) budgets.json.

    design без блока ## SLA, если design не задан; impact упоминает сервис
    api (пересечение непусто); reviews — {имя файла: доп. текст}.
    """
    repo = tmp_path / "repo"
    pkg = repo / "openspec" / "changes" / change_id
    pkg.mkdir(parents=True)
    for name, text in PACKAGE_FILES.items():
        (pkg / name).write_text(text, encoding="utf-8")
    (pkg / "impact.md").write_text(impact, encoding="utf-8")
    (pkg / "design.md").write_text(
        "# Дизайн\n\n" + (SLA_BLOCK if design is None else design),
        encoding="utf-8")
    if budgets is not None:
        write_budgets(repo, budgets)
    for name, text in (reviews or {}).items():
        rev = repo / "test-model" / "reviews" / change_id
        rev.mkdir(parents=True, exist_ok=True)
        (rev / name).write_text(
            "# Архитектурное ревью\n\n## Вердикт: approve\n\n" + text,
            encoding="utf-8")
    for name, text in (tests_files or {}).items():
        f = repo / "tests" / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
    return repo


def check_out(repo: Path, capsys) -> tuple[int, str]:
    rc = fc.check(repo)
    return rc, capsys.readouterr().out


def git_commit_all(repo: Path, message: str) -> None:
    """git-репо с базой origin/main (merge-base для конфликтной проверки)."""

    def run(*args: str) -> None:
        subprocess.run(["git", "-C", str(repo), *args], check=True,
                       capture_output=True)

    run("init", "-q")
    run("config", "user.email", "fixture@example.invalid")
    run("config", "user.name", "fixture")
    run("add", "-A")
    run("commit", "-q", "-m", message)
    run("branch", "origin/main")


# --- SLA_BUDGETS_INVALID (FR-6) ----------------------------------------------

def broken_tier_budgets() -> dict:
    data = json.loads(json.dumps(VALID_BUDGETS))
    data["services"][0]["budgets"][0]["tier"] = "measurement"
    return data


def no_target_budgets() -> dict:
    data = json.loads(json.dumps(VALID_BUDGETS))
    data["services"][0]["budgets"][1]["target"] = None
    return data


def availability_declared_budgets() -> dict:
    data = json.loads(json.dumps(VALID_BUDGETS))
    data["services"][0]["budgets"][0]["tier"] = "declared"
    return data


def loadtest_budgets() -> dict:
    data = json.loads(json.dumps(VALID_BUDGETS))
    data["services"][0]["budgets"].append(
        {"metric": "throughput", "target": {"rps": 500}, "tier": "loadtest"})
    return data


def non_string_metric_budgets() -> dict:
    """Метрика-словарь (unhashable из JSON): валидатор обязан вернуть
    проблему «не строка», а не упасть TypeError (review-impl-001 #1)."""
    data = json.loads(json.dumps(VALID_BUDGETS))
    data["services"][0]["budgets"][1]["metric"] = {"nested": "dict"}
    return data


@pytest.mark.parametrize("budgets_fixture, needle", [
    (broken_tier_budgets(), "вне перечня"),
    (no_target_budgets(), "target не задан"),
    (availability_declared_budgets(), "не сочетается с tier declared"),
    (non_string_metric_budgets(), "не строка"),
])
def test_sla_budgets_invalid(tmp_path, capsys, budgets_fixture, needle) -> None:
    """FR-6: нарушение схемы → FLOW-ERROR SLA_BUDGETS_INVALID."""
    repo = make_repo(tmp_path, budgets=budgets_fixture)
    rc, out = check_out(repo, capsys)
    assert rc == 1
    assert "SLA_BUDGETS_INVALID" in out
    assert needle in out


def test_unparseable_json_flow_error(tmp_path, capsys) -> None:
    """Неразбираемый JSON — FLOW-ERROR; fallback I3 его НЕ активирует
    (design D7: молчание — только нет файла или пустой services)."""
    repo = make_repo(tmp_path, budgets="{ схема битая ")
    rc, out = check_out(repo, capsys)
    assert rc == 1
    assert "SLA_BUDGETS_INVALID" in out and "не разбирается" in out


def test_loadtest_without_scenario_file(tmp_path, capsys) -> None:
    """M-2: tier=loadtest без файла tests/** с loadtest в имени →
    SLA_BUDGETS_INVALID (проверку делает гейт, не валидатор)."""
    repo = make_repo(tmp_path, budgets=loadtest_budgets())
    rc, out = check_out(repo, capsys)
    assert rc == 1
    assert "SLA_BUDGETS_INVALID" in out and "loadtest" in out


def test_loadtest_with_scenario_file_passes(tmp_path, capsys) -> None:
    """M-2: файл tests/loadtest/loadtest_scenario.py (loadtest в имени
    файла) закрывает требование — PASS."""
    design = ("# Дизайн\n\n## SLA\n\n- api/availability — соблюдается\n"
              "- api/latency_p99_ms — соблюдается\n"
              "- api/throughput — соблюдается\n")
    repo = make_repo(tmp_path, budgets=loadtest_budgets(), design=design,
                     tests_files={"loadtest/loadtest_scenario.py":
                                  "# сценарий НТ\n"})
    rc, out = check_out(repo, capsys)
    assert rc == 0
    assert "SLA_" not in out


def test_loadtest_only_in_dirname_does_not_count(tmp_path, capsys) -> None:
    """«loadtest» только в имени каталога (tests/loadtest/scenario.py),
    но не в имени файла — сценарий не засчитан: спека — «файл с loadtest
    в имени» (review-impl-001 #3: поиск сужен к basename)."""
    repo = make_repo(tmp_path, budgets=loadtest_budgets(),
                     tests_files={"loadtest/scenario.py": "# сценарий НТ\n"})
    rc, out = check_out(repo, capsys)
    assert rc == 1
    assert "SLA_BUDGETS_INVALID" in out and "loadtest" in out


def test_valid_budgets_pass(tmp_path, capsys) -> None:
    """Валидный budgets.json + трассировка в design → PASS."""
    repo = make_repo(tmp_path, budgets=VALID_BUDGETS)
    rc, out = check_out(repo, capsys)
    assert rc == 0
    assert "SLA_" not in out


# --- SLA_SECTION_MISSING (FR-7) ----------------------------------------------

def test_intersection_without_sla_block(tmp_path, capsys) -> None:
    """impact.md упоминает сервис, design без блока ## SLA →
    SLA_SECTION_MISSING «нет блока»."""
    repo = make_repo(tmp_path, budgets=VALID_BUDGETS,
                     design="# Дизайн\n\nБез SLA.\n")
    rc, out = check_out(repo, capsys)
    assert rc == 1
    assert "SLA_SECTION_MISSING" in out and "нет блока ## SLA" in out


def test_block_without_affected_budget_ids(tmp_path, capsys) -> None:
    """Блок ## SLA есть, но ID затронутых бюджетов не трассированы."""
    repo = make_repo(tmp_path, budgets=VALID_BUDGETS,
                     design="# Дизайн\n\n## SLA\n\n- api/availability — соблюдается\n")
    rc, out = check_out(repo, capsys)
    assert rc == 1
    assert "SLA_SECTION_MISSING" in out and "нет трассировки" in out
    assert "api/latency_p99_ms" in out


def test_conflict_without_budgets_edit(tmp_path, capsys) -> None:
    """Статус «конфликт», но дифф пакета не правит budgets.json —
    FLOW-ERROR (FR-7: пересмотр SLA обязан изменить машинный артефакт)."""
    design = ("# Дизайн\n\n## SLA\n\n- api/availability — конфликт\n"
              "- api/latency_p99_ms — соблюдается\n")
    repo = make_repo(tmp_path, budgets=VALID_BUDGETS, design=design)
    git_commit_all(repo, "base")
    rc, out = check_out(repo, capsys)
    assert rc == 1
    assert "SLA_SECTION_MISSING" in out and "конфликт" in out
    assert "не правит" in out


def test_conflict_with_budgets_edit_passes(tmp_path, capsys) -> None:
    """«Конфликт» с правкой budgets.json в диффе пакета — PASS."""
    design = ("# Дизайн\n\n## SLA\n\n- api/availability — конфликт\n"
              "- api/latency_p99_ms — соблюдается\n")
    repo = make_repo(tmp_path, budgets=VALID_BUDGETS, design=design)
    git_commit_all(repo, "base")
    changed = json.loads(json.dumps(VALID_BUDGETS))
    changed["services"][0]["budgets"][0]["target"]["percent"] = 99.0
    write_budgets(repo, changed)
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True,
                   capture_output=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "fix"],
                   check=True, capture_output=True)
    rc, out = check_out(repo, capsys)
    assert rc == 0
    assert "SLA_" not in out


def test_conflict_fail_closed_on_git_failure(tmp_path, capsys) -> None:
    """NFR-5: базу сравнения определить нельзя — FLOW-ERROR, не молчание."""
    design = ("# Дизайн\n\n## SLA\n\n- api/availability — конфликт\n"
              "- api/latency_p99_ms — соблюдается\n")
    repo = make_repo(tmp_path, budgets=VALID_BUDGETS, design=design)
    git_commit_all(repo, "base")
    subprocess.run(["git", "-C", str(repo), "branch", "-D", "origin/main"],
                   check=True, capture_output=True)  # базы нет
    rc, out = check_out(repo, capsys)
    assert rc == 1
    assert "SLA_SECTION_MISSING" in out and "не определил базу" in out


def test_no_intersection_noop(tmp_path, capsys) -> None:
    """impact.md не упоминает сервисы из budgets.json → no-op (FR-7)."""
    repo = make_repo(tmp_path, budgets=VALID_BUDGETS,
                     impact="Затрагивает только фронтенд-кнопку.\n",
                     design="# Дизайн\n\nБез SLA.\n")
    rc, out = check_out(repo, capsys)
    assert rc == 0
    assert "SLA_" not in out


# --- SLA_REVIEW_MISSING (FR-8) ------------------------------------------------

def test_review_without_sla_line(tmp_path, capsys) -> None:
    """Ревью есть, строки SLA: нет → SLA_REVIEW_MISSING."""
    repo = make_repo(tmp_path, budgets=VALID_BUDGETS,
                     reviews={"review-001-architecture.md":
                              "Замечаний нет.\n"})
    rc, out = check_out(repo, capsys)
    assert rc == 1
    assert "SLA_REVIEW_MISSING" in out
    assert "review-001-architecture.md" in out


def test_review_with_sla_line_passes(tmp_path, capsys) -> None:
    """Строка `SLA: n/a — конфликтов не найдено` закрывает требование."""
    repo = make_repo(tmp_path, budgets=VALID_BUDGETS,
                     reviews={"review-001-architecture.md":
                              "Замечаний нет.\nSLA: n/a — конфликтов не найдено\n"})
    rc, out = check_out(repo, capsys)
    assert rc == 0
    assert "SLA_" not in out


def test_late_return_cancels_old_sla_line(tmp_path, capsys) -> None:
    """Поздний return (review-002 без строки SLA) отменяет старую строку:
    смотрится только актуальная итерация (max NNN)."""
    repo = make_repo(tmp_path, budgets=VALID_BUDGETS, reviews={
        "review-001-architecture.md": "SLA: проверено\n",
        "review-002-architecture.md": "Return: переделать.\n",
    })
    rc, out = check_out(repo, capsys)
    assert rc == 1
    assert "SLA_REVIEW_MISSING" in out and "review-002-architecture.md" in out


def test_review_key_case_insensitive(tmp_path, capsys) -> None:
    """Ключ SLA: — регистронезависим (design D6): `sLa: проверено`
    проходит."""
    repo = make_repo(tmp_path, budgets=VALID_BUDGETS,
                     reviews={"review-001-architecture.md": "sLa: проверено\n"})
    rc, out = check_out(repo, capsys)
    assert rc == 0
    assert "SLA_" not in out


def test_review_value_case_sensitive(tmp_path, capsys) -> None:
    """Значение строки SLA — case-sensitive (design D6: регистро-
    независимый только ключ; review-impl-001 #2): `SLA: ПРОВЕРЕНО` —
    не вердикт, FLOW-ERROR."""
    repo = make_repo(tmp_path, budgets=VALID_BUDGETS,
                     reviews={"review-001-architecture.md":
                              "SLA: ПРОВЕРЕНО\n"})
    rc, out = check_out(repo, capsys)
    assert rc == 1
    assert "SLA_REVIEW_MISSING" in out


def test_review_absent_noop(tmp_path, capsys) -> None:
    """Architecture-ревью нет вовсе → no-op (порядок держат ворота арх.)."""
    repo = make_repo(tmp_path, budgets=VALID_BUDGETS)  # reviews не создаем
    rc, out = check_out(repo, capsys)
    assert rc == 0
    assert "SLA_REVIEW_MISSING" not in out


# --- Fallback I3 (FR-9): молчание ---------------------------------------------

def test_no_budgets_file_silent(tmp_path, capsys) -> None:
    """Нет ops/sla/budgets.json — все SLA-правила молчат (фабрика)."""
    repo = make_repo(tmp_path)  # budgets=None; design без блока — неважно
    rc, out = check_out(repo, capsys)
    assert rc == 0
    assert "SLA_" not in out


def test_factory_repo_silent(tmp_path, capsys) -> None:
    """Фабрика (активный пакет, impact упоминает api, design без блока,
    budgets.json нет) — молчание SLA-правил, ворота OK."""
    repo = make_repo(tmp_path, design="# Дизайн\n\nБез SLA.\n")
    rc, out = check_out(repo, capsys)
    assert rc == 0
    assert "SLA_" not in out


@pytest.mark.parametrize("budgets_fixture", [
    {"schema": "sla-budgets/1", "services": []},
    {"schema": "other/9", "services": []},
    {"schema": "other/9", "services": {}},
])
def test_empty_services_silent(tmp_path, capsys, budgets_fixture) -> None:
    """services пуст/отсутствует/не список — fallback I3: молчание, даже при
    чужой schema (design D7: приоритет fallback над валидацией)."""
    repo = make_repo(tmp_path, budgets=budgets_fixture,
                     design="# Дизайн\n\nБез SLA.\n")
    rc, out = check_out(repo, capsys)
    assert rc == 0
    assert "SLA_" not in out


def test_validator_missing_fail_closed(tmp_path, capsys, monkeypatch) -> None:
    """budgets.json есть, валидатор недоступен — fail-closed
    SLA_BUDGETS_INVALID (NFR-5), не молчание. Реальная загрузка — соседний
    файл sla_budgets.py (design D4);Branch None эмулируем monkeypatch'ем
    (файл ставится только с --with-sla — спека artifacts)."""
    repo = make_repo(tmp_path, budgets=VALID_BUDGETS)
    module = fc._load_sla_validator()
    assert module is not None and callable(module.validate)  # сосед на месте
    assert fc._load_sla_validator(tmp_path / "empty") is None  # нет файла
    monkeypatch.setattr(fc, "_load_sla_validator", lambda: None)
    rc, out = check_out(repo, capsys)
    assert rc == 1
    assert "SLA_BUDGETS_INVALID" in out and "не найден" in out


# --- живая фабрика (критерий задач 2.1) ----------------------------------------

def test_factory_flow_check_ok_and_silent(capsys) -> None:
    """python3 scripts/flow_check.py . на фабрике — OK (нет budgets.json)."""
    proc = subprocess.run(
        [sys.executable, str(FACTORY / "scripts" / "flow_check.py"), "."],
        cwd=str(FACTORY), capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "SLA_" not in proc.stdout
