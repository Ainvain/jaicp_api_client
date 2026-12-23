"""Проверка примеров кода и ссылок пользовательского руководства."""

from __future__ import annotations

import ast
import dataclasses
import importlib
import inspect
import re
import typing
from collections.abc import AsyncGenerator, AsyncIterator, Iterator
from contextlib import AbstractAsyncContextManager, AbstractContextManager
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pydantic
import pytest

import jaicp_api_client
import jaicp_api_client.models as package_models
import jaicp_api_client.nlp as package_nlp
import jaicp_api_client.web as package_web

REPO_ROOT = Path(__file__).resolve().parents[2]
MANUAL_DIR = REPO_ROOT / "docs" / "manual"
README_PATH = REPO_ROOT / "README.md"

pytestmark = pytest.mark.skipif(not MANUAL_DIR.exists(), reason="docs/manual отсутствует в sdist")
MAX_LINES = 150

PUBLIC_MODULE_ALLS = (
    jaicp_api_client.__all__,
    package_models.__all__,
    package_nlp.__all__,
    package_web.__all__,
)
PUBLIC_REPO_URL = "https://github.com/Ainvain/jaicp_api_client"
PLACEHOLDER_RE = re.compile(r"<[a-z][a-z0-9-]*>")
LOCAL_PATH_RE = re.compile(r"/home/|/Users/|/mnt/|[A-Za-z]:\\")
URL_RE = re.compile(r"https?://[^\s\)\]\"'`]+")
FENCED_BLOCK_RE = re.compile(r"^```([a-zA-Z0-9_-]*)\n(.*?)^```\s*$", re.MULTILINE | re.DOTALL)
LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)]+)\)")

# Экспорты пакета, которые встречаются в примерах и нужны для проверки вызовов.
_CLASS_INDEX: dict[str, type[Any]] = {}
_FUNCTION_INDEX: dict[str, Any] = {}
for _name in {
    name
    for mod in (
        jaicp_api_client,
        package_models,
        package_nlp,
        package_web,
    )
    for name in getattr(mod, "__all__", [])
}:
    for _mod in (jaicp_api_client, package_models, package_nlp, package_web):
        if hasattr(_mod, _name):
            _obj = getattr(_mod, _name)
            if inspect.isclass(_obj):
                _CLASS_INDEX[_name] = _obj
            elif inspect.isfunction(_obj):
                _FUNCTION_INDEX[_name] = _obj
            break


def _manual_files() -> list[Path]:
    if not MANUAL_DIR.exists():
        return []
    return sorted(MANUAL_DIR.rglob("*.md"))


def _markdown_files_for_links() -> list[Path]:
    files = _manual_files()
    if README_PATH.exists():
        files.append(README_PATH)
    return files


def _fenced_blocks(text: str) -> list[tuple[str, str]]:
    return [(lang.lower(), body) for lang, body in FENCED_BLOCK_RE.findall(text)]


def _python_blocks(text: str) -> list[str]:
    return [body for lang, body in _fenced_blocks(text) if lang == "python"]


def _module_exists(module_name: str) -> bool:
    try:
        importlib.import_module(module_name)
    except ImportError:
        return False
    return True


def _imported_name_allowed(module_name: str, name: str) -> bool:
    module = importlib.import_module(module_name)
    module_all = getattr(module, "__all__", None)
    if module_all is not None:
        return name in module_all and hasattr(module, name)
    return any(name in all_names for all_names in PUBLIC_MODULE_ALLS) and hasattr(module, name)


def _check_imports(tree: ast.AST, source_name: str) -> None:
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.level:
                raise AssertionError(f"{source_name}: относительный импорт запрещён")
            if not node.module:
                continue
            if node.module == "jaicp_api_client" or node.module.startswith("jaicp_api_client."):
                assert _module_exists(node.module), f"{source_name}: нет модуля {node.module}"
                for alias in node.names:
                    message = f"{source_name}: нет экспорта {node.module}.{alias.name}"
                    allowed = alias.name == "*" or _imported_name_allowed(node.module, alias.name)
                    assert allowed, message
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "jaicp_api_client" or alias.name.startswith("jaicp_api_client."):
                    assert _module_exists(alias.name), f"{source_name}: нет модуля {alias.name}"


