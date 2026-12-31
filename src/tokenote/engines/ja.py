"""日语：Sudachi。

Sudachi 按形态素切开，活用会拆成词干、助动词和て形。
这里把同一段活用收成一个 token：行きます、食べています、高かった、静かです。
形状詞可能名词后面接だ、です一类助动词时，也按形状词收成一块：普通です、一般的な。
サ変连同前面的名词一起合并：民営化されました。
合并前的形态素放在 morphemes。
"""

from collections.abc import Sequence
from dataclasses import dataclass
from importlib.metadata import version

from sudachipy import Dictionary, Tokenizer

from tokenote.pos import to_pos
from tokenote.schemas import Morpheme, Pronunciation, Token, TokenizeOptions, UPos
from tokenote.text import InvalidTextError, utf16_offsets

# Sudachi 对单条文本的上限（UTF-8 字节）
MAX_TEXT_BYTES = 49149

# Sudachi 词性前缀 → UD 词性，最长前缀优先。
_UPOS: dict[tuple[str, ...], UPos] = {
    ("名詞",): "NOUN",
    ("名詞", "固有名詞"): "PROPN",
    ("名詞", "数詞"): "NUM",
    ("名詞", "助動詞語幹"): "AUX",
    ("代名詞",): "PRON",
    ("動詞",): "VERB",
    ("形容詞",): "ADJ",
    ("形状詞",): "ADJ",
    ("形状詞", "助動詞語幹"): "AUX",
    ("連体詞",): "DET",
    ("副詞",): "ADV",
    ("接続詞",): "CCONJ",
    ("感動詞",): "INTJ",
    ("助動詞",): "AUX",
    ("助詞",): "ADP",
    ("助詞", "接続助詞"): "SCONJ",
    ("助詞", "準体助詞"): "SCONJ",
    ("助詞", "終助詞"): "PART",
    ("接頭辞",): "NOUN",
    ("接尾辞",): "NOUN",
    ("接尾辞", "名詞的", "助数詞"): "NUM",
    ("接尾辞", "動詞的"): "PART",
    ("接尾辞", "形容詞的"): "PART",
    ("記号",): "SYM",
    ("補助記号",): "PUNCT",
    ("補助記号", "一般"): "SYM",
    ("補助記号", "ＡＡ"): "SYM",
}

# て形、ば形、たり形里跟在词干后面的助词
_CONJ_PARTICLES = frozenset({"て", "で", "ては", "ば", "ながら", "たり", "だり"})
_TE_FORMS = frozenset({"て", "で", "ては"})
_SURU = frozenset({"する", "できる"})
_COPULA = frozenset({"です", "だ"})


@dataclass(frozen=True)
class _Morpheme:
    surface: str
    begin: int
    end: int
    lemma: str
    reading: str
    normalized: str
    oov: bool
    raw_pos: tuple[str, ...]

    @property
    def pos0(self) -> str:
        return self.raw_pos[0]

    @property
    def pos1(self) -> str:
        return self.raw_pos[1] if len(self.raw_pos) > 1 else ""


def to_upos(raw_pos: Sequence[str], surface: str = "") -> UPos:
    # 纯数字读者一眼能认，不必再标成数词；ひと、三 这类汉字数词仍标 NUM
    if surface.isdecimal():
        return "X"
    for length in range(len(raw_pos), 0, -1):
        if upos := _UPOS.get(tuple(raw_pos[:length])):
            return upos
    return "X"


class Engine:
    name = "sudachi"
    version = version("sudachipy")

    def __init__(self) -> None:
        # 词典可以跨线程共享
        self._dictionary = Dictionary(dict="core")

    def tokenize(self, texts: list[str], options: TokenizeOptions) -> list[list[Token]]:
        for index, text in enumerate(texts):
            if len(text.encode("utf-8")) > MAX_TEXT_BYTES:
                raise InvalidTextError(
                    f"texts[{index}] 过长，日语文本的 UTF-8 编码不能超过 {MAX_TEXT_BYTES} 字节"
                )
        # Tokenizer 不能跨线程并发使用；创建开销很小，所以每个请求新建一个
        tokenizer = self._dictionary.tokenizer(options.mode)
        return [_tokenize_text(tokenizer, text) for text in texts]


