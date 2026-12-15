# TC-SLA-010 — Повторный прогон не затирает числа Заказчика

- **Change:** sla-budgets-1
- Requirement: Шаблон SLA-бюджетов и установка каркаса (FR-4)
- Scenario: Повторный прогон не затирает числа Заказчика
- **Трассировка:** FR-4 — openspec/changes/sla-budgets-1/specs/artifacts/spec.md
- **Тип:** негативный (защита данных)
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory, Python 3.11+, git в PATH.
- Целевой проект из TC-SLA-008 (шаги 1–2): `$T/target` с установленным каркасом; budgets.json уже заполнен числами Заказчика (см. «Тестовые данные»).

## Шаги

1. Установить каркас на целевой проект (шаги 1–2 TC-SLA-008).
2. Заполнить budgets.json числами Заказчика: записать файл из раздела «Тестовые данные» в `$T/target/ops/sla/budgets.json` и запомнить контрольную сумму: `sha256sum "$T/target/ops/sla/budgets.json"`.
3. Повторно выполнить установку с force: `python3 scripts/factory_init.py --target "$T/target" --name sla-demo --skip-plugin --skip-crons --with-sla --force`.
4. Проверить budgets.json: `sha256sum "$T/target/ops/sla/budgets.json"` и сравнить с шагом 2.
5. Проверить обновление скриптов: `diff "$T/target/scripts/sla_budgets.py" scripts/sla_budgets.py; diff "$T/target/scripts/sla_prober.py" scripts/sla_prober.py` (из корня фабрики).

## Ожидаемый результат

- Шаг 3: в stdout есть предупреждение вида `FACTORY-INIT WARNING: ops/sla/budgets.json уже существует — НЕ перезаписан (числа Заказчика — данные проекта; ...)`; шаг установки шаблона пропущен.
- Шаг 4: контрольная сумма совпадает с шагом 2 — `ops/sla/budgets.json` не изменяется, числа Заказчика на месте.
- Шаг 5: оба diff пусты (код 0) — `sla_budgets.py` и `sla_prober.py` в `scripts/` проекта обновлены и равны текущим файлам фабрики.

## Тестовые данные

```bash
cat > "$T/target/ops/sla/budgets.json" <<'JSON'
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
Файл валиден по схеме с числами Заказчика (99.9%, 300ms) — отличим от шаблона с target=null по содержимому и по хешу.