def _resolve_annotation(annotation: Any) -> type[Any] | None:
    if annotation is inspect.Signature.empty or annotation is None:
        return None
    if isinstance(annotation, str):
        return _CLASS_INDEX.get(annotation.split("|")[0].strip())
    if inspect.isclass(annotation):
        return annotation if annotation in _CLASS_INDEX.values() else None
    origin = typing.get_origin(annotation)
    args = typing.get_args(annotation)
    context_origins = {
        AsyncIterator,
        AsyncGenerator,
        Iterator,
        AbstractAsyncContextManager,
        AbstractContextManager,
    }
    if origin in context_origins and args:
        return _resolve_annotation(args[0])
    if origin is typing.Annotated and args:
        return _resolve_annotation(args[0])
    if origin in (typing.Union, getattr(typing, "UnionType", object)):
        for arg in args:
            resolved = _resolve_annotation(arg)
            if resolved is not None:
                return resolved
    return None


def _return_annotation(obj: Any) -> type[Any] | None:
    try:
        hints = typing.get_type_hints(obj)
    except Exception:
        hints = {}
    annotation = hints.get("return", inspect.signature(obj).return_annotation)
    return _resolve_annotation(annotation)


def _signature_of_callable(obj: Any, *, drop_first: bool = False) -> inspect.Signature:
    sig = inspect.signature(obj)
    if drop_first:
        params = list(sig.parameters.values())
        if params and params[0].name in {"self", "cls"}:
            sig = sig.replace(parameters=params[1:])
    return sig


def _class_attr_static(cls: type[Any], attr: str) -> Any:
    for base in cls.__mro__:
        if attr in base.__dict__:
            return base.__dict__[attr]
    return None


def _method_return_type(cls: type[Any], attr: str) -> type[Any] | None:
    raw = _class_attr_static(cls, attr)
    if isinstance(raw, property):
        try:
            hints = typing.get_type_hints(raw.fget)
        except Exception:
            return None
        return _resolve_annotation(hints.get("return"))
    if isinstance(raw, classmethod):
        return _return_annotation(raw.__func__)
    if isinstance(raw, staticmethod):
        return _return_annotation(raw.__func__)
    if inspect.isfunction(raw):
        return _return_annotation(raw)
    return None


def _type_hints(cls: type[Any]) -> dict[str, Any]:
    try:
        return typing.get_type_hints(cls)
    except Exception:
        return {}


def _resolve_attr(receiver: type[Any], attr: str, source_name: str) -> type[Any] | None:
    if issubclass(receiver, pydantic.BaseModel):
        fields = receiver.model_fields
        if attr in fields:
            return _resolve_annotation(fields[attr].annotation)
        if hasattr(receiver, attr):
            return _method_return_type(receiver, attr)
        raise AssertionError(f"{source_name}: у {receiver.__name__} нет поля/свойства {attr}")
    hints = _type_hints(receiver)
    if attr in hints:
        return _resolve_annotation(hints[attr])
    raw = _class_attr_static(receiver, attr)
    if raw is not None or hasattr(receiver, attr):
        return _method_return_type(receiver, attr)
    raise AssertionError(f"{source_name}: у {receiver.__name__} нет атрибута {attr}")


def _call_target_type(
    node: ast.expr, env: dict[str, type[Any]], source_name: str
) -> type[Any] | None:
    if isinstance(node, ast.Await):
        return _call_target_type(node.value, env, source_name)
    if isinstance(node, ast.Call):
        return _resolve_call_type(node, env, source_name)
    if isinstance(node, ast.Name):
        return env.get(node.id)
    if isinstance(node, ast.Attribute):
        base = _expr_type(node.value, env, source_name)
        if base is None:
            return None
        return _resolve_attr(base, node.attr, source_name)
    return None


