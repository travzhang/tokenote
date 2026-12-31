"""分词引擎。

每个模块提供一个 Engine 类，构造时加载词典或模型。
新增语言：在 schemas.Lang 加语言代码，再在 _MODULES 注册模块。
"""

from collections.abc import Iterable
from importlib import import_module
from typing import Protocol, get_args

from tokenote.schemas import Lang, Token, TokenizeOptions


class Engine(Protocol):
    name: str
    version: str

    def tokenize(self, texts: list[str], options: TokenizeOptions) -> list[list[Token]]:
        """返回值与 texts 一一对应，会被多个线程同时调用。"""
        ...


_MODULES: dict[Lang, str] = {
    "ja": "tokenote.engines.ja",
    "en": "tokenote.engines.en",
    "zh": "tokenote.engines.zh",
    "ko": "tokenote.engines.ko",
}


def parse_langs(value: str) -> list[Lang]:
    """解析 LANGS 环境变量，例如 "ja,en"。"""
    langs = [lang.strip() for lang in value.split(",") if lang.strip()]
    unknown = [lang for lang in langs if lang not in _MODULES]
    if unknown or not langs:
        raise ValueError(
            f"LANGS 无效: {value!r}，可选值: {', '.join(get_args(Lang))}"
        )
    return langs


def load_engines(langs: Iterable[Lang]) -> dict[Lang, Engine]:
    # 按需导入，未启用的语言不占内存
    return {lang: import_module(_MODULES[lang]).Engine() for lang in langs}
