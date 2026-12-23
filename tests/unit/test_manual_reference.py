"""Проверка полноты справочника пользовательского руководства."""

from __future__ import annotations

import dataclasses
import enum
import inspect
import re
import typing
from pathlib import Path
from typing import Any

import pydantic
import pytest
from pydantic.alias_generators import to_camel

import jaicp_api_client as root
import jaicp_api_client.models as models
import jaicp_api_client.nlp as nlp
import jaicp_api_client.web as web

REPO_ROOT = Path(__file__).resolve().parents[2]
REFERENCE_DIR = REPO_ROOT / "docs" / "manual" / "reference"
EXPORTED_MODULES = (root, models, nlp, web)

pytestmark = pytest.mark.skipif(
    not REFERENCE_DIR.exists(), reason="docs/manual отсутствует в sdist"
)

SECTION_HEADING_RE = re.compile(r"^###\s+(.+?)\s*$")
GROUP_HEADING_RE = re.compile(r"^##\s+")
FIELD_ROW_RE = re.compile(
    r"^\|\s*`(?P<field>[^`]+)`\s*\|\s*`(?P<type>[^`]*)`\s*\|\s*"
    r"(?P<required>да|нет)\s*\|\s*(?P<description>.*?)\s*\|\s*$"
)
ENUM_ROW_RE = re.compile(r"^\|\s*`(?P<name>[^`]+)`\s*\|\s*`(?P<value>[^`]*)`\s*\|")


def _load_sections() -> dict[str, str]:
    if not REFERENCE_DIR.exists():
        return {}
    sections: dict[str, str] = {}
    for path in sorted(REFERENCE_DIR.glob("*.md")):
        if path.name == "README.md":
            continue
        current: str | None = None
        lines: list[str] = []
        in_fence = False
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("```"):
                in_fence = not in_fence
                if current is not None:
                    lines.append(line)
                continue
            if not in_fence:
                match = SECTION_HEADING_RE.match(line)
                if match:
                    if current is not None:
                        message = f"повторный заголовок ### {current} в {path}"
                        assert current not in sections, message
                        sections[current] = "\n".join(lines)
                    current = match.group(1).strip()
                    lines = []
                    continue
                if GROUP_HEADING_RE.match(line):
                    if current is not None:
                        message = f"повторный заголовок ### {current} в {path}"
                        assert current not in sections, message
                        sections[current] = "\n".join(lines)
                    current = None
                    lines = []
                    continue
            if current is not None:
                lines.append(line)
        if current is not None:
            assert current not in sections, f"повторный заголовок ### {current} в {path}"
            sections[current] = "\n".join(lines)
    return sections


def _symbol(name: str) -> Any:
    for module in EXPORTED_MODULES:
        if hasattr(module, name):
            return getattr(module, name)
    raise AssertionError(f"нет экспорта {name}")


def _own_members(cls: type[Any]) -> tuple[set[str], set[str]]:
    methods: set[str] = set()
    properties: set[str] = set()
    for name, raw in cls.__dict__.items():
        if name.startswith("_"):
            continue
        if isinstance(raw, property):
            properties.add(name)
        elif (
            isinstance(raw, classmethod | staticmethod) or inspect.isfunction(raw) or callable(raw)
        ):
            methods.add(name)
    return methods, properties


def _model_fields(
    cls: type[Any],
) -> dict[str, tuple[str, bool, str | None, Any]] | None:
    if issubclass(cls, pydantic.BaseModel):
        result: dict[str, tuple[str, bool, str | None, Any]] = {}
        for name, field in cls.model_fields.items():
            annotation = field.annotation
            type_text = (
                getattr(annotation, "__name__", None)
                or str(annotation).replace("typing.", "")
                or "Any"
            )
            alias = field.alias if isinstance(field.alias, str) else None
            result[name] = (str(type_text), field.is_required(), alias, field.default)
        return result
    if dataclasses.is_dataclass(cls):
        result = {}
        for field in dataclasses.fields(cls):
            type_text = field.type if isinstance(field.type, str) else repr(field.type)
            required = (
                field.default is dataclasses.MISSING
                and field.default_factory is dataclasses.MISSING
            )
            default = dataclasses.MISSING if required else field.default
            result[field.name] = (type_text.split(".")[-1], required, None, default)
        return result
    return None