def _expr_type(node: ast.expr, env: dict[str, type[Any]], source_name: str) -> type[Any] | None:
    if isinstance(node, ast.Name):
        return env.get(node.id)
    if isinstance(node, ast.Attribute):
        base = _expr_type(node.value, env, source_name)
        if base is None:
            return None
        return _resolve_attr(base, node.attr, source_name)
    if isinstance(node, ast.Await):
        if isinstance(node.value, ast.Call):
            return _resolve_call_type(node.value, env, source_name)
        return _expr_type(node.value, env, source_name)
    if isinstance(node, ast.Call):
        return _resolve_call_type(node, env, source_name)
    return None


def _check_call_args(
    sig: inspect.Signature,
    node: ast.Call,
    source_name: str,
    label: str,
) -> None:
    has_star = any(isinstance(arg, ast.Starred) for arg in node.args)
    has_double_star = any(kw.arg is None for kw in node.keywords)
    if has_star or has_double_star:
        try:
            sig.bind_partial(*node.args, **{kw.arg: object() for kw in node.keywords if kw.arg})
        except TypeError as exc:
            raise AssertionError(f"{source_name}: неверный вызов {label}: {exc}") from exc
        return
    try:
        sig.bind(*node.args, **{kw.arg: object() for kw in node.keywords})
    except TypeError as exc:
        raise AssertionError(f"{source_name}: неверный вызов {label}: {exc}") from exc


def _check_model_constructor(cls: type[Any], node: ast.Call, source_name: str) -> None:
    label = cls.__name__
    if issubclass(cls, pydantic.BaseModel):
        if node.args:
            raise AssertionError(f"{source_name}: {label} принимает только именованные поля")
        fields = cls.model_fields
        allowed: set[str] = set(fields)
        required: set[str] = set()
        for field_name, field in fields.items():
            allowed.add(field_name)
            if isinstance(field.alias, str) and field.alias:
                allowed.add(field.alias)
            if isinstance(field.validation_alias, str) and field.validation_alias:
                allowed.add(field.validation_alias)
            if field.is_required():
                required.add(field_name)
        has_double_star = False
        provided: set[str] = set()
        for kw in node.keywords:
            if kw.arg is None:
                has_double_star = True
                continue
            assert kw.arg in allowed, f"{source_name}: у модели {label} нет поля {kw.arg}"
            provided.add(kw.arg)
        if not has_double_star:
            for field_name in required:
                field = fields[field_name]
                names = {field_name}
                for alias_value in (field.alias, field.validation_alias):
                    if isinstance(alias_value, str):
                        names.add(alias_value)
                message = f"{source_name}: в {label} не задано обязательное поле {field_name}"
                assert provided & names, message
        return
    if dataclasses.is_dataclass(cls):
        fields = dataclasses.fields(cls)
        allowed = {f.name for f in fields}
        required = {
            f.name
            for f in fields
            if f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING
        }
        for kw in node.keywords:
            if kw.arg is None:
                continue
            assert kw.arg in allowed, f"{source_name}: у dataclass {label} нет поля {kw.arg}"
        if not any(kw.arg is None for kw in node.keywords) and not any(
            isinstance(arg, ast.Starred) for arg in node.args
        ):
            provided = {kw.arg for kw in node.keywords}
            for i, field in enumerate(fields):
                if i < len(node.args):
                    provided.add(field.name)
            for name in required:
                assert name in provided, f"{source_name}: в {label} не задано поле {name}"
        return
    _check_call_args(inspect.signature(cls), node, source_name, label)


def _resolve_call_type(
    node: ast.Call,
    env: dict[str, type[Any]],
    source_name: str,
) -> type[Any] | None:
    func = node.func
    if isinstance(func, ast.Name):
        target = env.get(func.id)
        if target is not None:
            if inspect.isclass(target):
                _check_model_constructor(target, node, source_name)
                return target
            return None
        obj = _CLASS_INDEX.get(func.id)
        if obj is not None:
            _check_model_constructor(obj, node, source_name)
            return obj
        function = _FUNCTION_INDEX.get(func.id)
        if function is not None:
            sig = _signature_of_callable(function)
            _check_call_args(sig, node, source_name, func.id)
            return _return_annotation(function)
        return None
    if isinstance(func, ast.Attribute):
        receiver = _expr_type(func.value, env, source_name)
        if receiver is None:
            return None
        raw = _class_attr_static(receiver, func.attr)
        if raw is None and not hasattr(receiver, func.attr):
            raise AssertionError(
                f"{source_name}: у {receiver.__name__} нет метода/свойства {func.attr}"
            )
        if isinstance(raw, property):
            raise AssertionError(
                f"{source_name}: свойство {receiver.__name__}.{func.attr} не вызывается"
            )
        # Конструктор модели вызывают по имени класса через переменную, не через атрибут.
        bound = getattr(receiver, func.attr)
        if inspect.isclass(bound):
            _check_model_constructor(bound, node, source_name)
            return bound
        sig = _signature_of_callable(bound, drop_first=inspect.isfunction(bound))
        _check_call_args(sig, node, source_name, f"{receiver.__name__}.{func.attr}")
        return _method_return_type(receiver, func.attr)
    return None


