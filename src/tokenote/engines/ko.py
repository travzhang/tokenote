"""韩语：Kiwi。

Kiwi 输出语素，而韩语的词干和词尾会融合在同一个字里：
「갑니다」= 가 + ᆸ니다，两者共用「갑」，无法各自对应原文的一段。
所以这里把语素合并成 token：助词单独成词，动词和词尾合并，
原始语素放在 morphemes。
实际发音按标准发音法转写后再标罗马音，放在 pronunciation。
"""

from collections.abc import Iterable
from importlib.metadata import version

from kiwipiepy import Kiwi
from kiwipiepy import Token as KiwiMorpheme

from tokenote.pos import to_pos
from tokenote.pronounce import korean_romanization
from tokenote.schemas import Morpheme, Pronunciation, Token, TokenizeOptions, UPos
from tokenote.text import utf16_offsets

# Kiwi 标签（世宗标签集）→ UD 词性
_UPOS: dict[str, UPos] = {
    "NNG": "NOUN",
    "NNP": "PROPN",
    "NNB": "NOUN",  # 依存名词：수、것、개
    "NR": "NUM",
    "NP": "PRON",
    "VV": "VERB",
    "VA": "ADJ",
    "VX": "AUX",
    "VCP": "AUX",  # 이다
    "VCN": "ADJ",  # 아니다
    "MM": "DET",
    "MAG": "ADV",
    "MAJ": "CCONJ",
    "IC": "INTJ",
    "JKS": "ADP",
    "JKC": "ADP",
    "JKG": "ADP",
    "JKO": "ADP",
    "JKB": "ADP",
    "JKV": "ADP",
    "JKQ": "ADP",
    "JX": "ADP",
    "JC": "CCONJ",
    "EP": "PART",
    "EF": "PART",
    "EC": "PART",
    "ETN": "PART",
    "ETM": "PART",
    "XPN": "PART",
    "XSN": "PART",
    "XSV": "VERB",
    "XSA": "ADJ",
    "XSM": "ADV",
    "XR": "NOUN",
    "SF": "PUNCT",
    "SP": "PUNCT",
    "SS": "PUNCT",
    "SSO": "PUNCT",
    "SSC": "PUNCT",
    "SE": "PUNCT",
    "SO": "PUNCT",
    "SB": "PUNCT",
    "SW": "SYM",
    "SN": "NUM",
    "W_URL": "SYM",
    "W_EMAIL": "SYM",
    "W_HASHTAG": "SYM",
    "W_MENTION": "SYM",
    "W_SERIAL": "NUM",
    "W_EMOJI": "SYM",
    # 外文 SL、汉字 SH 等返回 X
}

_ENDINGS = frozenset({"EP", "EF", "EC", "ETN", "ETM"})
_SUFFIXES = frozenset({"XSN", "XSV", "XSA", "XSM"})
# 词典形以「다」结尾
_PREDICATES = frozenset({"VV", "VA", "VX", "VCP", "VCN", "XSV", "XSA"})


def _tag(morpheme: KiwiMorpheme) -> str:
    """去掉规则/不规则活用标记：VA-I → VA。"""
    return morpheme.tag.partition("-")[0]


class Engine:
    name = "kiwi"
    version = version("kiwipiepy")

    def __init__(self) -> None:
        self._kiwi = Kiwi()
        self._kiwi.tokenize("")  # 首次调用时才完成初始化，提前到启动阶段

    def tokenize(self, texts: list[str], options: TokenizeOptions) -> list[list[Token]]:
        return [self._tokenize_text(text) for text in texts]

    def _tokenize_text(self, text: str) -> list[Token]:
        offsets = utf16_offsets(text)
        tokens = []
        for group in _group(self._kiwi.tokenize(text)):
            start, end = group[0].start, max(m.end for m in group)
            if start == end:  # 省略的「이다」长度为 0，原文里没有对应的字
                continue
            lemma, pos = _lemma_and_upos(group)
            surface = text[start:end]
            # 按词转写，避免连音把收音移到下一个 token 后对不齐
            reading = korean_romanization(surface)
            tokens.append(
                Token(
                    text=surface,
                    start=offsets[start],
                    end=offsets[end],
                    lemma=lemma,
                    pos=to_pos(pos),
                    raw_pos=[m.tag for m in group],
                    pronunciation=(
                        Pronunciation(system="romanization", text=reading)
                        if reading
                        else None
                    ),
                    morphemes=[Morpheme(form=m.form, tag=m.tag) for m in group],
                )
            )
        return tokens


def _group(morphemes: Iterable[KiwiMorpheme]) -> list[list[KiwiMorpheme]]:
    """把语素合并成互不重叠的 token。"""
    groups: list[list[KiwiMorpheme]] = []
    end = 0
    for morpheme in morphemes:
        tag = _tag(morpheme)
        # 与前一个语素共用同一个字，必须合并
        overlaps = morpheme.start < end
        # 紧跟在后面的词尾和后缀，或者前面是前缀
        attaches = morpheme.start == end and (
            tag in _ENDINGS
            or tag in _SUFFIXES
            or (groups and _tag(groups[-1][-1]) == "XPN")
        )
        if groups and (overlaps or attaches):
            groups[-1].append(morpheme)
        else:
            groups.append([morpheme])
        end = max(end, morpheme.end)
    return groups


def _lemma_and_upos(group: list[KiwiMorpheme]) -> tuple[str, UPos]:
    """词干决定词典形和词性：이해 + 하 + 지 → 이해하다 / VERB。"""
    stem = [group[0]]
    for morpheme in group[1:]:
        if _tag(morpheme) not in _SUFFIXES and _tag(stem[-1]) != "XPN":
            break
        stem.append(morpheme)

    # 复数后缀「들」不属于词典形：학생들 → 학생
    lemma = "".join(
        m.form for m in stem if not (m is not stem[0] and m.tag == "XSN" and m.form == "들")
    )
    if _tag(stem[-1]) in _PREDICATES:
        lemma += "다"

    # 名词后缀不改变词性，看它前面的部分
    core = next((m for m in reversed(stem) if _tag(m) != "XSN"), stem[0])
    return lemma, _UPOS.get(_tag(core), "X")
