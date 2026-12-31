"""中文：jieba-rs（通过 rjieba 调用）。

分词后按词查拼音。多音字依赖词库，例如 银行 → yín háng，行走 → xíng zǒu。
高频错词先补进分词词典，再按词或词性改正读音。
"""

from importlib.metadata import version
from unicodedata import category

import rjieba

from tokenote.pos import to_pos
from tokenote.pronounce import chinese_pinyin, load_pinyin
from tokenote.schemas import Pronunciation, Token, TokenizeOptions, UPos
from tokenote.text import utf16_offsets

# jieba 词性前缀 → UD 词性，最长前缀优先。
# jieba 主要按词典标注，不看上下文，所以同一个词的词性基本固定。
_UPOS: dict[str, UPos] = {
    "a": "ADJ",
    "ad": "ADV",
    "an": "NOUN",
    "b": "ADJ",  # 区别词：大型、所有
    "c": "CCONJ",
    "d": "ADV",
    "e": "INTJ",
    "f": "ADP",  # 方位词：上、里、之间
    "g": "NOUN",
    "h": "PART",  # 前缀：非
    "j": "NOUN",  # 简称：人大、常委会
    "k": "PART",  # 后缀：们、者
    "m": "NUM",
    "n": "NOUN",
    "nr": "PROPN",
    "ns": "PROPN",
    "nt": "PROPN",
    "nz": "PROPN",
    "o": "INTJ",  # 拟声词
    "p": "ADP",
    "q": "NOUN",  # 量词
    "r": "PRON",
    "s": "NOUN",  # 处所词：国内、身上
    "t": "NOUN",  # 时间词：今天
    "u": "PART",
    "ug": "AUX",  # 过
    "ul": "AUX",  # 了
    "uz": "AUX",  # 着
    "v": "VERB",
    "vd": "ADV",
    "vn": "NOUN",
    "y": "PART",  # 语气词：吗、呢
    "z": "ADJ",  # 状态词：匆匆
    "zg": "ADV",  # 很、较、仍
    # 成语 i、习用语 l、英文 eng 和未登录词没有对应的 UD 词性，返回 X
}

# 默认词典容易切错、导致读音跟着错的高频词
_USERWORDS = (
    ("还钱", "v"),
    ("一行人", "n"),
    ("银行行长", "n"),
)


def to_upos(tag: str, word: str) -> UPos:
    if tag == "x":
        return _symbol_upos(word)
    if tag == "eng":
        return "X"
    return _UPOS.get(tag[:2]) or _UPOS.get(tag[:1]) or "X"


def _symbol_upos(word: str) -> UPos:
    """jieba 把标点、符号和未登录词都标为 x，这里按 Unicode 类别区分。"""
    kinds = {category(char)[0] for char in word}
    if kinds == {"P"}:
        return "PUNCT"
    if kinds == {"S"}:
        return "SYM"
    return "X"


class Engine:
    name = "jieba-rs"
    # rjieba 不提供内置的 jieba-rs 版本号，这里返回绑定的版本
    version = version("rjieba")

    def __init__(self) -> None:
        rjieba.cut("")  # 词典在首次调用时加载，提前到启动阶段
        for word, tag in _USERWORDS:
            rjieba.add_word(word, 100000, tag)
        load_pinyin()

    def tokenize(self, texts: list[str], options: TokenizeOptions) -> list[list[Token]]:
        return [_tokenize_text(text) for text in texts]


def _tokenize_text(text: str) -> list[Token]:
    offsets = utf16_offsets(text)
    tokens = []
    end = 0
    # rjieba 按顺序返回全部内容（含空白），累加长度就能得到位置
    for word, tag in rjieba.tag(text):
        start, end = end, end + len(word)
        if word.isspace():
            continue
        reading = chinese_pinyin(word, tag)
        tokens.append(
            Token(
                text=word,
                start=offsets[start],
                end=offsets[end],
                lemma=word,  # 中文没有词形变化
                pos=to_pos(to_upos(tag, word)),
                raw_pos=[tag],
                pronunciation=(
                    Pronunciation(system="pinyin", text=reading) if reading else None
                ),
            )
        )
    return tokens
