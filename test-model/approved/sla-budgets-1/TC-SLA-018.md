# TC-SLA-018 — Чужая schema при пустом services — молчание

- **Change:** sla-budgets-1
- Requirement: Ворота SLA_BUDGETS_INVALID (FR-6, FR-9)
- Scenario: Чужая schema при пустом services — молчание
- **Трассировка:** FR-9, NFR-2 — openspec/changes/sla-budgets-1/specs/deterministic-flow/spec.md
- **Тип:** негативный (no-op / приоритет fallback над валидацией схемы)
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (`scripts/flow_check.py`), Python 3.11+.
- Fixture-репозиторий из раздела «Тестовые данные» создан в `$T/repo` (активный пакет `sla-demo`; budgets.json существует, `schema` — чужая `other/9`, `services` — пустой массив).

## Шаги

1. Подготовить fixture-репозиторий: выполнить скрипт подготовки из раздела «Тестовые данные» (вариант А: services — пустой массив).
2. Из корня клона фабрики выполнить:
   `python3 scripts/flow_check.py "$T/repo" > "$T/fc.out" 2>&1; echo "exit=$?"; grep -c "SLA_" "$T/fc.out"`.
3. Вариант Б (второе допустимое состояние сценария): перезаписать budgets.json вообще без ключа services (`{"schema": "other/9"}`) и повторить шаг 2.
4. Повторить шаг 2 и сравнить вывод (NFR-3).

## Ожидаемый результат

- Шаг 2 (вариант А): `exit=0`; счетчик `SLA_` равен `0` — все SLA-проверки молчат, ошибки нет: fallback I3 приоритетнее валидации схемы.
- Шаг 3 (вариант Б): тот же результат — `exit=0`, счетчик `0`.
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
printf '# Дизайн\n' > "$P/design.md"
cat > "$R/ops/sla/budgets.json" <<'JSON'
{
  "schema": "other/9",
  "services": []
}
JSON
```
Вариант Б: `echo '{"schema": "other/9"}' > "$R/ops/sla/budgets.json"`.
