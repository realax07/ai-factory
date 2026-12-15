# TC-SLA-008 — Установка каркаса по --with-sla

- **Change:** sla-budgets-1
- Requirement: Шаблон SLA-бюджетов и установка каркаса (FR-4)
- Scenario: Установка каркаса по --with-sla
- **Трассировка:** FR-4 — openspec/changes/sla-budgets-1/specs/artifacts/spec.md
- **Тип:** позитивный
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (в корне — `scripts/factory_init.py`, `templates/sla.budgets.template.json`), Python 3.11+, git в PATH.

## Шаги

1. Подготовить целевой проект: `T=$(mktemp -d) && git init -q "$T/target"`.
2. Из корня клона фабрики выполнить:
   `python3 scripts/factory_init.py --target "$T/target" --name sla-demo --skip-plugin --skip-crons --with-sla`
3. Сверить budgets.json с шаблоном: `diff "$T/target/ops/sla/budgets.json" templates/sla.budgets.template.json; echo "diff_exit=$?"`.
4. Проверить скрипты: `test -f "$T/target/scripts/sla_budgets.py" && test -f "$T/target/scripts/sla_prober.py" && echo OK`.

## Ожидаемый результат

- Шаг 2: установка завершает SLA-шаги (budgets.json создан, валидатор и prober установлены);
  завершение процесса — с предупреждением post-init flow_check (`FACTORY-INIT ЗАВЕРШЕН
  С ПРЕДУПРЕЖДЕНИЯМИ`, exit=1: post-init flow_check красный по target=null — design D3,
  красные гейты до заведения чисел, штатно; автоматизатору — не assert exit==0); в stdout
  есть строка вида `ops/sla/budgets.json создан из шаблона (target=null: ...)`.
- Шаг 3: `diff_exit=0` — `<target>/ops/sla/budgets.json` равен шаблону (target = null, чисел SLA нет).
- Шаг 4: вывод `OK` — `sla_budgets.py` и `sla_prober.py` присутствуют в `scripts/` проекта.

## Тестовые данные

Целевой проект — пустой git-репозиторий (`git init`), имя проекта `sla-demo`. Флаги `--skip-plugin --skip-crons` отключают не-SLA шаги установки для изоляции проверки; на результат сценария они не влияют.
