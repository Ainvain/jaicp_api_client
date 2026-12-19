"""E2E-проверки R3: NLP Direct API и выпуск токена через веб-сессию.

Нужны переменные окружения `JAICP_BASE_URL`, `JAICP_TOKEN`, `JAICP_EMAIL`,
`JAICP_PASSWORD` (и `JAICP_CA_BUNDLE` для on-prem с корпоративным CA).
Используется отдельная тестовая учётная запись. Проекты с префиксом `e2e-r3-`
удаляются в `finally`; токены не печатаются.
"""

from __future__ import annotations

import contextlib
import os
import ssl
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import pytest

from jaicp_api_client import (
    AnalyzeRequest,
    BearerAuth,
    EntityRecordInput,
    InferenceRequest,
    IntentCreate,
    IntentSlot,
    IntentUpdate,
    JaicpConfig,
    JaicpError,
    NamedEntityCreate,
    NamedEntityUpdate,
    NlpDirectClient,
    NotFoundError,
    PhraseMarkup,
    ProjectCreate,
    PublicClient,
    SpellerEntry,
    WebClient,
    WebSessionAuth,
)
from jaicp_api_client.http.transport import HttpTransport

pytestmark = pytest.mark.e2e


def _require(*names: str) -> None:
    missing = [name for name in names if not os.environ.get(name)]
    if missing:
        pytest.skip("Не заданы переменные окружения: " + ", ".join(missing))


def _external_client(config: JaicpConfig) -> httpx.AsyncClient:
    verify: ssl.SSLContext | bool = True
    if config.ca_bundle is not None:
        verify = ssl.create_default_context(cafile=str(config.ca_bundle))
    timeout = httpx.Timeout(
        config.read_timeout,
        connect=config.connect_timeout,
        write=config.write_timeout,
        pool=config.pool_timeout,
    )
    return httpx.AsyncClient(
        base_url=config.web_base_url or config.base_url,
        timeout=timeout,
        verify=verify,
        proxy=config.proxy,
        follow_redirects=False,
    )


@asynccontextmanager
async def _web_client(config: JaicpConfig) -> AsyncIterator[WebClient]:
    client = _external_client(config)
    auth = WebSessionAuth(os.environ["JAICP_EMAIL"], os.environ["JAICP_PASSWORD"])
    transport = HttpTransport.from_config(
        config,
        contour="web",
        auth=auth,
        default_headers={"Product": "botadmin"},
        client=client,
    )
    web = WebClient.from_transport(transport, auto_apply_envvars=False)
    try:
        yield web
    finally:
        try:
            if auth.is_authenticated:
                await auth.logout(client)
        finally:
            await client.aclose()


def _public_client(config: JaicpConfig) -> PublicClient:
    return PublicClient(config=config, auth=BearerAuth(os.environ["JAICP_TOKEN"]))


