# TC-SLA-009 — Незаполненный шаблон не проходит валидацию

- **Change:** sla-budgets-1
- Requirement: Шаблон SLA-бюджетов и установка каркаса (FR-4)
- Scenario: Незаполненный шаблон не проходит валидацию
- **Трассировка:** FR-4, FR-3 — openspec/changes/sla-budgets-1/specs/artifacts/spec.md
- **Тип:** негативный
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (в корне — `templates/sla.budgets.template.json`, в `scripts/` — `sla_budgets.py`), Python 3.11+.

## Шаги

1. Из корня клона фабрики выполнить:
   `python3 -c "import sys; sys.path.insert(0,'scripts'); import sla_budgets; p=sla_budgets.validate(sla_budgets.load('templates/sla.budgets.template.json')); print(p); assert p and all('target не задан' in x for x in p), 'ожидается невалидность незаполненного шаблона'"`
2. Убедиться, что все проблемы списка — «target не задан», иных проблем (матрица tier, strict-ключи) нет.

## Ожидаемый результат

- Шаг 1: команда завершается с кодом 0 (assert пройден); напечатан непустой список проблем, каждая содержит `target не задан`
  (для текущего шаблона — ровно 3 строки, по одной на бюджет: availability, latency_p99_ms, backup_rpo_h).
- Шаг 2: иных проблем нет — матрица tier в шаблоне соблюдена, строгие ключи не нарушены; SLA-гейты не пропускают пакеты,
  пока числа не заведены.

## Тестовые данные

Проверяется штатный файл фабрики `templates/sla.budgets.template.json` (target = null у всех бюджетов) — отдельная фикстура не нужна.
