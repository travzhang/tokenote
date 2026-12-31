"""英语：spaCy。

IPA 优先查内置词典：美式用 en_US，播音腔 RP 用 en_UK。
同形异音词按 spaCy 的词性和时态选读音。英式自然发音 GB 用 espeak-ng。
"""

from threading import Lock
from typing import get_args

import spacy
from spacy.tokens import Doc

from tokenote.pos import to_pos
from tokenote.pronounce import english_ipa, load_ipa_dicts, require_espeak
from tokenote.schemas import IpaVariants, Pronunciation, Token, TokenizeOptions, UPos
from tokenote.text import utf16_offsets

_UPOS = frozenset(get_args(UPos))


def to_upos(pos: str) -> UPos:
    """spaCy 的 pos_ 已经是 UD 词性；接口之外的值（例如空字符串）返回 X。"""
    return pos if pos in _UPOS else "X"


class Engine:
    name = "spacy"
    version = spacy.__version__

    def __init__(self) -> None:
        require_espeak()
        self._us, self._rp = load_ipa_dicts()
        # 接口用不到实体识别，去掉后更快。
        # parser 不能去掉：have / do 等词标成 VERB 还是 AUX 取决于句法分析的结果
        self._nlp = spacy.load("en_core_web_sm", exclude=["ner"])
        # memory_zone 不能嵌套或并发进入，所以一次只处理一个请求
        self._lock = Lock()

    def tokenize(self, texts: list[str], options: TokenizeOptions) -> list[list[Token]]:
        # memory_zone 结束时释放本次请求产生的词汇，否则常驻进程的内存会随新词不断增长。
        # Doc 离开 memory_zone 后失效，所以必须在里面转换成 Token
        with self._lock, self._nlp.memory_zone():
            return [_to_tokens(doc, self._us, self._rp) for doc in self._nlp.pipe(texts)]


def _to_tokens(
    doc: Doc, us_dict: dict[str, list[str]], rp_dict: dict[str, list[str]]
) -> list[Token]:
    offsets = utf16_offsets(doc.text)
    tokens = []
    for token in doc:
        if token.is_space:
            continue
        ipa = english_ipa(
            token.text,
            token.lemma_,
            token.tag_,
            us_dict,
            rp_dict,
            sentence=token.sent.text,
            auxiliaries=tuple(
                child.lemma_.lower() if child.lemma_.lower() == "have" else child.text.lower()
                for child in token.children
                if child.dep_.startswith("aux")
            ),
            dep=token.dep_,
        )
        pronunciation = None
        if ipa:
            pronunciation = Pronunciation(
                system="ipa",
                text=ipa.get("us") or ipa.get("gb") or ipa.get("rp") or "",
                variants=IpaVariants(**ipa),
            )
        tokens.append(
            Token(
                text=token.text,
                start=offsets[token.idx],
                end=offsets[token.idx + len(token.text)],
                lemma=token.lemma_,
                pos=to_pos(to_upos(token.pos_)),
                raw_pos=[token.tag_],
                pronunciation=pronunciation,
            )
        )
    return tokens