async def test_nlu_cycle_e2e() -> None:
    _require("JAICP_BASE_URL", "JAICP_TOKEN", "JAICP_EMAIL", "JAICP_PASSWORD")
    config = JaicpConfig.from_env()
    suffix = uuid.uuid4().hex[:8]
    async with _public_client(config) as public, _web_client(config) as web:
        project = await public.projects.create(ProjectCreate(name=f"e2e-r3-{suffix}"))
        try:
            token = await web.nlp_token.create(project.short_name)
            async with NlpDirectClient(config=config, token=token) as nlp:
                # Сущность, её записи и read-merge-write обновление.
                entity = await nlp.entities.create(
                    NamedEntityCreate(
                        name="city",
                        type="dictionary",
                        priority=5,
                        no_spelling=True,
                        no_morph=False,
                        phonetic_search=True,
                        fuzzy_search=False,
                        client=False,
                    )
                )
                assert entity.id is not None
                record = EntityRecordInput(
                    type="synonyms",
                    rule=["москва", "мск"],
                    value="moscow",
                )
                created_record = await nlp.entities.create_record(entity.id, record)
                assert created_record.id is not None
                page = await nlp.entities.list_records(entity.id)
                assert any(item.value == "moscow" for item in page.records)

                updated_entity = await nlp.entities.update(entity.id, NamedEntityUpdate(priority=9))
                assert updated_entity.priority == 9
                assert updated_entity.no_spelling is True
                assert updated_entity.no_morph is False
                assert updated_entity.phonetic_search is True
                assert updated_entity.fuzzy_search is False
                assert updated_entity.client is False

                # Интент с фразами, паттерном и слотом; update сохраняет поля.
                intent = await nlp.intents.create(
                    IntentCreate(
                        path="/order",
                        description="e2e заказ",
                        answer="Старый ответ",
                        custom_data='{"source": "e2e"}',
                        phrases=[PhraseMarkup(text="заказать пиццу")],
                        patterns=["заказать @menu"],
                        slots=[
                            IntentSlot(
                                name="menu",
                                entity="city",
                                required=False,
                                prompts=["Что заказать?"],
                                array=False,
                            )
                        ],
                        priority=5,
                    )
                )
                assert intent.id > 0
                updated_intent = await nlp.intents.update(
                    intent.id, IntentUpdate(answer="Новый ответ")
                )
                assert updated_intent.updated_intent.answer == "Новый ответ"
                assert updated_intent.updated_intent.description == "e2e заказ"
                assert updated_intent.updated_intent.custom_data == '{"source": "e2e"}'
                assert updated_intent.updated_intent.patterns == ["заказать @menu"]
                assert updated_intent.updated_intent.slots is not None
                assert updated_intent.updated_intent.slots[0].name == "menu"
                assert updated_intent.updated_intent.phrases is not None
                assert any(
                    phrase.text == "заказать пиццу"
                    for phrase in updated_intent.updated_intent.phrases
                )

                markup = await nlp.inference.markup("заказать пиццу")
                assert markup.source == "заказать пиццу"
                assert markup.corrected_text

                await nlp.training.train(incremental=False)
                status = await nlp.training.wait_for_training(timeout=60.0, poll_interval=0.5)
                assert status.training_status == "READY"

                simple = await nlp.inference.simple_inference("заказать пиццу")
                assert simple.intent is not None
                assert simple.intent.path == "/order"

                response = await nlp.inference.inference(
                    InferenceRequest(phrase=PhraseMarkup(text="заказать пиццу"))
                )
                assert response.variants
                assert any(
                    variant.intent is not None and variant.intent.path == "/order"
                    for variant in response.variants
                )

                analyzed = await nlp.inference.analyze(
                    AnalyzeRequest(
                        data=InferenceRequest(phrase=PhraseMarkup(text="заказать пиццу"))
                    )
                )
                assert analyzed.markup.corrected_text
                assert analyzed.inference.variants
                assert any(
                    variant.intent is not None and variant.intent.path == "/order"
                    for variant in analyzed.inference.variants
                )

                found = await nlp.inference.entities_lookup("москва")
                assert found.text == "москва"

                languages = await nlp.inference.detect_language(["привет"])
                assert languages == ["ru"]

                conformed = await nlp.inference.conform("рубль", 5)
                assert isinstance(conformed, str) and conformed
                inflected = await nlp.inference.inflect("рубль", ["gent"])
                assert isinstance(inflected, str) and inflected

                uploaded = await nlp.speller.upload([SpellerEntry(word="пицца", frequency=10)])
                assert any(item.word == "пицца" for item in uploaded)
                spell = await nlp.speller.get()
                assert any(item.word == "пицца" for item in spell)

                exported = await nlp.project.export()
                assert any(item.path == "/order" for item in exported.intents)
                restored = await nlp.project.import_data(exported)
                assert any(item.path == "/order" for item in restored.intents)

                intents_file = await nlp.intents.export_file()
                assert b"/order" in intents_file
                imported = await nlp.intents.import_file(intents_file, strategy="overwrite")
                assert any(item.path == "/order" for item in imported)
        finally:
            with contextlib.suppress(JaicpError):
                await public.projects.delete(project.id)


async def test_nlp_token_lifecycle_e2e() -> None:
    _require("JAICP_BASE_URL", "JAICP_TOKEN", "JAICP_EMAIL", "JAICP_PASSWORD")
    config = JaicpConfig.from_env()
    suffix = uuid.uuid4().hex[:8]
    async with _public_client(config) as public, _web_client(config) as web:
        project = await public.projects.create(ProjectCreate(name=f"e2e-r3-tok-{suffix}"))
        try:
            short = project.short_name
            first = await web.nlp_token.create(short)
            same = await web.nlp_token.get(short)
            assert same == first

            await web.nlp_token.delete(short)
            old_client = NlpDirectClient(config=config, token=first)
            try:
                with pytest.raises(NotFoundError):
                    await old_client.training.status()
            finally:
                await old_client.aclose()

            fresh = await web.nlp_token.get(short)
            assert fresh != first
            async with NlpDirectClient(config=config, token=fresh) as new_client:
                status = await new_client.training.status()
                assert status.training_status is not None
        finally:
            with contextlib.suppress(JaicpError):
                await public.projects.delete(project.id)