def _tokenize_text(tokenizer: Tokenizer, text: str) -> list[Token]:
    offsets = utf16_offsets(text)
    morphemes = []
    for item in tokenizer.tokenize(text):
        raw_pos = item.part_of_speech()
        # 合字（㍿）展开后可能被切成多个词，后面几个在原文里没有对应的字，长度为 0
        if raw_pos[0] == "空白" or item.begin() == item.end():
            continue
        morphemes.append(
            _Morpheme(
                surface=item.surface(),
                begin=item.begin(),
                end=item.end(),
                lemma=item.dictionary_form(),
                reading=item.reading_form(),
                normalized=item.normalized_form(),
                oov=item.is_oov(),
                raw_pos=tuple(raw_pos),
            )
        )
    tokens = [_to_token(group, text, offsets) for group in _group(morphemes)]
    _retag_adverbial_nouns(tokens)
    return tokens


def _retag_adverbial_nouns(tokens: list[Token]) -> None:
    """副詞可能名词：后面紧跟名词、动词、形容词或副词时，按副词用。"""
    modified = {"noun", "verb", "adjective", "adverb"}
    for index, token in enumerate(tokens):
        if token.raw_pos[:3] != ["名詞", "普通名詞", "副詞可能"]:
            continue
        nxt = tokens[index + 1] if index + 1 < len(tokens) else None
        if nxt is not None and nxt.pos in modified:
            token.pos = "adverb"


def _group(morphemes: list[_Morpheme]) -> list[list[_Morpheme]]:
    groups: list[list[_Morpheme]] = []
    index = 0
    while index < len(morphemes):
        current = morphemes[index]
        nxt = morphemes[index + 1] if index + 1 < len(morphemes) else None
        group = [current]
        index += 1
        if _starts_counter(current, nxt):
            group.append(nxt)
            index += 1
        elif _starts_sahen(current, nxt):
            group.append(nxt)
            index += 1
        if _starts_chain(group[0], group[1] if len(group) > 1 else nxt):
            while index < len(morphemes):
                following = morphemes[index + 1] if index + 1 < len(morphemes) else None
                if not _attaches(group, morphemes[index], following):
                    break
                group.append(morphemes[index])
                index += 1
        groups.append(group)
    return groups


def _starts_counter(current: _Morpheme, nxt: _Morpheme | None) -> bool:
    # 一つ、3人：数词和后面的助数词收成一个词
    return _is_numeral(current) and nxt is not None and nxt.pos0 == "接尾辞"


def _is_numeral(morpheme: _Morpheme) -> bool:
    return morpheme.raw_pos[:2] == ("名詞", "数詞") or morpheme.surface.isdecimal()


def _starts_sahen(current: _Morpheme, nxt: _Morpheme | None) -> bool:
    # 民営化在词典里不是サ変可能，所以只看后面是不是する / できる
    return current.pos0 == "名詞" and nxt is not None and _is_suru(nxt)


def _starts_chain(current: _Morpheme, nxt: _Morpheme | None) -> bool:
    return (
        current.pos0 in {"動詞", "形容詞", "形状詞"}
        or _starts_sahen(current, nxt)
        or _starts_keiyodoshi(current, nxt)
        or (current.pos0 == "助動詞" and current.lemma in _COPULA)
    )


def _is_keiyodoshi_noun(morpheme: _Morpheme) -> bool:
    return morpheme.raw_pos[:3] == ("名詞", "普通名詞", "形状詞可能")


def _starts_keiyodoshi(current: _Morpheme, nxt: _Morpheme | None) -> bool:
    # 普通です、一般的な：形状詞可能名词后面接助动词时，按形状词活用
    return _is_keiyodoshi_noun(current) and nxt is not None and nxt.pos0 == "助動詞"


def _is_suru(morpheme: _Morpheme) -> bool:
    return morpheme.pos0 == "動詞" and morpheme.lemma in _SURU


