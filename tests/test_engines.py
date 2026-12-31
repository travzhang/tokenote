"""各语言特有的行为。"""

import pytest

from tokenote.engines import en, ja
from tokenote.pos import to_pos


def summary(tokens):
    return [(token["text"], token["lemma"], token["pos"]) for token in tokens]


# 日语


def test_ja_token_shape(tokenize):
    [tokens] = tokenize("ja", "東京都に行きます。")
    assert tokens[0] == {
        "text": "東京都",
        "start": 0,
        "end": 3,
        "lemma": "東京都",
        "pos": "noun",
        "rawPos": ["名詞", "固有名詞", "地名", "一般", "*", "*"],
        "pronunciation": {"system": "katakana", "text": "トウキョウト"},
        "normalizedForm": "東京都",
        "oov": False,
    }
    assert summary(tokens)[1:] == [
        ("に", "に", "particle"),
        ("行きます", "行く", "verb"),
        ("。", "。", "other"),
    ]
    assert tokens[2]["morphemes"] == [
        {"form": "行き", "lemma": "行く", "pos": "動詞"},
        {"form": "ます", "lemma": "ます", "pos": "助動詞"},
    ]


def test_ja_split_mode(tokenize):
    [short] = tokenize("ja", "選挙管理委員会", mode="A")
    [long] = tokenize("ja", "選挙管理委員会")
    assert [token["text"] for token in short] == ["選挙", "管理", "委員", "会"]
    assert [token["text"] for token in long] == ["選挙管理委員会"]


def test_ja_unknown_pos_falls_back_to_x():
    assert ja.to_upos(["未知", "*"]) == "X"


def test_ja_pure_digits_are_not_tagged(tokenize):
    [tokens] = tokenize("ja", "3種類、１９８７年、3.14、ひとつ。")
    by_text = {token["text"]: token for token in tokens}
    assert by_text["3"]["pos"] == "other"
    assert by_text["3"]["rawPos"][:2] == ["名詞", "数詞"]
    assert by_text["１９８７"]["pos"] == "other"
    assert by_text["3.14"]["pos"] == "other"
    assert by_text["ひとつ"]["pos"] == "other"
    assert by_text["ひとつ"]["lemma"] == "ひとつ"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("食べています", [("食べています", "食べる", "verb")]),
        ("結んでいます", [("結んでいます", "結ぶ", "verb")]),
        ("行きませんでした", [("行きませんでした", "行く", "verb")]),
        ("食べさせられた", [("食べさせられた", "食べる", "verb")]),
        ("行かなければならない", [("行かなければならない", "行く", "verb")]),
        ("行ってください", [("行ってください", "行く", "verb")]),
        ("ありますか", [("あります", "ある", "verb"), ("か", "か", "particle")]),
        (
            "食べたことがある",
            [
                ("食べた", "食べる", "verb"),
                ("こと", "こと", "noun"),
                ("が", "が", "particle"),
                ("ある", "ある", "verb"),
            ],
        ),
        ("民営化されました", [("民営化されました", "民営化する", "verb")]),
        ("経営する", [("経営する", "経営する", "verb")]),
        ("実用化された", [("実用化された", "実用化する", "verb")]),
        ("高かった", [("高かった", "高い", "adjective")]),
        ("高いです", [("高いです", "高い", "adjective")]),
        ("高くない", [("高くない", "高い", "adjective")]),
        ("静かです", [("静かです", "静か", "adjective")]),
        ("有名な", [("有名な", "有名", "adjective")]),
        ("普通です", [("普通です", "普通", "adjective")]),
        ("普通ですが", [("普通です", "普通", "adjective"), ("が", "が", "particle")]),
        ("一般的です", [("一般的です", "一般的", "adjective")]),
        ("一般的な方法", [("一般的な", "一般的", "adjective"), ("方法", "方法", "noun")]),
        ("普通に歩く", [("普通に", "普通", "adjective"), ("歩く", "歩く", "verb")]),
        ("普通ではない", [("普通ではない", "普通", "adjective")]),
        ("普通だった", [("普通だった", "普通", "adjective")]),
        ("普通の人", [("普通", "普通", "noun"), ("の", "の", "particle"), ("人", "人", "noun")]),
        ("読みやすかった", [("読みやすかった", "読みやすい", "adjective")]),
        ("鉄道でした", [("鉄道", "鉄道", "noun"), ("でした", "です", "auxiliary")]),
        ("じゃなかった", [("じゃなかった", "だ", "auxiliary")]),
        ("一つで", [("一つ", "一つ", "other"), ("で", "だ", "auxiliary")]),
        ("3人", [("3人", "3人", "other")]),
        ("ほとんど国営です", [("ほとんど", "ほとんど", "adverb"), ("国営", "国営", "noun"), ("です", "です", "auxiliary")]),
        ("ほとんどの人", [("ほとんど", "ほとんど", "noun"), ("の", "の", "particle"), ("人", "人", "noun")]),
        ("いちばん高い", [("いちばん", "いちばん", "adverb"), ("高い", "高い", "adjective")]),
        ("あいさつをする時、", [("あいさつ", "あいさつ", "noun"), ("を", "を", "particle"), ("する", "する", "verb"), ("時", "時", "noun"), ("、", "、", "other")]),
    ],
)
def test_ja_conjugations_are_merged(tokenize, text, expected):
    [tokens] = tokenize("ja", text)
    assert summary(tokens) == expected


