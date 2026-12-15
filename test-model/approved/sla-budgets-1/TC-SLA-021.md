# TC-SLA-021 — Конфликт без правки budgets.json

- **Change:** sla-budgets-1
- Requirement: Ворота SLA_SECTION_MISSING (FR-7)
- Scenario: Конфликт без правки budgets.json
- **Трассировка:** FR-7, NFR-5 — openspec/changes/sla-budgets-1/specs/deterministic-flow/spec.md
- **Тип:** негативный (fail-closed)
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (`scripts/flow_check.py`), Python 3.11+, git в PATH.
- Fixture-репозиторий из раздела «Тестовые данные» создан в `$T/repo`: git-репозиторий с базой `origin/main`, в блоке `## SLA` бюджет помечен «конфликт», дифф пакета (HEAD vs merge-base origin/main) НЕ трогает `ops/sla/budgets.json`.

## Шаги

1. Подготовить fixture-репозиторий: выполнить скрипт подготовки из раздела «Тестовые данные» (включая git-базу).
2. Из корня клона фабрики выполнить:
   `python3 scripts/flow_check.py "$T/repo" > "$T/fc.out" 2>&1; echo "exit=$?"; grep -c "SLA_SECTION_MISSING" "$T/fc.out"`.
3. Убедиться, что текст ошибки фиксирует причину: статус «конфликт», но дифф не правит ops/sla/budgets.json.
4. Повторить шаг 2 и сравнить вывод (NFR-3).

## Ожидаемый результат

- Шаг 2: `exit=1` (FLOW-ERROR), счетчик `SLA_SECTION_MISSING` >= 1.
- Шаг 3: строка вида
  `SLA_SECTION_MISSING: openspec/changes/sla-demo: статус «конфликт» у api/availability, но дифф пакета не правит ops/sla/budgets.json — пересмотр SLA обязан изменить машинный артефакт (FR-7)`.
- Шаг 4: вывод идентичен шагу 2.

## Тестовые данные

```bash
T=$(mktemp -d)
R="$T/repo"; P="$R/openspec/changes/sla-demo"
mkdir -p "$P" "$R/ops/sla"
printf '# ТЗ\n\n- R1: что-то\n' > "$P/requirements.md"
printf '# Предложение\n' > "$P/proposal.md"
printf -- '- [ ] 1.1 [code][tests] задача\n' > "$P/tasks.md"
printf '# SDD\n' > "$P/sdd.md"
printf 'Затрагивает api: обработчик запросов.\n' > "$P/impact.md"
printf '# Дизайн\n\n## SLA\n\n- api/availability — конфликт — пересмотр SLA: 99.9 -> 99.5\n- api/latency_p99_ms — соблюдается\n' > "$P/design.md"
cat > "$R/ops/sla/budgets.json" <<'JSON'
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
git -C "$R" init -q
git -C "$R" -c user.email=f@example.invalid -c user.name=f add -A
git -C "$R" -c user.email=f@example.invalid -c user.name=f commit -qm base
git -C "$R" branch origin/main
```
Примечание: после ветвления `origin/main` budgets.json не изменяется — дифф пакета пуст относительно базы.