def _attaches(
    group: list[_Morpheme], current: _Morpheme, following: _Morpheme | None
) -> bool:
    last = group[-1]
    if current.pos0 == "助動詞":
        return True
    if current.pos0 == "形容詞" and current.pos1 == "非自立可能":
        return True
    if current.pos0 == "助詞" and (
        current.surface in _CONJ_PARTICLES or current.lemma in _CONJ_PARTICLES
    ):
        return True
    if current.pos0 == "接尾辞" and current.pos1 == "形容詞的":
        return True
    if current.pos0 == "動詞" and (
        last.surface in _TE_FORMS
        or last.lemma in _TE_FORMS
        or last.surface == "ば"
        or last.lemma == "ば"
        or (last.pos0 == "動詞" and current.pos1 == "非自立可能")
    ):
        return True
    # 食べてもいい
    if (
        current.surface == "も"
        and (last.surface in _TE_FORMS or last.lemma in _TE_FORMS)
        and following is not None
        and following.pos0 in {"形容詞", "動詞"}
    ):
        return True
    # 静かではない
    if (
        current.surface == "は"
        and last.pos0 == "助動詞"
        and last.lemma == "だ"
        and following is not None
        and following.pos0 == "形容詞"
    ):
        return True
    return False


def _to_token(group: list[_Morpheme], text: str, offsets: list[int]) -> Token:
    head = _head(group)
    reading = "".join(item.reading for item in group)
    morphemes = (
        [
            Morpheme(form=item.surface, lemma=item.lemma, pos=item.pos0)
            for item in group
        ]
        if len(group) > 1
        else None
    )
    surface = text[group[0].begin : group[-1].end]
    upos = (
        "NUM"
        if _is_numeral(group[0])
        else "ADJ"
        if head.pos0 == "接尾辞" and head.pos1 == "形容詞的"
        else "ADJ"
        if _starts_keiyodoshi(group[0], group[1] if len(group) > 1 else None)
        else to_upos(head.raw_pos, surface if len(group) == 1 else "")
    )
    return Token(
        text=surface,
        start=offsets[group[0].begin],
        end=offsets[group[-1].end],
        lemma=_lemma(group),
        pos=to_pos(upos),
        raw_pos=list(head.raw_pos),
        pronunciation=Pronunciation(system="katakana", text=reading) if reading else None,
        normalized_form="".join(item.normalized for item in group),
        oov=any(item.oov for item in group),
        morphemes=morphemes,
    )


def _head(group: list[_Morpheme]) -> _Morpheme:
    if _is_numeral(group[0]):
        return group[0]
    if group[0].pos0 == "助動詞" and group[0].lemma in _COPULA:
        return group[0]
    if _starts_sahen(group[0], group[1] if len(group) > 1 else None):
        return group[1]
    if _starts_keiyodoshi(group[0], group[1] if len(group) > 1 else None):
        return group[0]
    if any(item.pos0 == "接尾辞" and item.pos1 == "形容詞的" for item in group):
        return next(
            item for item in group if item.pos0 == "接尾辞" and item.pos1 == "形容詞的"
        )
    for item in group:
        if item.pos0 in {"動詞", "形容詞", "形状詞"}:
            return item
    return group[0]


def _lemma(group: list[_Morpheme]) -> str:
    if _is_numeral(group[0]):
        return "".join(item.surface for item in group)
    if group[0].pos0 == "助動詞" and group[0].lemma in _COPULA:
        return group[0].lemma
    if _starts_sahen(group[0], group[1] if len(group) > 1 else None):
        return group[0].lemma + group[1].lemma
    if _starts_keiyodoshi(group[0], group[1] if len(group) > 1 else None):
        return group[0].lemma
    suffix = next(
        (
            item
            for item in reversed(group)
            if item.pos0 == "接尾辞" and item.pos1 == "形容詞的"
        ),
        None,
    )
    if suffix is not None:
        return group[0].surface + suffix.lemma
    verbs = [item for item in group if item.pos0 == "動詞"]
    linked = any(
        item.surface in _CONJ_PARTICLES or item.lemma in _CONJ_PARTICLES
        for item in group
    )
    if len(verbs) >= 2 and not linked:
        return verbs[0].surface + verbs[-1].lemma
    for item in group:
        if item.pos0 in {"動詞", "形容詞", "形状詞"}:
            return item.lemma
    return group[0].lemma
