# Подготовка и разметка данных RecipeNER

**Авторы проекта:** [команда RecipeNER](../AUTHORS.md).
## 1. Подготовка и разделение

```powershell
python -m scripts.audit_data data/raw/povarenok_0_5400.csv --output audit
python -m scripts.prepare_data data/raw/povarenok_0_5400.csv --output data/processed
python -m scripts.deduplicate data/processed/recipes.jsonl --output quality --threshold 0.8
python -m scripts.split_data data/processed/recipes.jsonl quality/groups.csv --output data/splits --seed 42
```

В историческом эксперименте также проверялся порог Жаккара 0,6; не обнаружено пар. Точное совпадение групп и хешей необходимо проверять, а не предполагать.

## 2. Первоначальная слабая разметка

```powershell
python -m scripts.annotate_data data/splits --output data/annotated
```

Словарь ингредиентов строится по Train после разделения. Скрипт создаёт `train_weak.jsonl`, `dev_weak.jsonl`, `summary.json`, а также pending-пакеты из 100 рецептов Dev и Test; пустые инструкции пропускаются. Списки ингредиентов реконструированы из структурированных полей. Метка O в слабой разметке не является проверенным отрицательным примером.

## 3. Улучшенная слабая разметка

```powershell
python -m scripts.generate_enhanced data/splits/train.jsonl data/annotated/train_weak.jsonl --output data/annotated/enhanced_v2
```

Каталог назначения должен отсутствовать. Скрипт проверяет 4640 рецептов и 9237 документов, сохранение текстов, токенизации и порядка, валидирует разметку и формирует `train_weak_v2.jsonl`, `dataset_audit.json`, `lexicon_audit.json`. Для повторного запуска используются версии `pymorphy3` 2.0.6 и `pymorphy3-dicts-ru` 2.4.417150.4580142, как в исходном эксперименте.

## 4. Эталонная разметка

В Dev и Test применяется единое [`ANNOTATION_GUIDELINES.md`](ANNOTATION_GUIDELINES.md). Эталон получен контекстной разметкой ручным методом. Предсказания оцениваемых моделей не используются как эталон. Независимое межаннотаторское согласие не измерялось. Позиции относятся к точному исходному полю `text`; токенизация и BIO проверяются программно. Не исправлять размеченный текст. Спорные случаи описаны в локальном журнале разметки.

Итоговые Gold-файлы имеют зафиксированные хеши, см. [`../data/SHA256SUMS.txt`](../data/SHA256SUMS.txt). Dev Gold применялся для разработки; Test Gold — только для FINAL-TEST-001 после FREEZE. Новая генерация pending-пакетов не восстанавливает Gold автоматически.

## 5. Границы воспроизводимости

Сбор исходного CSV не воспроизводится этими скриптами; происхождение выгрузки и лицензия требуют подтверждения. Программная валидация не доказывает семантическую полноту. Чистое развёртывание и повторное обучение — отдельные незавершённые проверки.