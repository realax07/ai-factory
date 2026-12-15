# TC-SLA-002 — Бюджет без target отклонен

- **Change:** sla-budgets-1
- Requirement: SLA-бюджеты проекта как машинный артефакт (FR-1, FR-3)
- Scenario: Бюджет без target отклонен
- **Трассировка:** FR-3 — openspec/changes/sla-budgets-1/specs/artifacts/spec.md
- **Тип:** негативный
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (в `scripts/` лежит `sla_budgets.py`), Python 3.11+.
- Файл тестовых данных из раздела «Тестовые данные» сохранен как `$T/ops/sla/budgets.json`.

## Шаги

1. Подготовить фикстуру: выполнить скрипт подготовки из раздела «Тестовые данные».
2. Из корня клона фабрики выполнить:
   `python3 -c "import sys; sys.path.insert(0,'scripts'); import sla_budgets; p=sla_budgets.validate(sla_budgets.load('$T/ops/sla/budgets.json')); print(p); assert len(p)==1 and 'target не задан' in p[0], 'ожидается ровно проблема target не задан'"`
3. Убедиться, что в списке проблем нет числовых значений-дефолтов (чисел-подсказок target) — валидатор не подставляет дефолтных значений (FR-3, «никаких дефолтных чисел»); цифры служебных частей сообщения (`services[0].budgets[0]`, `FR-3`) подсказками-дефолтами не являются.

## Ожидаемый результат

- Шаг 2: команда завершается с кодом 0 (assert пройден); напечатан список из ровно одной строки вида
  `services[0].budgets[0]: target не задан — никаких дефолтных чисел (FR-3)`.
- Шаг 3: в списке проблем нет числовых значений-дефолтов (подсказок вида «возьмите 99.9», дефолтного target) — файл признан невалидным без предложения значения.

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
        {"metric": "throughput", "target": null, "tier": "ci-smoke"}
      ]
    }
  ]
}
JSON
```
