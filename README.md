# tokenote

多语言分词 HTTP 服务。每种语言用各自合适的引擎，对外提供统一的接口。

| 语言 | 代码 | 引擎 |
| --- | --- | --- |
| 日语 | `ja` | [Sudachi](https://github.com/WorksApplications/sudachi.rs)（core 词典） |
| 英语 | `en` | [spaCy](https://github.com/explosion/spaCy)（`en_core_web_sm`） |
| 中文 | `zh` | [jieba-rs](https://github.com/messense/jieba-rs)（通过 rjieba） |
| 韩语 | `ko` | [Kiwi](https://github.com/bab2min/kiwipiepy) |

## 快速开始

需要 [uv](https://docs.astral.sh/uv/)。英语还需要本机已安装 `espeak-ng`：

```bash
brew install espeak-ng
PORT=3000 uv run tokenote
```

或者用 Docker：

```bash
docker compose up --build
```

服务地址是 `http://localhost:3000`，交互式接口文档在 `/docs`。开发时给 Docker 命令加上 `--watch`，源码变更会同步进容器并重启。

### 配置

| 环境变量 | 说明 |
| --- | --- |
| `PORT` | 端口。直接运行时默认 8000，Docker 对外默认 3000 |
| `LANGS` | 启用的语言，默认 `ja,en,zh,ko`。未启用的语言不加载模型 |

使用 Docker 时，可以把 `.env.example` 复制为 `.env` 再修改。韩语模型占用的内存最多，不需要时建议关掉。

## 接口

### `GET /healthz`

返回 200 表示服务可用。所有引擎加载完成后才开始接收请求。

### `POST /v1/tokenize`

```bash
curl http://localhost:3000/v1/tokenize \
  -H 'content-type: application/json' \
  -d '{"lang":"ja","texts":["東京都に行きます。"]}'
```

响应（只列出第一个 token）：

```json
{
  "engine": "sudachi",
  "engineVersion": "0.7.0",
  "results": [
    {
      "tokens": [
        {
          "text": "東京都",
          "start": 0,
          "end": 3,
          "lemma": "東京都",
          "pos": "noun",
          "rawPos": ["名詞", "固有名詞", "地名", "一般", "*", "*"],
          "pronunciation": { "system": "katakana", "text": "トウキョウト" },
          "normalizedForm": "東京都",
          "oov": false
        }
      ]
    }
  ]
}
```

约定：

- `results` 与请求里的 `texts` 一一对应。
- `start` / `end` 是 UTF-16 偏移量，左闭右开，与 JS 的 `String.slice` 一致。
- `pos` 是归并后的七类词性：`noun`、`verb`、`adjective`、`adverb`、`particle`、`auxiliary`、`other`。`rawPos` 保留引擎的原始标签。
- `pronunciation` 是读音。`system` 标明注音体系，`text` 是默认展示用的读音。没有读音的 token 不返回这个字段。
- 归并规则：名词、专有名词、代词 → `noun`；介词/助词、并列连词、从属连词、限定词 → `particle`；数词、标点、符号、感叹词和其他 → `other`。
- 空白不作为 token 返回，纯空白文本的 `tokens` 是空数组。
- 单条文本不能超过 100000 个字符。

请求无效、语言不支持或未启用时返回 400，格式为 `{ "error": "..." }`。

### 各语言的差异

**日语**

- `options.mode` 指定切分粒度：`A` 最短，`B` 居中，`C` 最长（默认）。
- `pronunciation.system` 是 `katakana`，`pronunciation.text` 是片假名读音。另有正规化表记 `normalizedForm` 和是否未登录词 `oov`。合并后的活用词还有 `morphemes`。
- 单条文本的 UTF-8 编码不能超过 49149 字节。
- 动词、形容词、形状词的活用收成一个 token，例如 `行きます`、`食べています`、`高かった`、`静かです`。サ変连同前面的名词一起合并，例如 `民営化されました`。`lemma` 是词典形，例如 `行きます` → `行く`，`民営化されました` → `民営化する`。
- `普通`、`一般的` 这类「形状詞可能」名词：后面紧跟 `だ`、`です`、`な`、`に` 一类助动词时，按形状词收成形容词，例如 `普通です`、`一般的な`。`普通の人` 里后面接 `の`，仍标 `noun`。
- 终助词仍单独成词，例如 `ありますか` → `あります` + `か`。
- 数词的 `pos` 是 `other`，包括阿拉伯数字和 `一つ`、`三つ` 这类数量词。数词和后面的助数词会收成一个 token，例如 `一つ`、`3人`。
- `ほとんど`、`いちばん` 这类「副詞可能」名词：后面紧跟名词、动词、形容词或副词时标 `adverb`，否则仍标 `noun`。例如 `ほとんど国営` 里的 `ほとんど` 是 `adverb`，`ほとんどの人`、`する時、` 里的 `ほとんど`、`時` 是 `noun`。

**英语**

- 缩写和连字符词会拆开，例如 `doesn't` → `does` + `n't`。
- `pronunciation.system` 是 `ipa`。`pronunciation.text` 是美式音标，`pronunciation.variants` 给出 `us` 美式、`gb` 英式自然发音、`rp` 英式播音腔。美式和 RP 优先查 [ipa-dict](https://github.com/open-dict-data/ipa-dict)，`gb` 以及词典没有的词用 espeak-ng。
- 启动前必须能运行 `espeak-ng`。同形异音词按词性和时态选读音，例如 `read` 的现在时和过去时、`record` 的名词和动词。

**中文**

- 词性主要来自词典，不看上下文，准确度有限。
- 成语、习用语、英文单词和部分未登录词的 `pos` 是 `other`。
- `lemma` 与原词相同。
- `pronunciation.system` 是 `pinyin`，`pronunciation.text` 是带调拼音，按字用空格分开，例如 `北京` → `běi jīng`。多音字按词判断，例如 `银行` → `yín háng`。
- 分词继续用 jieba 词典，拼音继续用 `pypinyin-dict` 的 `large_pinyin`。`还钱`、`一行人` 这类容易切错的词会先补进分词词典；`地` 作助词时读 `de`，`跑得快` 里的 `得` 读 `de`。

**韩语**

- 助词单独成词，动词、形容词与词尾合并：`학교에 갑니다` → `학교` + `에` + `갑니다`。
- `lemma` 是词典形，例如 `갑니다` → `가다`。
- `morphemes` 是合并前的语素，`rawPos` 是这些语素的标签。
- `pronunciation.system` 是 `romanization`，`pronunciation.text` 是罗马音，按标准发音转写，例如 `같이` → `gachi`，`학교` → `hakgyo`。紧音化不写入罗马音。

## Node.js 工具箱

[`clients/node`](clients/node) 调用本服务，生成按词性高亮的 HTML。需要 Node.js >= 20.11，没有其他依赖。使用前先启动服务。日语汉字上方标平假名，汉语标拼音，韩语标罗马音，英语标美式 IPA。

批量生成：把句子写进 `clients/node/sentences/<语言>/*.txt`，然后运行下面的命令。`sentences/ja/tetsudo.txt` 会生成 `clients/node/dist/ja/tetsudo.html`。

```bash
cd clients/node
npm run build          # 全部语言
npm run build -- ja    # 只生成日语目录里的全部文件
```

命令行处理任意内容：

```bash
node clients/node/bin/tokenote-html.js ja "東京都に行きます。" -o out.html
node clients/node/bin/tokenote-html.js en < article.txt > out.html
```

加 `--fragment` 只输出可嵌入其他页面的片段。服务地址用 `--url` 或环境变量 `TOKENOTE_URL` 指定，默认 `http://localhost:3000`。

在代码里使用：

```js
import { generateHtml } from './clients/node/src/index.js'

const html = await generateHtml({ lang: 'ja', text: '東京都に行きます。' })
```

## 测试

```bash
uv run pytest
npm test --prefix clients/node
```

## 新增语言

1. 在 `src/tokenote/engines/` 新建模块，提供 `Engine` 类。
2. 在 `schemas.py` 的 `Lang` 加语言代码，在 `engines/__init__.py` 的 `_MODULES` 注册。
3. 在 `tests/test_api.py` 的 `SAMPLES` 加样例，通用的接口约定会自动测试。

词典和模型要固定版本。Python 的字符串下标是码点，返回前用 `utf16_offsets` 换算。
