# TC-SLA-006 — tier probe на неизмеряемой пробой метрике отклонен

- **Change:** sla-budgets-1
- Requirement: Модель доказательных уровней бюджета (FR-2)
- Scenario: tier probe на неизмеряемой пробой метрике отклонен
- **Трассировка:** FR-2 — openspec/changes/sla-budgets-1/specs/artifacts/spec.md
- **Тип:** негативный
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (в `scripts/` лежит `sla_budgets.py`), Python 3.11+.
- Файл тестовых данных из раздела «Тестовые данные» сохранен как `$T/ops/sla/budgets.json`.

## Шаги

1. Подготовить фикстуру: выполнить скрипт подготовки из раздела «Тестовые данные».
2. Из корня клона фабрики выполнить:
   `python3 -c "import sys; sys.path.insert(0,'scripts'); import sla_budgets; p=sla_budgets.validate(sla_budgets.load('$T/ops/sla/budgets.json')); print(p); assert any('не сочетается с tier probe' in x for x in p), 'ожидается запрет tier=probe на throughput'"`
3. Убедиться, что список содержит и вторую ожидаемую проблему: сервис с бюджетом tier=probe обязан нести probe, а в фикстуре probe нет (строка с `нет probe`).

## Ожидаемый результат

- Шаг 2: команда завершается с кодом 0 (assert пройден); в списке проблем есть строка вида
  `services[0].budgets[0]: метрика throughput не сочетается с tier probe (матрица design D2: допустимо ci-smoke, drill, loadtest, declared)` —
  файл невалиден: http/tcp-проба не измеряет throughput, бюджет остался бы навсегда без доказательства.
- Шаг 3: присутствует строка вида `services[0]: нет probe — сервис с бюджетом tier=probe обязан нести probe (design D1)`.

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
        {"metric": "throughput", "target": {"rps": 100}, "tier": "probe"}
      ]
    }
  ]
}
JSON
```
