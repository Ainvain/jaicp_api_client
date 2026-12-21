# NLP Direct: обучение и разбор

### TrainingService

Запуск обучения, статус и ожидание готовности модели.

Методы:

- `async train(*, incremental: bool = True) -> None` — Запустить обучение модели.
- `async status() -> TrainingStatus` — Получить текущий статус обучения.
- `async wait_for_training(*, timeout: float = 60.0, poll_interval: float = 1.0) -> TrainingStatus` — Дождаться завершения обучения опросом статуса.

### InferenceService

Операции разбора фраз, сущностей, морфологии и определения языка.

Методы:

- `async markup(text: str) -> InitialMarkup` — Выполнить начальную разметку текста.
- `async entities_lookup(text: str, *, show_all: bool = False, client_id: str | None = None, timezone: str | None = None, ref_time: int | None = None) -> PhraseMarkup` — Найти именованные сущности в тексте.
- `async simple_inference(query: str, *, timezone: str | None = None, ref_time: int | None = None, client_id: str | None = None) -> InferenceResult` — Выполнить простой разбор фразы (GET).
- `async inference(request: InferenceRequest, *, timezone: str | None = None, ref_time: int | None = None) -> InferenceResponse` — Выполнить полный разбор фразы (POST).
- `async inference_multiple(request: InferenceMultipleRequest, *, timezone: str | None = None, ref_time: int | None = None) -> list[InferenceResponse]` — Выполнить пакетный разбор фраз.
- `async analyze(request: AnalyzeRequest, *, timezone: str | None = None, ref_time: int | None = None) -> AnalyzeResponse` — Выполнить разметку, поиск сущностей и разбор за один запрос.
- `async conform(text: str, number: int) -> str` — Согласовать текст с числом.
- `async inflect(text: str, tags: Sequence[str], *, dictionary: str | None = None) -> str` — Просклонять текст по граммемам.
- `async detect_language(documents: Sequence[str]) -> list[str]` — Определить язык каждого текста.