def _table_rows(section: str, pattern: re.Pattern[str]) -> dict[str, re.Match[str]]:
    rows: dict[str, re.Match[str]] = {}
    in_fence = False
    for line in section.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = pattern.match(line)
        if match:
            rows[match.groupdict().get("field") or match.groupdict()["name"]] = match
    return rows


def _collect_type_names(annotation: Any) -> set[str]:
    names: set[str] = set()
    if isinstance(annotation, type):
        names.add(annotation.__name__)
        return names
    origin = typing.get_origin(annotation)
    args = typing.get_args(annotation)
    if origin is typing.Annotated and args:
        return _collect_type_names(args[0])
    if origin is typing.Union or str(origin) == "types.UnionType":
        for arg in args:
            names |= _collect_type_names(arg)
        return names
    for arg in args:
        names |= _collect_type_names(arg)
    return names


def _check_enum(section: str, cls: type[enum.Enum]) -> None:
    rows = _table_rows(section, ENUM_ROW_RE)
    for member_name, member in cls.__members__.items():
        assert member_name in rows, f"в разделе {cls.__name__} нет члена {member_name}"
        value = str(member.value)
        message = f"в разделе {cls.__name__} неверное значение {member_name}: {value}"
        assert rows[member_name].group("value") == value, message


def _check_constant(section: str, name: str, value: Any) -> None:
    for item in value:
        text = str(item)
        assert f"`{text}`" in section, f"в разделе {name} нет значения {text!r}"


def check_symbol(name: str) -> None:
    sections = _load_sections()
    assert name in sections, f"нет раздела ### {name} в docs/manual/reference/"
    section = sections[name]
    obj = _symbol(name)
    if inspect.isclass(obj) and issubclass(obj, enum.Enum):
        _check_enum(section, obj)
        return
    if inspect.isclass(obj):
        methods, properties = _own_members(obj)
        for method_name in methods:
            raw = obj.__dict__[method_name]
            function = raw.__func__ if isinstance(raw, classmethod | staticmethod) else raw
            prefix = "async " if inspect.iscoroutinefunction(function) else ""
            pattern = re.compile(rf"^- `{prefix}{re.escape(method_name)}\(", re.MULTILINE)
            message = f"в разделе {name} нет метода {method_name} с правильным async"
            assert pattern.search(section), message
        for property_name in properties:
            pattern = re.compile(rf"^- `{re.escape(property_name)}`", re.MULTILINE)
            assert pattern.search(section), f"в разделе {name} нет свойства {property_name}"
        fields = _model_fields(obj)
        if fields is not None:
            rows = _table_rows(section, FIELD_ROW_RE)
            for field_name, (field_type, required, alias, default) in fields.items():
                assert field_name in rows, f"в разделе {name} нет поля {field_name}"
                row = rows[field_name]
                assert row.group("type").strip(), f"в разделе {name} пустой тип поля {field_name}"
                expected = "да" if required else "нет"
                assert row.group("required") == expected, (
                    f"в разделе {name} неверная обязательность поля {field_name}: "
                    f"ожидалось {expected}"
                )
                assert field_type, f"в разделе {name} не удалось определить тип {field_name}"
                description = row.group("description")
                if alias and alias != to_camel(field_name) and alias != field_name:
                    message = f"в разделе {name} не указан JSON-алиас {alias} поля {field_name}"
                    assert f"JSON-алиас: `{alias}`" in description, message
                if (
                    not required
                    and default is not None
                    and default is not pydantic.fields.PydanticUndefined
                    and default is not dataclasses.MISSING
                    and not callable(default)
                ):
                    message = f"в разделе {name} не указано значение по умолчанию поля {field_name}"
                    assert "по умолчанию" in description and str(default) in description, message
        return
    if inspect.isfunction(obj):
        signature = inspect.signature(obj)
        for parameter_name, parameter in signature.parameters.items():
            assert parameter_name in section, f"в разделе {name} нет параметра {parameter_name}"
            if parameter.default is not inspect.Signature.empty:
                default_text = repr(parameter.default)
                assert default_text in section, (
                    f"в разделе {name} не указано значение по умолчанию {default_text} "
                    f"параметра {parameter_name}"
                )
        return
    if isinstance(obj, typing.TypeAliasType):
        for type_name in _collect_type_names(obj.__value__):
            assert f"`{type_name}`" in section, f"в разделе {name} нет типа {type_name}"
        return
    if isinstance(obj, tuple | list):
        _check_constant(section, name, obj)
        return
    if isinstance(obj, str):
        if name == "__version__":
            assert "версии" in section.lower(), "в разделе __version__ нет описания версии"
            return
        assert obj in section, f"в разделе {name} нет значения {obj}"
        return
    raise AssertionError(f"неизвестный тип экспорта {name}: {type(obj).__name__}")


