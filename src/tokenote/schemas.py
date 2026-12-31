"""HTTP 接口的请求和响应模型，所有语言共用。"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

Lang = Literal["ja", "en", "zh", "ko"]
PronunciationSystem = Literal["katakana", "pinyin", "romanization", "ipa"]

# Universal Dependencies 通用词性，引擎内部使用
UPos = Literal[
    "ADJ", "ADP", "ADV", "AUX", "CCONJ", "DET", "INTJ", "NOUN", "NUM",
    "PART", "PRON", "PROPN", "PUNCT", "SCONJ", "SYM", "VERB", "X",
]  # fmt: skip

# 对外词性，由 UD 词性归并而来
Pos = Literal["noun", "verb", "adjective", "adverb", "particle", "auxiliary", "other"]


class CamelModel(BaseModel):
    """Python 侧用 snake_case，JSON 用 camelCase。"""

    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)


class TokenizeOptions(BaseModel):
    """引擎专用参数，其他语言会忽略。"""

    mode: Literal["A", "B", "C"] = Field(
        default="C",
        description="仅日语：切分粒度，A 最短，B 居中，C 最长（保留固有名词）",
    )


class TokenizeRequest(BaseModel):
    lang: Lang
    texts: list[str]
    options: TokenizeOptions = Field(default_factory=TokenizeOptions)


class IpaVariants(CamelModel):
    us: str | None = Field(default=None, description="美式 IPA")
    gb: str | None = Field(default=None, description="英式自然发音 IPA")
    rp: str | None = Field(default=None, description="英式播音腔 IPA")


class Pronunciation(CamelModel):
    system: PronunciationSystem = Field(
        description="katakana / pinyin / romanization / ipa"
    )
    text: str = Field(description="默认展示用的读音")
    variants: IpaVariants | None = Field(
        default=None, description="英语三种口音；其他语言省略"
    )


class Morpheme(CamelModel):
    form: str
    lemma: str | None = None
    pos: str | None = Field(default=None, description="日语形态素词性")
    tag: str | None = Field(default=None, description="韩语语素标签")


class Token(CamelModel):
    text: str
    start: int = Field(description="UTF-16 偏移量，包含")
    end: int = Field(description="UTF-16 偏移量，不包含")
    lemma: str
    pos: Pos = Field(
        description="noun / verb / adjective / adverb / particle / auxiliary / other"
    )
    raw_pos: list[str] = Field(description="引擎的原始词性标签")
    pronunciation: Pronunciation | None = Field(default=None, description="读音")
    normalized_form: str | None = Field(default=None, description="日语正规化表记")
    oov: bool | None = Field(default=None, description="日语是否未登录词")
    morphemes: list[Morpheme] | None = Field(
        default=None, description="合并前的形态素或语素"
    )


class TokenizeResult(CamelModel):
    tokens: list[Token]


class TokenizeResponse(CamelModel):
    engine: str
    engine_version: str
    results: list[TokenizeResult] = Field(description="与请求里的 texts 一一对应")


class ErrorResponse(BaseModel):
    error: str
