# TC-SLA-029 — RPO с tier вне матрицы отклонен

- **Change:** sla-budgets-1
- Requirement: Модель доказательных уровней бюджета (FR-2)
- Scenario: RPO с tier вне drill отклонен
- **Трассировка:** FR-2, NFR-3 — openspec/changes/sla-budgets-1/specs/artifacts/spec.md.
  Сценарий добавлен мини-дельтой спеки (BL-SLA-01, stage spec-delta) по эскалации
  review-003 (дефекты спеки, п. 3) — трассировка поднята с уровня Requirement
  до Scenario (итерация 005). Негативная сторона позитивного сценария
  «RPO с drill валиден» (TC-SLA-005) — пара матрицы FR-2 полная.
- **Тип:** негативный
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (в `scripts/` лежит `sla_budgets.py`), Python 3.11+.
- Файл тестовых данных из раздела «Тестовые данные» сохранен как `$T/ops/sla/budgets.json`
  (бюджет `backup_rpo_h` с target в часах и tier `declared` — вне матрицы FR-2).

## Шаги

1. Подготовить фикстуру: выполнить скрипт подготовки из раздела «Тестовые данные».
2. Из корня клона фабрики выполнить:
   `python3 -c "import sys; sys.path.insert(0,'scripts'); import sla_budgets; p=sla_budgets.validate(sla_budgets.load('$T/ops/sla/budgets.json')); print(p); assert len(p)==1 and 'не сочетается с tier declared' in p[0], 'ожидается ровно проблема матрицы: backup_rpo_h вне drill'"`
3. Повторить шаг 2 второй раз на неизменном файле (NFR-3, детерминизм).

## Ожидаемый результат

- Шаг 2: команда завершается с кодом 0 (assert пройден); напечатан список из ровно одной строки вида
  `services[0].budgets[0]: метрика backup_rpo_h не сочетается с tier declared (матрица design D2: допустимо drill)` —
  файл невалиден: RPO доказуем только drill-разбором бэкапа, tier `declared` матрицей не допускается.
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
      "id": "db",
      "budgets": [
        {"metric": "backup_rpo_h", "target": {"hours": 24}, "tier": "declared"}
      ]
    }
  ]
}
JSON
```