# 英语


def test_en_token_shape(tokenize):
    [tokens] = tokenize("en", "I went to New York.")
    assert tokens[1]["text"] == "went"
    assert tokens[1]["lemma"] == "go"
    assert tokens[1]["pos"] == "verb"
    assert tokens[1]["rawPos"] == ["VBD"]
    assert tokens[1]["pronunciation"]["system"] == "ipa"
    assert tokens[1]["pronunciation"]["text"] == tokens[1]["pronunciation"]["variants"]["us"]
    assert tokens[1]["pronunciation"]["variants"]["gb"]
    assert tokens[1]["pronunciation"]["variants"]["rp"]


def test_en_contractions_are_split(tokenize):
    [tokens] = tokenize("en", "She doesn't know.")
    assert summary(tokens)[1:3] == [("does", "do", "auxiliary"), ("n't", "not", "particle")]


def test_en_main_verbs_are_not_tagged_as_auxiliaries(tokenize):
    """依赖 parser：去掉它，这里的 have 和 do 会被标成 AUX。"""
    have, do, seen = tokenize("en", "I have a dog.", "I do my homework.", "I have seen it.")
    assert [have[1]["pos"], do[1]["pos"], seen[1]["pos"]] == ["verb", "verb", "auxiliary"]


def test_en_vocabulary_does_not_grow(client, tokenize):
    tokenize("en", "warm up")
    strings = client.app.state.engines["en"]._nlp.vocab.strings
    before = len(strings)
    tokenize("en", *(f"zzq{i}x" for i in range(200)))
    assert len(strings) == before


def test_en_unknown_pos_falls_back_to_x():
    assert en.to_upos("") == "X"


def test_en_heteronyms_follow_pos_and_tense(tokenize):
    present, past, asked, noun, verb, adj, live = tokenize(
        "en",
        "I read books.",
        "I read it yesterday.",
        "Did you read it?",
        "a record",
        "to record",
        "live music",
        "to live",
    )
    assert next(token["pronunciation"]["variants"]["us"] for token in present if token["text"] == "read") == "ˈɹid"
    assert next(token["pronunciation"]["variants"]["us"] for token in past if token["text"] == "read") == "ˈɹɛd"
    assert next(token["pronunciation"]["variants"]["us"] for token in asked if token["text"] == "read") == "ˈɹɛd"
    assert next(token["pronunciation"]["variants"]["us"] for token in noun if token["text"] == "record") == "ˈɹɛkɝd"
    assert next(token["pronunciation"]["variants"]["us"] for token in verb if token["text"] == "record") == "ɹəˈkɔɹd"
    assert next(token["pronunciation"]["variants"]["us"] for token in adj if token["text"] == "live") == "ˈɫaɪv"
    assert next(token["pronunciation"]["variants"]["us"] for token in live if token["text"] == "live") == "ˈɫɪv"
    [mixed] = tokenize("en", "I read books.\nI read it yesterday.")
    reads = [token["pronunciation"]["variants"]["us"] for token in mixed if token["text"] == "read"]
    assert reads == ["ˈɹid", "ˈɹɛd"]
    perfect, habitual = tokenize(
        "en",
        "Has anybody here read the book?",
        "people that read books",
    )
    assert next(token["pronunciation"]["variants"]["us"] for token in perfect if token["text"] == "read") == "ˈɹɛd"
    assert next(token["pronunciation"]["variants"]["us"] for token in habitual if token["text"] == "read") == "ˈɹid"


def test_en_ipa_prefers_dictionary_and_distinguishes_accents(tokenize):
    [tokens] = tokenize("en", "Hello water.")
    hello = next(token for token in tokens if token["text"] == "Hello")
    water = next(token for token in tokens if token["text"] == "water")
    assert hello["pronunciation"]["variants"]["us"].startswith("hə")
    assert "oʊ" in hello["pronunciation"]["variants"]["us"] or "ou" in hello["pronunciation"]["variants"]["us"]
    assert hello["pronunciation"]["variants"]["rp"]
    assert (
        water["pronunciation"]["variants"]["gb"] != water["pronunciation"]["variants"]["rp"]
        or water["pronunciation"]["variants"]["us"] != water["pronunciation"]["variants"]["gb"]
    )