def _check_stmt(stmt: ast.stmt, env: dict[str, type[Any]], source: str) -> None:
    if isinstance(stmt, ast.Assign):
        _check_expr(stmt.value, env, source)
        value_type = _expr_type(stmt.value, env, source)
        if value_type is not None:
            for target in stmt.targets:
                if isinstance(target, ast.Name):
                    env[target.id] = value_type
        return
    if isinstance(stmt, ast.AnnAssign):
        if stmt.value is not None:
            _check_expr(stmt.value, env, source)
            value_type = _expr_type(stmt.value, env, source)
            if value_type is not None and isinstance(stmt.target, ast.Name):
                env[stmt.target.id] = value_type
        return
    if isinstance(stmt, ast.AsyncWith):
        for item in stmt.items:
            target_type = _call_target_type(item.context_expr, env, source)
            if isinstance(item.context_expr, ast.Call):
                _resolve_call_type(item.context_expr, env, source)
            if target_type is not None and isinstance(item.optional_vars, ast.Name):
                env[item.optional_vars.id] = target_type
        for child in stmt.body:
            _check_stmt(child, env, source)
        return
    if isinstance(stmt, ast.With):
        for item in stmt.items:
            target_type = _call_target_type(item.context_expr, env, source)
            if target_type is not None and isinstance(item.optional_vars, ast.Name):
                env[item.optional_vars.id] = target_type
        for child in stmt.body:
            _check_stmt(child, env, source)
        return
    if isinstance(stmt, ast.Expr):
        _check_expr(stmt.value, env, source)
        return
    if isinstance(stmt, ast.Return):
        if stmt.value is not None:
            _check_expr(stmt.value, env, source)
        return
    if isinstance(stmt, ast.If):
        _check_expr(stmt.test, env, source)
        for child in (*stmt.body, *stmt.orelse):
            _check_stmt(child, env, source)
        return
    if isinstance(stmt, ast.For):
        _check_expr(stmt.iter, env, source)
        for child in (*stmt.body, *stmt.orelse):
            _check_stmt(child, env, source)
        return
    if isinstance(stmt, ast.AsyncFor):
        _check_expr(stmt.iter, env, source)
        iterable_type = _expr_type(stmt.iter, env, source)
        if iterable_type is not None and isinstance(stmt.target, ast.Name):
            anext = getattr(iterable_type, "__anext__", None)
            if anext is not None:
                element_type = _return_annotation(anext)
                if element_type is not None:
                    env[stmt.target.id] = element_type
        for child in (*stmt.body, *stmt.orelse):
            _check_stmt(child, env, source)
        return
    if isinstance(stmt, ast.Try):
        for child in (*stmt.body, *stmt.orelse, *stmt.finalbody):
            _check_stmt(child, env, source)
        for handler in stmt.handlers:
            for child in handler.body:
                _check_stmt(child, env, source)
        return
    if isinstance(stmt, ast.FunctionDef | ast.AsyncFunctionDef):
        local_env = dict(env)
        for child in stmt.body:
            _check_stmt(child, local_env, source)
        return
    if isinstance(stmt, ast.Raise) and stmt.exc is not None:
        _check_expr(stmt.exc, env, source)


