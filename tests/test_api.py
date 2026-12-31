"""所有语言都要满足的接口约定。"""

from concurrent.futures import ThreadPoolExecutor
from typing import get_args

import pytest

from tokenote.engines import parse_langs
from tokenote.schemas import Lang, Pos
from tokenote.text import MAX_TEXT_LENGTH

LANGS = get_args(Lang)

SAMPLES = {
    "ja": ["東京都に行きます。", "𠮷野家😀で食べる", " 半角 と　全角\n", "㍿とｶﾞｷﾞ", "㍿\u200d"],
    "en": ["I went to New York.", "So 😀 happy", "𝒳 isn’t  a\nword 👩‍💻!", " café "],
    "zh": ["我来到北京清华大学。", "今天😀很开心", " 𠮷野家 和\r\n👩‍💻iPhone15 "],
    "ko": ["저는 학교에 갑니다.", "오늘😀 좋아요", " 𠮷가 👩‍💻는\n친구예요 오짘ㅋ "],
}


def utf16_slice(text, start, end):
    return text.encode("utf-16-le")[start * 2 : end * 2].decode("utf-16-le")


def test_healthz(client):
    assert client.get("/healthz").json() == {"status": "ok"}


@pytest.mark.parametrize("lang", LANGS)
def test_response_follows_contract(client, lang):
    response = client.post("/v1/tokenize", json={"lang": lang, "texts": SAMPLES[lang]})
    assert response.status_code == 200
    body = response.json()
    assert body["engine"] and body["engineVersion"]
    assert len(body["results"]) == len(SAMPLES[lang])

    for text, result in zip(SAMPLES[lang], body["results"], strict=True):
        assert result["tokens"]
        position = 0
        covered = ""
        for token in result["tokens"]:
            assert token["start"] >= position, "token 不能重叠"
            assert token["end"] > token["start"]
            position = token["end"]
            assert utf16_slice(text, token["start"], token["end"]) == token["text"]
            assert token["lemma"]
            assert token["pos"] in get_args(Pos)
            assert token["rawPos"] and all(token["rawPos"])
            assert "extra" not in token
            if "pronunciation" in token:
                assert token["pronunciation"]["system"]
                assert token["pronunciation"]["text"]
            covered += token["text"]
        # 除了空白，原文的每个字符都要出现在某个 token 里
        assert "".join(covered.split()) == "".join(text.split())


@pytest.mark.parametrize("lang", LANGS)
def test_whitespace_is_dropped_and_results_stay_aligned(tokenize, lang):
    empty, blank, word = tokenize(lang, "", " \t\n", "OK")
    assert empty == blank == []
    assert word[0]["text"] == "OK"


@pytest.mark.parametrize("lang", LANGS)
def test_concurrent_requests(tokenize, lang):
    text = SAMPLES[lang][0] * 50
    [expected] = tokenize(lang, text)
    with ThreadPoolExecutor(16) as pool:
        for [tokens] in pool.map(lambda _: tokenize(lang, text), range(50)):
            assert tokens == expected


@pytest.mark.parametrize(
    "body",
    [
        "{",
        "[]",
        '{"lang": "ja"}',
        '{"lang": "de", "texts": []}',
        '{"lang": "ja", "texts": [1]}',
        '{"lang": "ja", "texts": ["猫"], "options": {"mode": "D"}}',
        '{"lang": "ja", "texts": ["%s"]}' % ("あ" * 20000),
        *('{"lang": "%s", "texts": ["\\ud800"]}' % lang for lang in LANGS),
        *(
            '{"lang": "%s", "texts": ["%s"]}' % (lang, "a" * (MAX_TEXT_LENGTH + 1))
            for lang in LANGS
        ),
    ],
    ids=lambda body: body[:40],
)
def test_bad_request(client, body):
    response = client.post(
        "/v1/tokenize",
        content=body.encode(),
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 400
    assert list(response.json()) == ["error"]


def test_not_found_uses_error_format(client):
    response = client.get("/missing")
    assert response.status_code == 404
    assert list(response.json()) == ["error"]


def test_disabled_language(client, monkeypatch):
    monkeypatch.delitem(client.app.state.engines, "ja")
    response = client.post("/v1/tokenize", json={"lang": "ja", "texts": ["猫"]})
    assert response.status_code == 400
    assert response.json() == {"error": "语言未启用: ja"}


def test_parse_langs():
    assert parse_langs("ja, en,") == ["ja", "en"]
    for value in ("", "ja,de"):
        with pytest.raises(ValueError, match="LANGS"):
            parse_langs(value)
