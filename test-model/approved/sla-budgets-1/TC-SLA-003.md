# TC-SLA-003 — Дубликат метрики в сервисе отклонен

- **Change:** sla-budgets-1
- Requirement: SLA-бюджеты проекта как машинный артефакт (FR-1, FR-3)
- Scenario: Дубликат метрики в сервисе отклонен
- **Трассировка:** FR-1 — openspec/changes/sla-budgets-1/specs/artifacts/spec.md
- **Тип:** негативный
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (в `scripts/` лежит `sla_budgets.py`), Python 3.11+.
- Файл тестовых данных из раздела «Тестовые данные» сохранен как `$T/ops/sla/budgets.json`.

## Шаги

1. Подготовить фикстуру: выполнить скрипт подготовки из раздела «Тестовые данные».
2. Из корня клона фабрики выполнить:
   `python3 -c "import sys; sys.path.insert(0,'scripts'); import sla_budgets; p=sla_budgets.validate(sla_budgets.load('$T/ops/sla/budgets.json')); print(p); assert len(p)==1 and 'дубликат метрики' in p[0] and 'api/latency_p95_ms' in p[0], 'ожидается ровно проблема дубликата метрики'"`
3. Убедиться, что текст проблемы называет недетерминированный ID бюджета `api/latency_p95_ms`.

## Ожидаемый результат

- Шаг 2: команда завершается с кодом 0 (assert пройден); напечатан список из ровно одной строки вида
  `services[0]: дубликат метрики 'latency_p95_ms' в сервисе — ID api/latency_p95_ms не детерминирован (FR-1)`.
- Шаг 3: ID `api/latency_p95_ms` присутствует в тексте проблемы — файл невалиден, ID бюджета перестал бы быть детерминированным.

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
      "budgets": [
        {"metric": "latency_p95_ms", "target": {"ms": 500}, "tier": "ci-smoke"},
        {"metric": "latency_p95_ms", "target": {"ms": 800}, "tier": "ci-smoke"}
      ]
    }
  ]
}
JSON
```
