# TC-SLA-022 — Конфликт с правкой budgets.json проходит

- **Change:** sla-budgets-1
- Requirement: Ворота SLA_SECTION_MISSING (FR-7)
- Scenario: Конфликт с правкой budgets.json проходит
- **Трассировка:** FR-7 — openspec/changes/sla-budgets-1/specs/deterministic-flow/spec.md
- **Тип:** позитивный
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (`scripts/flow_check.py`), Python 3.11+, git в PATH.
- Fixture-репозиторий из раздела «Тестовые данные» создан в `$T/repo`: git-репозиторий с базой `origin/main`; в блоке `## SLA` бюджет помечен «конфликт — пересмотр SLA: 500 -> 300ms», и дифф пакета содержит изменение `ops/sla/budgets.json`.

## Шаги

1. Подготовить fixture-репозиторий: выполнить скрипт подготовки из раздела «Тестовые данные» (базовый коммит с budgets.json, затем правка latency 500 -> 300 и коммит).
2. Из корня клона фабрики выполнить:
   `python3 scripts/flow_check.py "$T/repo" > "$T/fc.out" 2>&1; echo "exit=$?"; grep -c "SLA_" "$T/fc.out"`.
3. Убедиться, что в выводе нет ни `SLA_SECTION_MISSING`, ни других `SLA_`-ошибок.
4. Повторить шаг 2 и сравнить вывод (NFR-3).

## Ожидаемый результат

- Шаг 2: `exit=0`; счетчик `SLA_` равен `0` — ошибки нет, пакет проходит ворота.
- Шаг 3: в `fc.out` отсутствуют `SLA_SECTION_MISSING` и `SLA_BUDGETS_INVALID` — конфликт с правкой машинного артефакта легален.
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
printf '# Дизайн\n\n## SLA\n\n- api/availability — соблюдается\n- api/latency_p99_ms — конфликт — пересмотр SLA: 500 -> 300ms\n' > "$P/design.md"
cat > "$R/ops/sla/budgets.json" <<'JSON'
{
  "schema": "sla-budgets/1",
  "services": [
    {
      "id": "api",
      "probe": {"type": "http", "url": "https://api.example.invalid/health", "timeout_s": 2},
      "budgets": [
        {"metric": "availability", "target": {"percent": 99.9, "window_days": 30}, "tier": "probe"},
        {"metric": "latency_p99_ms", "target": {"ms": 500}, "tier": "probe"}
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
sed -i 's/"ms": 500/"ms": 300/' "$R/ops/sla/budgets.json"
git -C "$R" -c user.email=f@example.invalid -c user.name=f add -A
git -C "$R" -c user.email=f@example.invalid -c user.name=f commit -qm "sla-revision"
```
Примечание: правка `ms: 500 -> 300` после ветвления `origin/main` — дифф пакета трогает budgets.json, файл остается валидным по схеме.
