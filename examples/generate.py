"""读取各语言的 .txt，调用分词接口，把真实返回写成同名 .json。

用法：
    uv run python examples/generate.py
    TOKENOTE_URL=http://localhost:3000 uv run python examples/generate.py ja
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_URL = "http://localhost:3000"


def base_url() -> str:
    return os.environ.get("TOKENOTE_URL", DEFAULT_URL).rstrip("/")


def list_langs(selected: list[str]) -> list[str]:
    available = sorted(
        path.name for path in ROOT.iterdir() if path.is_dir() and not path.name.startswith(".")
    )
    if not selected:
        return available
    missing = [lang for lang in selected if lang not in available]
    if missing:
        raise SystemExit(f"找不到语言目录: {', '.join(missing)}")
    return selected


def list_texts(lang: str) -> list[Path]:
    files = sorted((ROOT / lang).glob("*.txt"))
    if not files:
        raise SystemExit(f"examples/{lang}/ 里没有 .txt")
    return files


def tokenize(lang: str, texts: list[str]) -> dict:
    payload = json.dumps({"lang": lang, "texts": texts}).encode("utf-8")
    request = urllib.request.Request(
        f"{base_url()}/v1/tokenize",
        data=payload,
        headers={"content-type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise SystemExit(f"{lang}: HTTP {error.code} {detail}") from error
    except urllib.error.URLError as error:
        raise SystemExit(f"无法连接分词服务: {base_url()}") from error


def generate(lang: str, source: Path) -> Path:
    texts = [line for line in source.read_text(encoding="utf-8").splitlines() if line]
    if not texts:
        raise SystemExit(f"{source.relative_to(ROOT.parent)} 是空的")
    output = source.with_suffix(".json")
    output.write_text(
        json.dumps(tokenize(lang, texts), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return output


def main(argv: list[str]) -> None:
    failed = False
    for lang in list_langs(argv):
        for source in list_texts(lang):
            try:
                output = generate(lang, source)
            except SystemExit:
                raise
            except Exception as error:
                print(f"✗ {lang}/{source.name}: {error}", file=sys.stderr)
                failed = True
                continue
            print(f"✓ {output.relative_to(ROOT.parent)}")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
