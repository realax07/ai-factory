# TC-SLA-005 — RPO с drill валиден

- **Change:** sla-budgets-1
- Requirement: Модель доказательных уровней бюджета (FR-2)
- Scenario: RPO с drill валиден
- **Трассировка:** FR-2, NFR-3 — openspec/changes/sla-budgets-1/specs/artifacts/spec.md
- **Тип:** позитивный
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (в `scripts/` лежит `sla_budgets.py`), Python 3.11+.
- Файл тестовых данных из раздела «Тестовые данные» сохранен как `$T/ops/sla/budgets.json`.

## Шаги

1. Подготовить фикстуру: выполнить скрипт подготовки из раздела «Тестовые данные».
2. Из корня клона фабрики выполнить:
   `python3 -c "import sys; sys.path.insert(0,'scripts'); import sla_budgets; print(sla_budgets.validate(sla_budgets.load('$T/ops/sla/budgets.json')))"`
3. Повторить шаг 2 второй раз на неизменном файле (NFR-3, детерминизм).

## Ожидаемый результат

- Шаг 2 и шаг 3: вывод `[]` — файл валиден: `backup_rpo_h` с tier `drill` и target в часах проходит схему.

## Тестовые данные

```bash
T=$(mktemp -d)
mkdir -p "$T/ops/sla"
cat > "$T/ops/sla/budgets.json" <<'JSON'
{
  "schema": "sla-budgets/1",
  "services": [
    {
      "id": "db",
      "budgets": [
        {"metric": "backup_rpo_h", "target": {"hours": 24}, "tier": "drill"}
      ]
    }
  ]
}
JSON
```
