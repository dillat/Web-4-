# Данные RecipeNER

**Авторы проекта:** [команда RecipeNER](../AUTHORS.md).

Здесь публикуются только описание и контрольные суммы. **Рецепты, разметка, промежуточные выгрузки и предсказания не входят в Git-репозиторий.**

## Источник и доступ

Исходный CSV `povarenok_0_5400.csv` был предоставлен участником проекта. В нём представлены рецепты Povarenok.ru (5800 записей по отчёту подготовки). Проверяемая ссылка на исходную выгрузку, дата сбора, исходный скрипт сбора и лицензия пока не установлены. Ссылка на сайт не является разрешением на распространение. Для получения исследовательских артефактов нужно согласовать правомерный доступ с командой и преподавателем.

## Ожидаемое локальное расположение (от корня проекта)

| Путь | Назначение |
|---|---|
| `data/raw/povarenok_0_5400.csv` | Предлагаемое место исходного CSV; наличие здесь пока не подтверждено |
| `data/processed/recipes.jsonl` | Нормализованные рецепты |
| `data/splits/train.jsonl` | 4640 рецептов Train; используется при загрузке Baseline |
| `data/splits/dev.jsonl`, `data/splits/test.jsonl` | По 580 рецептов в каждом разделе |
| `data/splits/manifest.json` | Назначение групп по разделам |
| `data/annotated/train_weak.jsonl` | Первоначальная слабая разметка (9237 текстов); проверить наличие |
| `data/annotated/dev_weak.jsonl` | Первоначальная слабая разметка Dev |
| `data/annotated/enhanced_v2/train_weak_v2.jsonl` | Улучшенная слабая разметка, 9237 текстов |
| `data/annotated/dev_gold.jsonl` | 200 эталонных текстов |
| `data/annotated/test_gold.jsonl` | 199 эталонных текстов, только итоговая оценка |

Файлы `*_gold_pending.jsonl` — исходные пакеты для разметки, а не эталонные выборки. Не подменять ими Gold. Существующие данные и итоговые отчёты не перезаписывать.

## Проверка целостности

В `SHA256SUMS.txt` пути отсчитываются от каталога `data/`. Из корня проекта в PowerShell:

```powershell
Get-Content .\data\SHA256SUMS.txt | ForEach-Object {
    $expected, $relative = $_ -split '  ', 2
    $path = Join-Path .\data $relative
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        Write-Host "MISSING $relative"
    } elseif ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ieq $expected) {
        Write-Host "MATCH $relative"
    } else {
        Write-Host "MISMATCH $relative"
    }
}
```

Все пять хешей сверены на доступных копиях. Четыре из них (Train, Weak v2 и оба Gold) совпали в REPRO-001 на компьютере участника. При MISSING или MISMATCH не запускать эксперимент на подменённом файле.

## Воспроизведение

См. [`../docs/ANNOTATION_PIPELINE.md`](../docs/ANNOTATION_PIPELINE.md) и [`../docs/DATASET_CARD.md`](../docs/DATASET_CARD.md). Запускать генерацию в отдельной чистой рабочей копии, используя разрешённый исходный CSV; не поверх замороженных артефактов. Контекстная разметка Gold не воспроизводится автоматически только скриптом слабой разметки.