def test_config_http() -> None:
    for name in (
        "JaicpConfig",
        "HttpTransport",
        "Auth",
        "BearerAuth",
        "WebSessionAuth",
        "Secret",
        "mask_url",
        "__version__",
    ):
        check_symbol(name)


def test_errors() -> None:
    for name in (
        "AccountSwitchError",
        "ApiError",
        "AuthenticationError",
        "ChatChannelNotFoundError",
        "ChatError",
        "ChatPlatformError",
        "ChatStateNotFoundError",
        "ChatValidationError",
        "ConfigurationError",
        "DeployError",
        "DeployPlatformError",
        "DeploySyntaxError",
        "DeployTestsFailedError",
        "DeployTimeoutError",
        "JaicpError",
        "ModelDecodeError",
        "NlpTrainingError",
        "NotFoundError",
        "RateLimitError",
        "ReportError",
        "ReportGenerationError",
        "ReportParseError",
        "ReportPlatformError",
        "ReportTimeoutError",
        "ResponseDecodeError",
        "ServerError",
        "TestWidgetTimeoutError",
        "TransportError",
    ):
        check_symbol(name)


def test_models_base_enums() -> None:
    for name in (
        "ApiModel",
        "parse_into",
        "parse_list_into",
        "parse_string_list",
        "Pagination",
        "ProjectSortField",
        "AnalyticsFilter",
        "ANALYTICS_SECTIONS",
        "AUTOMATION_STATUS_OPTIONS",
        "BOT_CHANNELS_TYPES",
        "CALLS_BOT_CHANNEL_TYPES",
        "CLASSIFICATION_ALGORITHMS",
        "ENVIRONMENTS",
        "INTENT_IMPORT_STRATEGIES",
        "INTERVAL_TYPES",
        "KNOWN_CHANNEL_TYPES",
        "LOCALES",
        "NAMED_ENTITY_RECORD_TYPES",
        "NAMED_ENTITY_TYPES",
        "PROJECT_CATEGORIES",
        "PROJECT_WARNINGS",
        "REPORT_FILE_TYPES",
        "REPORT_FILTER_KEYS",
        "REPORT_TASK_STATUSES",
        "REPOSITORY_AUTH_TYPES",
        "TRAINING_STATUSES",
        "TRANSFER_TO_OPERATOR_METHODS",
        "TRANSFER_TO_OPERATOR_OPTIONS",
    ):
        check_symbol(name)


def test_all_exports_covered() -> None:
    all_names: set[str] = set()
    for module in EXPORTED_MODULES:
        all_names.update(getattr(module, "__all__", []))
    sections = _load_sections()
    for name in all_names:
        check_symbol(name)
    extra = set(sections) - all_names
    assert not extra, f"лишние разделы в справочнике: {sorted(extra)}"
