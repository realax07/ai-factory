# TC-SLA-007 — Сценарий НТ отсутствует при tier loadtest

- **Change:** sla-budgets-1
- Requirement: Модель доказательных уровней бюджета (FR-2)
- Scenario: Сценарий НТ отсутствует при tier loadtest
- **Трассировка:** FR-2, FR-6 — openspec/changes/sla-budgets-1/specs/artifacts/spec.md
- **Тип:** негативный
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (в `scripts/` лежат `flow_check.py` и `sla_budgets.py`), Python 3.11+, git в PATH.
- Fixture-репозиторий из раздела «Тестовые данные» создан в `$T/repo` (valid budgets.json, бюджет tier=loadtest; каталог `tests/` без файлов с `loadtest` в имени).

## Шаги

1. Подготовить fixture-репозиторий: выполнить скрипт подготовки из раздела «Тестовые данные».
2. Из корня клона фабрики выполнить:
   `python3 scripts/flow_check.py "$T/repo" > "$T/fc.out" 2>&1; echo "exit=$?"; grep -c "SLA_BUDGETS_INVALID" "$T/fc.out"`
3. Убедиться, что строка ошибки называет причину: бюджет tier loadtest без файла-сценария НТ (подстрока `файл-сценарий НТ`).
4. Повторить шаг 2 второй раз на неизменном репозитории (NFR-3, детерминизм) и сравнить вывод `fc.out`.

## Ожидаемый результат

- Шаг 2: `exit=1` (FLOW-ERROR), счетчик `SLA_BUDGETS_INVALID` >= 1.
- Шаг 3: в строке `SLA_BUDGETS_INVALID: ops/sla/budgets.json — ...` есть подстрока вида
  `api/throughput: tier loadtest без файла-сценария НТ — нет файла tests/** с loadtest в имени ...` —
  заявленный уровень доказательства не подкреплен файлом-сценарием НТ.
- Шаг 4: вывод идентичен шагу 2.

## Тестовые данные

```bash
T=$(mktemp -d)
R="$T/repo"; P="$R/openspec/changes/sla-demo"
mkdir -p "$P" "$R/ops/sla" "$R/tests"
printf '# ТЗ\n\n- R1: что-то\n' > "$P/requirements.md"
printf '# Предложение\n' > "$P/proposal.md"
printf -- '- [ ] 1.1 [code][tests] задача\n' > "$P/tasks.md"
printf '# SDD\n' > "$P/sdd.md"
printf 'Затрагивает api: обработчик запросов.\n' > "$P/impact.md"
printf '# Дизайн\n\n## SLA\n\n- api/availability — соблюдается\n- api/throughput — соблюдается\n' > "$P/design.md"
cat > "$R/ops/sla/budgets.json" <<'JSON'
{
  "schema": "sla-budgets/1",
  "services": [
    {
      "id": "api",
      "probe": {"type": "http", "url": "https://api.example.invalid/health", "timeout_s": 2},
      "budgets": [
        {"metric": "availability", "target": {"percent": 99.9, "window_days": 30}, "tier": "probe"},
        {"metric": "throughput", "target": {"rps": 500}, "tier": "loadtest"}
      ],
      "alerts": {"consecutive_failures": 3, "channel": "telegram:main"}
    }
  ]
}
JSON
```
Примечание: каталог `tests/` создан пустым — ни одного файла с `loadtest` в имени файла (basename) нет; budgets.json при этом валиден по схеме (latency/throughput допускают tier=loadtest), т.е. ошибку дает именно репо-проверка гейта, а не валидатор.
