# BL-SLA-01: Уроки волны sla-budgets-1 (первый полный прогон Флоу 4 через раннер)

Дата: 2026-12-15. Волна: PLAN-sla-budgets-1 (SLA-бюджеты как машинный артефакт;
схема sla-budgets/1, prober, гейты SLA_* в flow_check, factory_init --with-sla).
Merge 79e5831. Полный цикл: СА → архитектор (return → review-002 approve) →
dev 2 цикла → код-ревьюер (Вернуть → Одобрить) → QA-контур (27→29 кейсов,
qa-review итерация 004, regress-final PASS) → ПМ.

## Механические уроки

1. **Манифест раннера — плоский YAML**: парсер линейный, fold-скаляры
   (`task: >-`) ломают список стадий (видна 1 из 7). Task — одной строкой.
2. **gate-команда требует полный argv**: `gate:python3 scripts/flow_check.py`
   без `<path-to-repo>` = usage exit 2. Всегда `... flow_check.py .`
3. **Имя плана релиза = PLAN-<change-id>.md** (не PLAN-<slug-без-суффикса>):
   flowctl _plan_release ищет по change_id scope (J41/J43.1).
4. **Runner → flowctl prepare**: стадийные коммиты всегда `[pipeline]`
   (commit_stage), но флаг `--pipeline-marker` нужно прокидывать явно —
   иначе check_chore_task DENY INVALID_GATE на защищенных путях. Починено
   в раннере (PR #263).
5. **review-mapping.json — плоский** `{файл: [задачи]}`: вложенные схемы
   (`{"mapping": {...}}`) молча игнорируются. Имена review-файлов — формат
   `review-<NNN>-<задача>.md`: парсер берет rev из NNN-сегмента
   (`review-impl-002.md` дает rev 0 и смешивает итерации).
6. **Reviewer-Delegation ставится раннером только при `verdict:`-ключе
   стадии**; без него ПМ дописывает мету сам (deleg_ из state flow_gates).
7. **Реестр active_sessions.json гниет**: стадии-STOP оставляют
   needs_attention-записи, блокирующие зоны следующих прогонов (ZONE_CONFLICT).
   После волны — чистить целиком (записи завершенных стадий мертвы).
8. **SESSION.md попадает в git при `git add -A`** (untracked артефакт
   worktree) → REGRESS_FINAL_STALE по фальшивому «измененному файлу».
   В .gitignore фабрики.
9. **Пост-ребейз регресс перегонять обязательно**: regress-final хранит
   провенанс-commit; ребейз меняет линию → REGRESS_FINAL_STALE.
10. **pr_validate для change-PR требует полный QA-артефакт-сет** (approved
    кейсы контракт 5/6 + regress-final J51.3) — Флоу 4 с дельтой спеки не
    мержится минуя QA-контур. QA-стадии закладывать в манифест сразу
    (qa-cases → qa-review → qa-auto → regress-final), а не постфактум.
11. **edge-tts с датацентровых IP мертв** (не связано с волной; к TTS-стеку
    фабрики отношения не имеет — см. скилл audio-voice-synthesis).

## Процессные находки (к следующему запуску СА)

- Спека sla-budgets-1: 4 MUST-ветки без сценариев (чужая schema+непустой
  services; неразбираемый JSON; нет git → fail-closed; RPO вне drill) —
  кейсы TC-SLA-028/029 покрывают текстом Requirement, пополнение дельт —
  СА одним пакетом.
- factory-map.html актуализируется вручную после impl (m-1) — кандидат на
  генерацию из реестра.
