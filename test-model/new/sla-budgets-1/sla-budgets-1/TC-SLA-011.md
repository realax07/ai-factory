# TC-SLA-011 — Без --with-sla SLA-файлы не ставятся

- **Change:** sla-budgets-1
- Requirement: Шаблон SLA-бюджетов и установка каркаса (FR-4)
- Scenario: Без --with-sla SLA-файлы не ставятся
- **Трассировка:** FR-4 — openspec/changes/sla-budgets-1/specs/artifacts/spec.md
- **Тип:** негативный (проверка отсутствия)
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (`scripts/factory_init.py`), Python 3.11+, git в PATH.

## Шаги

1. Подготовить целевой проект: `T=$(mktemp -d) && git init -q "$T/target"`.
2. Из корня клона фабрики выполнить установку БЕЗ флага:
   `python3 scripts/factory_init.py --target "$T/target" --name sla-demo --skip-plugin --skip-crons`
3. Проверить отсутствие SLA-файлов:
   `test ! -e "$T/target/ops/sla/budgets.json" && test ! -e "$T/target/scripts/sla_budgets.py" && test ! -e "$T/target/scripts/sla_prober.py" && echo ABSENT`
4. Убедиться, что в stdout шага 2 нет строк про `budgets.json`, `sla_budgets.py`, `sla_prober.py` (шаг установки каркаса не выполнялся).

## Ожидаемый результат

- Шаг 2: установка завершается без ошибок; в каталоге `ops/sla/` проекта нет budgets.json.
- Шаг 3: вывод `ABSENT` — в целевом проекте нет `ops/sla/budgets.json`, `sla_budgets.py`, `sla_prober.py`.
- Шаг 4: упоминаний SLA-файлов в stdout нет.

## Тестовые данные

Целевой проект — пустой git-репозиторий (`git init`), имя проекта `sla-demo`; флаг `--with-sla` не передается.