# 中文


def test_zh_words_and_pos(tokenize):
    [tokens] = tokenize("zh", "我来到北京清华大学。")
    assert summary(tokens) == [
        ("我", "我", "noun"),
        ("来到", "来到", "verb"),
        ("北京", "北京", "noun"),
        ("清华大学", "清华大学", "noun"),
        ("。", "。", "other"),
    ]
    assert tokens[2]["rawPos"] == ["ns"]
    assert tokens[2]["pronunciation"] == {"system": "pinyin", "text": "běi jīng"}
    assert tokens[3]["pronunciation"] == {"system": "pinyin", "text": "qīng huá dà xué"}


def test_zh_punctuation_and_symbols_are_distinguished(tokenize):
    [tokens] = tokenize("zh", "，😀+")
    assert [token["pos"] for token in tokens] == ["other", "other", "other"]
    assert [token["rawPos"] for token in tokens] == [["x"], ["x"], ["x"]]


def test_zh_polyphones_follow_the_word(tokenize):
    bank, walk = tokenize("zh", "银行", "行走")
    assert bank[0]["pronunciation"]["text"] == "yín háng"
    assert walk[0]["pronunciation"]["text"] == "xíng zǒu"


def test_zh_frequent_heteronyms_are_corrected(tokenize):
    repay, group, manner, place, particle, complement = tokenize(
        "zh", "还钱", "一行人", "跑得快", "目的地", "慢慢地", "他跑得很快"
    )
    assert [(token["text"], token["pronunciation"]["text"]) for token in repay] == [
        ("还钱", "huán qián")
    ]
    assert group[0]["text"] == "一行人"
    assert group[0]["pronunciation"]["text"] == "yī xíng rén"
    assert manner[0]["pronunciation"]["text"] == "pǎo de kuài"
    assert place[0]["pronunciation"]["text"] == "mù dì dì"
    assert particle[-1]["text"] == "地"
    assert particle[-1]["pronunciation"]["text"] == "de"
    de = next(token for token in complement if token["text"] == "得")
    assert de["pronunciation"]["text"] == "de"


# 韩语


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # 助词分开，动词和词尾合并
        (
            "저는 학교에 갑니다.",
            [
                ("저", "저", "noun"),
                ("는", "는", "particle"),
                ("학교", "학교", "noun"),
                ("에", "에", "particle"),
                ("갑니다", "가다", "verb"),
                (".", ".", "other"),
            ],
        ),
        # 名词 + 하다
        ("이해하지", [("이해하지", "이해하다", "verb")]),
        ("깨끗한 물", [("깨끗한", "깨끗하다", "adjective"), ("물", "물", "noun")]),
        # 不规则活用
        ("아름다운 집", [("아름다운", "아름답다", "adjective"), ("집", "집", "noun")]),
        # 이다，包括元音后省略的情况
        ("학생입니다", [("학생", "학생", "noun"), ("입니다", "이다", "auxiliary")]),
        ("친구예요", [("친구", "친구", "noun"), ("예요", "이다", "auxiliary")]),
        # 助词与代词融合成一个字，无法分开
        ("난 가", [("난", "나", "noun"), ("가", "가다", "verb")]),
        # 前缀和后缀
        ("학생들은", [("학생들", "학생", "noun"), ("은", "은", "particle")]),
        ("비공식", [("비공식", "비공식", "noun")]),
        # 补助动词单独成词
        ("먹어봤어요", [("먹어", "먹다", "verb"), ("봤어요", "보다", "auxiliary")]),
    ],
)
def test_ko_morphemes_are_merged(tokenize, text, expected):
    [tokens] = tokenize("ko", text)
    assert summary(tokens) == expected


def test_ko_keeps_morphemes(tokenize):
    [tokens] = tokenize("ko", "학교에 갑니다")
    assert tokens[-1]["rawPos"] == ["VV", "EF"]
    assert tokens[-1]["morphemes"] == [
        {"form": "가", "tag": "VV"},
        {"form": "ᆸ니다", "tag": "EF"},
    ]
    assert tokens[-1]["pronunciation"]["text"]


def test_ko_standard_pronunciation(tokenize):
    [tokens] = tokenize("ko", "같이 국물을 먹었다.")
    by_text = {token["text"]: token["pronunciation"]["text"] for token in tokens}
    assert by_text["같이"] == "gachi"
    assert by_text["국물"] == "gungmul"


def test_ud_pos_merges_into_seven_kinds():
    assert to_pos("PROPN") == to_pos("PRON") == "noun"
    assert to_pos("NUM") == "other"
    assert to_pos("DET") == to_pos("ADP") == to_pos("CCONJ") == "particle"
    assert to_pos("INTJ") == to_pos("PUNCT") == "other"
