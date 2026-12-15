# sla-budgets-1 — передача для ПМ (зона dev: feature/, вне зоны: templates/)

## Что это

Верифицированный черновик шаблона `templates/sla.budgets.template.json`
(задача 1.2, change sla-budgets-1). Файл `templates/**` вне зоны dev
(zone-guard BLOCK, журнал sla-budgets-1: 09:39Z и 10:20Z) — ставит ПМ.

## Действие ПМ

```
cp feature/sla-budgets-1/sla.budgets.template.draft.json templates/sla.budgets.template.json
```

Файл копируется дословно, без правок — он уже проверен валидатором.

## Верификация черновика (этот цикл, dev)

- `python3 scripts/sla_budgets.py feature/sla-budgets-1/sla.budgets.template.draft.json`
  → exit 1, ровно 3 проблемы, все «target не задан — никаких дефолтных чисел
  (FR-3)»; иных проблем нет.
- Соответствует тесту `test_template_loads_and_fails_validation`
  (tests/unit/test_sla_budgets_schema.py): JSON грузится; validate находит
  только проблемы target (FR-4: незаполненный шаблон не проходит валидацию);
  примеры соблюдают матрицу D2 (tier=probe — только availability/latency;
  backup_rpo_h — drill, M-3).
- Числа SLA в шаблоне нет ни в каком виде (target=null везде); `timeout_s`
  и `consecutive_failures` — конфигурация пробы/алерта, не SLA-числа
  (валидатор требует их числами, design D1).
- Пояснения матрицы — в гайде 4.1 (docs/guides/sla-budgets.md, вне зоны dev),
  не служебными ключами в JSON (strict, design D1/D3).

## После размещения шаблона

- 3 skipif-теста (test_sla_budgets_schema.py: template;
  test_sla_factory_init.py: with_sla/rerun) снимаются автоматически,
  ничего править не нужно.
- Строка кодов SLA_BUDGETS_INVALID / SLA_SECTION_MISSING / SLA_REVIEW_MISSING
  в docs/CHANGELOG-gates.md — тоже вне зоны dev (эскалация review-impl-001
  §Эскалация п.2); постановка ПМом закрывает критерий задачи 2.1.
