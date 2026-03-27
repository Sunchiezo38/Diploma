# preflight_core — отчёт

**Дата:** 2026-03-27 03:27  
**Статус:** `READY`


## A. Пути из paths.py

| Проверка | Статус | Детали |
|----------|--------|--------|
| PROJECT_ROOT | ✓ OK | E:\Диплом_Claude |
| SOURCE_ROOT | ✓ OK | E:\Диплом |
| DATA_DIR | ✓ OK | E:\Диплом\data |
| LIBRARY_DB | ✓ OK | E:\Диплом\data\library.db |
| SELF_MADE_DIR | ✓ OK | E:\Диплом\data\self_made |
| REGISTRY_DIR | ✓ OK | E:\Диплом\data\registry |
| SOURCE_NB_DIR | ✓ OK | E:\Диплом\notebooks |

## B. Папки и запись

| Проверка | Статус | Детали |
|----------|--------|--------|
| outputs | ✓ OK | exists + writable |
| outputs\cache | ✓ OK | exists + writable |
| outputs\renders | ✓ OK | exists + writable |
| outputs\tables | ✓ OK | exists + writable |
| reports | ✓ OK | exists + writable |
| docs | ✓ OK | exists + writable |

## C. Импорт модулей

| Проверка | Статус | Детали |
|----------|--------|--------|
| dj_route.config | ✓ OK |  |
| dj_route.presets | ✓ OK |  |
| dj_route.schemas | ✓ OK |  |
| dj_route.outputs | ✓ OK |  |
| dj_route.context | ✓ OK |  |
| dj_route.anchors | ✓ OK |  |
| dj_route.bootstrap | ✓ OK |  |
| dj_route.structure | ✓ OK |  |

## D. Bootstrap

| Проверка | Статус | Детали |
|----------|--------|--------|
| RegistryBootstrapConfig import | ✓ OK |  |
| db_relative value | ✓ OK | E:\Диплом\data\library.db |
| db_relative is_absolute | ✓ OK | True |
| db_relative exists | ✓ OK | E:\Диплом\data\library.db |
| resolve_registry_paths(PROJECT_ROOT) | ✓ OK | db=E:\Диплом\data\library.db |

## E. StructureService

| Проверка | Статус | Детали |
|----------|--------|--------|
| StructureService init | ✓ OK | cfg keys=['sr', 'hop', 'n_fft', 'intro_frac']… |
| cache dirs created | ✓ OK | struct=True, vocal=True |
| _safe_cosine([1,0,0],[1,0,0]) | ✓ OK | 1.0 |
| _safe_cosine(zeros,…) | ✓ OK | 0.0 |
| _norm01([0,5,10]) | ✓ OK | [0.0, 0.5, 1.0] |
| choose_transition_policy_v2 (normal) | ✓ OK | short_xfade, fade=2.8 |
| choose_transition_policy_v2 (high vocal) | ✓ OK | cut, fade=0.15 |

## F. Окружение

| Проверка | Статус | Детали |
|----------|--------|--------|
| python | ✓ OK | 3.8.16 |
| numpy | ✓ OK | 1.24.4 |
| pandas | ✓ OK | 2.0.3 |
| librosa | ✓ OK | 0.11.0 |
| scipy | ✓ OK | 1.10.1 |
| soundfile | ✓ OK | 0.13.1 |

---
*Сгенерировано: 2026-03-27 03:27*
