"""把 UD 词性归并成对外的七类。"""

from tokenote.schemas import Pos, UPos

# other 包含标点、符号、感叹词和无法归类的词。
_POS: dict[UPos, Pos] = {
    "NOUN": "noun",
    "PROPN": "noun",
    "PRON": "noun",
    "NUM": "other",
    "VERB": "verb",
    "ADJ": "adjective",
    "ADV": "adverb",
    "ADP": "particle",
    "PART": "particle",
    "CCONJ": "particle",
    "SCONJ": "particle",
    "DET": "particle",
    "AUX": "auxiliary",
    "INTJ": "other",
    "PUNCT": "other",
    "SYM": "other",
    "X": "other",
}


def to_pos(upos: UPos) -> Pos:
    return _POS.get(upos, "other")