def _check_expr(expr: ast.expr, env: dict[str, type[Any]], source: str) -> None:
    if isinstance(expr, ast.Call):
        _resolve_call_type(expr, env, source)
        for arg in expr.args:
            _check_expr(arg, env, source)
        for kw in expr.keywords:
            _check_expr(kw.value, env, source)
        return
    if isinstance(expr, ast.Await):
        _check_expr(expr.value, env, source)
        return
    if isinstance(expr, ast.Attribute):
        base = _expr_type(expr.value, env, source)
        if base is not None:
            _resolve_attr(base, expr.attr, source)
        else:
            _check_expr(expr.value, env, source)
        return
    for child in ast.iter_child_nodes(expr):
        if isinstance(child, ast.expr):
            _check_expr(child, env, source)


def _check_signatures_and_models(source: str, source_name: str) -> None:
    tree = ast.parse(source, filename=source_name)
    _check_imports(tree, source_name)
    env: dict[str, type[Any]] = {}
    for stmt in tree.body:
        _check_stmt(stmt, env, source_name)


def test_manual_index_exists() -> None:
    assert (MANUAL_DIR / "README.md").is_file()


def test_all_files_fit_line_limit() -> None:
    for path in _manual_files():
        lines = path.read_text(encoding="utf-8").splitlines()
        assert len(lines) <= MAX_LINES, f"{path}: {len(lines)} строк"


def test_readme_is_short() -> None:
    readme = MANUAL_DIR.parents[1] / "README.md"
    assert len(readme.read_text(encoding="utf-8").splitlines()) <= MAX_LINES


def test_python_blocks_compile_and_imports_resolve() -> None:
    for path in _manual_files():
        for index, block in enumerate(_python_blocks(path.read_text(encoding="utf-8")), start=1):
            source_name = f"{path.relative_to(REPO_ROOT)}:python{index}"
            try:
                compile(block, source_name, "exec")
            except SyntaxError as exc:  # pragma: no cover - сообщение для отладки
                raise AssertionError(f"{source_name}: синтаксическая ошибка: {exc}") from exc
            tree = ast.parse(block, filename=source_name)
            _check_imports(tree, source_name)


def test_example_calls_match_signatures_and_models() -> None:
    for path in _manual_files():
        for index, block in enumerate(_python_blocks(path.read_text(encoding="utf-8")), start=1):
            _check_signatures_and_models(block, f"{path.relative_to(REPO_ROOT)}:python{index}")


def _is_allowed_code_url(url: str) -> bool:
    normalized = url.removeprefix("git+")
    parts = urlsplit(normalized)
    if parts.scheme != "https" or not parts.hostname:
        return False
    if parts.username is not None or parts.password is not None or parts.port is not None:
        return False
    host = parts.hostname
    if PLACEHOLDER_RE.fullmatch(host):
        return "@" not in parts.netloc
    if host in {"example.invalid", "example.com"} or host.endswith(
        (".example.invalid", ".example.com")
    ):
        return True
    return (
        parts.netloc == "github.com"
        and host == "github.com"
        and parts.path.rstrip("/") in {"/Ainvain/jaicp_api_client", "/Ainvain/jaicp_api_client.git"}
    )


def test_public_repo_url_allowlist() -> None:
    assert _is_allowed_code_url("git+https://github.com/Ainvain/jaicp_api_client")
    assert _is_allowed_code_url("https://github.com/Ainvain/jaicp_api_client")
    assert _is_allowed_code_url("https://github.com/Ainvain/jaicp_api_client.git")
    assert _is_allowed_code_url("https://<host>")
    assert _is_allowed_code_url("https://example.invalid/api")
    assert _is_allowed_code_url("https://example.com/x")
    for bad in (
        "https://github.com/other/repo",
        "https://github.com/Ainvain/jaicp_api_client.git.evil.org",
        "https://github.com/Ainvain/jaicp_api_client/../../evil",
        "https://example.com.evil.org/x",
        "https://<host>@evil.org/x",
        "https://example.invalid@evil.org/x",
        "http://github.com/Ainvain/jaicp_api_client",
        "https://github.com:443/Ainvain/jaicp_api_client",
    ):
        assert not _is_allowed_code_url(bad), bad


