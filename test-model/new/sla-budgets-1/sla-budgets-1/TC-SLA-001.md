# TC-SLA-001 — Валидный budgets.json распознан

- **Change:** sla-budgets-1
- Requirement: SLA-бюджеты проекта как машинный артефакт (FR-1, FR-3)
- Scenario: Валидный budgets.json распознан
- **Трассировка:** FR-1, FR-3, NFR-3 — openspec/changes/sla-budgets-1/specs/artifacts/spec.md
- **Тип:** позитивный
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (в `scripts/` лежит `sla_budgets.py`), Python 3.11+.
- Файл тестовых данных из раздела «Тестовые данные» сохранен как `$T/ops/sla/budgets.json`.

## Шаги

1. Подготовить фикстуру: выполнить скрипт подготовки из раздела «Тестовые данные» (создает `$T/ops/sla/budgets.json`).
2. Из корня клона фабрики выполнить:
   `python3 -c "import sys; sys.path.insert(0,'scripts'); import sla_budgets; print(sla_budgets.validate(sla_budgets.load('$T/ops/sla/budgets.json')))"`
3. Выполнить проверку детерминированных ID бюджетов:
   `python3 -c "import sys; sys.path.insert(0,'scripts'); import sla_budgets; print(sla_budgets.budget_id('api','availability'), sla_budgets.budget_id('api','latency_p99_ms'))"`
4. Повторить шаг 2 второй раз на неизменном файле (NFR-3, детерминизм).

## Ожидаемый результат

- Шаг 2 и шаг 4: вывод `[]` — список проблем пуст.
- Шаг 3: вывод `api/availability api/latency_p99_ms`.
- Повторный прогон (шаг 4) дает вывод, идентичный шагу 2.

## Тестовые данные

```bash
T=$(mktemp -d)
mkdir -p "$T/ops/sla"
cat > "$T/ops/sla/budgets.json" <<'JSON'
{
  "schema": "sla-budgets/1",
  "services": [
    {
      "id": "api",
      "probe": {"type": "http", "url": "https://api.example.invalid/health", "timeout_s": 2},
      "budgets": [
        {"metric": "availability", "target": {"percent": 99.9, "window_days": 30}, "tier": "probe"},
        {"metric": "latency_p99_ms", "target": {"ms": 300}, "tier": "probe"}
      ],
      "alerts": {"consecutive_failures": 3, "channel": "telegram:main"}
    }
  ]
}
JSON
```
