# TC-SLA-004 — availability с недоказуемым tier отклонена

- **Change:** sla-budgets-1
- Requirement: Модель доказательных уровней бюджета (FR-2)
- Scenario: availability с недоказуемым tier отклонена
- **Трассировка:** FR-2 — openspec/changes/sla-budgets-1/specs/artifacts/spec.md
- **Тип:** негативный
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (в `scripts/` лежит `sla_budgets.py`), Python 3.11+.
- Файл тестовых данных из раздела «Тестовые данные» сохранен как `$T/ops/sla/budgets.json`.

## Шаги

1. Подготовить фикстуру: выполнить скрипт подготовки из раздела «Тестовые данные».
2. Из корня клона фабрики выполнить:
   `python3 -c "import sys; sys.path.insert(0,'scripts'); import sla_budgets; p=sla_budgets.validate(sla_budgets.load('$T/ops/sla/budgets.json')); print(p); assert len(p)==1 and 'не сочетается с tier declared' in p[0], 'ожидается нарушение матрицы tier'"`
3. Повторить шаг 2 второй раз на неизменном файле (NFR-3, детерминизм).

## Ожидаемый результат

- Шаг 2: команда завершается с кодом 0 (assert пройден); напечатан список из ровно одной строки вида
  `services[0].budgets[0]: метрика availability не сочетается с tier declared (матрица design D2: допустимо probe)` —
  файл невалиден: availability — только probe.
- Шаг 3: вывод идентичен шагу 2.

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
        {"metric": "availability", "target": {"percent": 99.9, "window_days": 30}, "tier": "declared"}
      ]
    }
  ]
}
JSON
```