def test_no_local_paths_or_real_hosts() -> None:
    checked = [*_manual_files(), README_PATH]
    for path in checked:
        text = path.read_text(encoding="utf-8")
        assert not LOCAL_PATH_RE.search(text), f"{path}: локальный путь в документации"
        for lang, body in _fenced_blocks(text):
            if lang not in {"python", "bash", "sh"}:
                continue
            for url in URL_RE.findall(body):
                assert _is_allowed_code_url(url), f"{path}: реальный URL в блоке {lang}: {url}"


def _is_allowed_secret_value(node: ast.expr, safe_vars: set[str]) -> bool:
    if isinstance(node, ast.Constant):
        if not isinstance(node.value, str):
            return True
        value = node.value
        return bool(PLACEHOLDER_RE.fullmatch(value)) or (
            "example.invalid" in value or "example.com" in value
        )
    if isinstance(node, ast.JoinedStr):
        return all(
            _is_allowed_secret_value(part, safe_vars)
            for part in node.values
            if isinstance(part, ast.Constant)
        ) and all(
            _is_allowed_secret_value(part.value, safe_vars)
            for part in node.values
            if isinstance(part, ast.FormattedValue)
        )
    if isinstance(node, ast.List | ast.Tuple | ast.Set):
        return all(_is_allowed_secret_value(item, safe_vars) for item in node.elts)
    if isinstance(node, ast.BinOp):
        return _is_allowed_secret_value(node.left, safe_vars) and _is_allowed_secret_value(
            node.right, safe_vars
        )
    if isinstance(node, ast.Subscript):
        return "environ" in ast.unparse(node) or "getenv" in ast.unparse(node)
    if isinstance(node, ast.Call):
        dumped = ast.unparse(node)
        if "os.environ.get" in dumped or "os.getenv" in dumped:
            return len(node.args) <= 1 and not node.keywords
        # Вызов метода получения токена из NlpTokenService — не литерал.
        return "nlp_token.get" in dumped or "nlp_token.create" in dumped
    if isinstance(node, ast.Name):
        return node.id in safe_vars
    if isinstance(node, ast.Await):
        return _is_allowed_secret_value(node.value, safe_vars)
    return False


def _is_secret_name(name: str) -> bool:
    for part in ("token", "password", "secret"):
        if re.search(rf"(?:^|_){part}(?:_|$)", name, re.IGNORECASE):
            return True
    return False


def test_secret_literals_are_placeholders() -> None:
    for path in [*_manual_files(), README_PATH]:
        for index, block in enumerate(_python_blocks(path.read_text(encoding="utf-8")), start=1):
            source_name = f"{path.relative_to(REPO_ROOT)}:python{index}"
            tree = ast.parse(block, filename=source_name)
            safe_vars: set[str] = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Assign):
                    for target in node.targets:
                        if isinstance(target, ast.Name) and _is_secret_name(target.id):
                            message = f"{source_name}: небезопасный секрет в переменной {target.id}"
                            assert _is_allowed_secret_value(node.value, safe_vars), message
                            safe_vars.add(target.id)
                elif isinstance(node, ast.Call):
                    fname = ""
                    if isinstance(node.func, ast.Name):
                        fname = node.func.id
                    elif isinstance(node.func, ast.Attribute):
                        fname = node.func.attr
                    if fname in {"BearerAuth", "WebSessionAuth", "Secret"}:
                        for arg in node.args:
                            message = f"{source_name}: небезопасный литерал в {fname}"
                            assert _is_allowed_secret_value(arg, safe_vars), message
                    for kw in node.keywords:
                        if kw.arg and _is_secret_name(kw.arg):
                            message = f"{source_name}: небезопасный параметр {kw.arg}"
                            assert _is_allowed_secret_value(kw.value, safe_vars), message


def test_relative_links_resolve() -> None:
    for path in _markdown_files_for_links():
        text = path.read_text(encoding="utf-8")
        for target_raw in LINK_RE.findall(text):
            target = target_raw.strip().split()[0].strip("<>")
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target_path = target.split("#", 1)[0]
            if not target_path:
                continue
            resolved = (path.parent / target_path).resolve()
            assert resolved.exists(), f"{path}: битая ссылка {target}"
