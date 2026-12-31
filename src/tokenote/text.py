from itertools import accumulate

# 单条文本的字符数上限，避免一个请求长时间占用引擎
MAX_TEXT_LENGTH = 100_000


class InvalidTextError(ValueError):
    """文本无法交给引擎处理，对应 HTTP 400。"""


def check_texts(texts: list[str]) -> None:
    for index, text in enumerate(texts):
        if len(text) > MAX_TEXT_LENGTH:
            raise InvalidTextError(
                f"texts[{index}] 过长，不能超过 {MAX_TEXT_LENGTH} 个字符"
            )
        try:
            text.encode("utf-8")
        except UnicodeEncodeError:
            # JSON 允许 "\ud800" 这样的孤立代理字符，但它不是合法 Unicode 文本
            raise InvalidTextError(f"texts[{index}] 含有孤立的代理字符") from None


def utf16_offsets(text: str) -> list[int]:
    """返回列表，下标是 Python 码点位置，值是对应的 UTF-16 偏移量。"""
    return list(accumulate((2 if ord(char) > 0xFFFF else 1 for char in text), initial=0))
