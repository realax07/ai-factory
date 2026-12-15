# -*- coding: utf-8 -*-
"""sla-budgets-1, задача 1.3: factory_init --with-sla (design D3, M-4).

Трассировка: дельта artifacts (factory_init --with-sla), FR-4; сценарий
«Повторный прогон не затирает числа Заказчика». Unit-тесты без TC-ID
(раскладка J66: tests/unit — dev).

Сценарии:
  --with-sla: ops/sla/budgets.json равен шаблону, sla_budgets.py и
  sla_prober.py присутствуют; post-init flow_check на незаполненном шаблоне
  красен (SLA_BUDGETS_INVALID) — это ожидаемое поведение init с --with-sla
  (design D3: механизм гарантии «SLA учтен»), init завершается с
  предупреждениями (exit 1);
  без флага — SLA-файлы не ставятся;
  повторный прогон --with-sla --force: budgets.json НЕ перезаписывается
  (числа Заказчика — данные проекта), скрипты обновляются (правка
  проекта затирается содержимым фабрики);
  --help показывает --with-sla.

Шаблон templates/sla.budgets.template.json лежит вне зоны dev (zone-guard,
дефект делегации — см. отчет impl): полный сценарий --with-sla активируется,
когда ПМ положит файл (skipif, как в test_sla_budgets_schema.py).
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

FACTORY = Path(__file__).resolve().parents[2]
INIT = FACTORY / "scripts" / "factory_init.py"
TEMPLATE = FACTORY / "templates" / "sla.budgets.template.json"
TEMPLATE_PENDING = "шаблон templates/** вне зоны dev (zone-guard) — файл ставит ПМ (дефект делегации, см. отчет impl-стадии)"


def git_init(target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", str(target)], check=True,
                   capture_output=True)


def run_init(target: Path, *extra: str) -> subprocess.CompletedProcess:
    # Graceful-деградация без openspec в CI (канон test_gate_harness): в PATH
    # подкладывается стаб, печатающий версию — env-проверка init проходит,
    # J53-семантика («CLI найден») не искажается.
    env = os.environ.copy()
    shim = target.parent / "openspec-shim"
    shim.mkdir(exist_ok=True)
    exe = shim / "openspec"
    if not exe.exists():
        exe.write_text("#!/bin/sh\necho 2.1.0\n", encoding="utf-8")
        exe.chmod(0o755)
    env["PATH"] = f"{shim}{os.pathsep}{env['PATH']}"
    return subprocess.run(
        [sys.executable, str(INIT), "--target", str(target),
         "--name", "SLA Test Project", "--skip-plugin", "--skip-crons", *extra],
        capture_output=True, text=True, timeout=300, env=env)


def filled_budgets() -> str:
    """Числа Заказчика (валидный файл) — что init обязан сохранить."""
    return ('{"schema": "sla-budgets/1", "services": [{"id": "app", '
            '"probe": {"type": "http", "url": "https://app.invalid/health", '
            '"timeout_s": 2}, "budgets": [{"metric": "availability", '
            '"target": {"percent": 99.5, "window_days": 30}, "tier": "probe"}]}]}')


def test_help_shows_with_sla() -> None:
    proc = subprocess.run([sys.executable, str(INIT), "--help"],
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0
    assert "--with-sla" in proc.stdout


def test_without_flag_no_sla_files(tmp_path) -> None:
    """Без --with-sla SLA-файлы не ставятся (спека artifacts)."""
    target = tmp_path / "proj"
    git_init(target)
    proc = run_init(target)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert not (target / "ops" / "sla" / "budgets.json").exists()
    assert not (target / "scripts" / "sla_budgets.py").exists()
    assert not (target / "scripts" / "sla_prober.py").exists()
    assert "SLA_" not in proc.stdout


@pytest.mark.skipif(not TEMPLATE.is_file(), reason=TEMPLATE_PENDING)
def test_with_sla_installs_skeleton(tmp_path) -> None:
    """--with-sla: budgets.json == шаблон, валидатор и prober на месте;
    post-init flow_check красен на незаполненном шаблоне (design D3) →
    init завершается с предупреждениями (exit 1)."""
    target = tmp_path / "proj"
    git_init(target)
    proc = run_init(target, "--with-sla")
    assert (target / "ops" / "sla" / "budgets.json").is_file()
    assert (target / "scripts" / "sla_budgets.py").is_file()
    assert (target / "scripts" / "sla_prober.py").is_file()
    assert ((target / "ops" / "sla" / "budgets.json")
            .read_bytes() == TEMPLATE.read_bytes())
    # незаполненный шаблон не проходит ворота — это механизм гарантии D3
    assert proc.returncode == 1, proc.stdout
    assert "SLA_BUDGETS_INVALID" in proc.stdout


@pytest.mark.skipif(not TEMPLATE.is_file(), reason=TEMPLATE_PENDING)
def test_rerun_keeps_customer_numbers_updates_scripts(tmp_path) -> None:
    """Повторный прогон --with-sla --force: числа Заказчика не затираются,
    скрипты обновляются (правка проекта затирается кодом фабрики)."""
    target = tmp_path / "proj"
    git_init(target)
    first = run_init(target, "--with-sla")
    assert first.returncode == 1  # красный пост-гейт на шаблоне (D3)
    budgets = target / "ops" / "sla" / "budgets.json"
    budgets.write_text(filled_budgets(), encoding="utf-8")
    # правим копию скрипта — re-run --force обязан вернуть код фабрики
    validator = target / "scripts" / "sla_budgets.py"
    validator.write_text(validator.read_text(encoding="utf-8")
                         + "\n# drift: правка проекта\n", encoding="utf-8")
    proc = run_init(target, "--with-sla", "--force")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert budgets.read_text(encoding="utf-8") == filled_budgets()
    assert "НЕ перезаписан" in proc.stdout
    assert "drift: правка проекта" not in validator.read_text(encoding="utf-8")
