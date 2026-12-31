/** @typedef {import('./client.js').Token} Token */
/** @typedef {{ lang: string, text: string, tokens: Token[] }} RenderInput */

/** 对外词性。other 不在表里，保持原样。 */
const LABELS = {
  noun: '名词',
  verb: '动词',
  adjective: '形容词',
  adverb: '副词',
  particle: '助词',
  auxiliary: '助动词',
}

/** 词性 → 样式。图例按这里的顺序显示。样式的外观在下面的 STYLE 里。 */
const STYLES = {
  noun: 'pill',
  verb: 'capsule',
  adjective: 'wavy',
  adverb: 'leaf',
  auxiliary: 'dashed',
  particle: 'dot',
}

// 选择器都限定在 .tokenote 内，嵌入其他页面时不影响原有样式。
// 底色用半透明色，浅色和深色背景下都能看清文字
const STYLE = `<style>
.tokenote-text { display: flex; flex-direction: column; gap: .85em; font-size: 1.5rem; line-height: 2.7; overflow-wrap: break-word }
.tokenote-line { white-space: pre-wrap }
.tokenote ruby { ruby-align: center; ruby-position: over; white-space: nowrap }
.tokenote rt { font-size: .55em; font-weight: 400; letter-spacing: 0; opacity: .85; position: relative; top: -.42em }
.tokenote-legend { display: flex; flex-wrap: wrap; gap: .75rem 1.25rem; margin: 1.5rem 0 0; padding: 0; list-style: none; font-size: .875rem }
.tokenote [data-style] { position: relative; margin: 0 .1em; word-break: keep-all; white-space: nowrap; -webkit-box-decoration-break: clone; box-decoration-break: clone }
.tokenote [data-style="pill"] { padding: .1em .25em; border-radius: .25em; background: rgb(250 176 72 / .5) }
.tokenote [data-style="capsule"] { padding: .05em .35em; border: 2px solid #2f73c4; border-radius: 1em; background: rgb(90 165 240 / .3) }
.tokenote [data-style="leaf"] { padding: .05em .3em; border: 2px solid #7c4dc4; border-radius: .5em 0 .5em 0; background: rgb(165 115 235 / .25) }
.tokenote [data-style="leaf"]::after { content: ""; position: absolute; top: -5px; right: -5px; width: 7px; height: 7px; background: #7c4dc4; transform: rotate(45deg) }
.tokenote [data-style="wavy"] { text-decoration: underline wavy #d42a55 2px; text-underline-offset: .3em; text-decoration-skip-ink: none }
.tokenote [data-style="dashed"] { padding-bottom: .1em; border-bottom: 2px dashed #85888c }
.tokenote [data-style="dot"]::after { content: ""; position: absolute; left: calc(50% - 2.5px); bottom: calc(-.1em - 5px); width: 5px; height: 5px; border-radius: 50%; background: #1f8a7d }
</style>`

const ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }

/** @param {string} value */
function escapeHtml(value) {
  return value.replace(/[&<>"']/g, (char) => ESCAPES[char])
}

const KANJI = /\p{Script=Han}|[々〆]/u
const KANA = /[\u3041-\u3096\u30a1-\u30f6ー]/

/** @param {string} value */
function toHiragana(value) {
  return value.replace(/[\u30a1-\u30f6]/g, (char) =>
    String.fromCharCode(char.charCodeAt(0) - 0x60),
  )
}

const HAN = /\p{Script=Han}/u
const HANGUL = /[\uac00-\ud7a3]/

/** 按语言给词标注读音。日语只标汉字假名，汉语标拼音，韩语标实际发音，英语标美式 IPA。 */
function renderSurface(token, lang) {
  if (lang === 'zh') return renderChinese(token)
  if (lang === 'ko') return renderKorean(token)
  if (lang === 'en') return renderEnglish(token)
  return renderJapanese(token)
}

function renderJapanese(token) {
  const surface = token.text
  const reading = token.pronunciation?.text
  if (!reading || !KANJI.test(surface)) return escapeHtml(surface)

  const hiraReading = toHiragana(reading)
  const hiraSurface = toHiragana(surface)
  let start = 0
  let surfaceEnd = surface.length
  let readingEnd = hiraReading.length

  while (
    start < surfaceEnd &&
    start < readingEnd &&
    KANA.test(surface[start]) &&
    hiraSurface[start] === hiraReading[start]
  ) {
    start += 1
  }
  while (
    surfaceEnd > start &&
    readingEnd > start &&
    KANA.test(surface[surfaceEnd - 1]) &&
    hiraSurface[surfaceEnd - 1] === hiraReading[readingEnd - 1]
  ) {
    surfaceEnd -= 1
    readingEnd -= 1
  }

  const kanji = surface.slice(start, surfaceEnd)
  const ruby = hiraReading.slice(start, readingEnd)
  if (!kanji || !ruby || !KANJI.test(kanji)) return escapeHtml(surface)

  return (
    escapeHtml(surface.slice(0, start)) +
    `<ruby>${escapeHtml(kanji)}<rt>${escapeHtml(ruby)}</rt></ruby>` +
    escapeHtml(surface.slice(surfaceEnd))
  )
}

function renderChinese(token) {
  const reading = token.pronunciation?.text
  if (!reading) return escapeHtml(token.text)
  const chars = [...token.text]
  const syllables = reading.split(' ')
  if (syllables.length !== chars.length) {
    return `<ruby>${escapeHtml(token.text)}<rt>${escapeHtml(reading)}</rt></ruby>`
  }
  return chars
    .map((char, index) =>
      HAN.test(char)
        ? `<ruby>${escapeHtml(char)}<rt>${escapeHtml(syllables[index])}</rt></ruby>`
        : escapeHtml(char),
    )
    .join('')
}

function renderKorean(token) {
  const reading = token.pronunciation?.text
  if (!reading || !HANGUL.test(token.text)) {
    return escapeHtml(token.text)
  }
  return `<ruby>${escapeHtml(token.text)}<rt>${escapeHtml(reading)}</rt></ruby>`
}

function renderEnglish(token) {
  const ipa = token.pronunciation?.variants?.us ?? token.pronunciation?.text
  if (!ipa) return escapeHtml(token.text)
  return `<ruby>${escapeHtml(token.text)}<rt>${escapeHtml(ipa)}</rt></ruby>`
}

/** @param {Token} token */
function renderToken(token, lang) {
  const text = renderSurface(token, lang)
  if (!Object.hasOwn(LABELS, token.pos)) return text

  const details = [LABELS[token.pos]]
  if (token.lemma !== token.text) details.push(`原形: ${token.lemma}`)
  if (token.pronunciation?.system === 'ipa') {
    const { us, gb, rp } = token.pronunciation.variants ?? {}
    if (us) details.push(`美式: ${us}`)
    if (gb) details.push(`英式: ${gb}`)
    if (rp) details.push(`RP: ${rp}`)
  } else if (token.pronunciation?.text) {
    details.push(`读音: ${token.pronunciation.text}`)
  }
  return `<span data-style="${STYLES[token.pos]}" title="${escapeHtml(details.join(' · '))}">${text}</span>`
}

/** @param {Token[]} tokens */
function renderLegend(tokens) {
  const used = new Set(tokens.map((token) => token.pos))
  const items = Object.entries(STYLES).flatMap(([pos, style]) =>
    used.has(pos) ? `<li><span data-style="${style}">${LABELS[pos]}</span></li>` : [],
  )
  return items.length ? `\n<ul class="tokenote-legend" lang="zh-CN">${items.join('')}</ul>` : ''
}

/**
 * 生成可嵌入其他页面的片段，自带样式和图例。
 *
 * @param {RenderInput} input
 */
export function renderFragment({ lang, text, tokens }) {
  return `${STYLE}
<div class="tokenote">
<div class="tokenote-text" lang="${escapeHtml(lang)}">${renderLines(text, tokens, lang)}</div>${renderLegend(tokens)}
</div>`
}

/** 原文的每一行当作一句，行与行之间留出间距。 */
function renderLines(text, tokens, lang) {
  const lines = []
  let lineStart = 0
  let tokenIndex = 0

  while (lineStart <= text.length) {
    const newline = text.indexOf('\n', lineStart)
    let lineEnd = newline === -1 ? text.length : newline
    if (lineEnd > lineStart && text[lineEnd - 1] === '\r') lineEnd -= 1

    let html = ''
    let position = lineStart
    while (tokenIndex < tokens.length && tokens[tokenIndex].start < lineEnd) {
      const token = tokens[tokenIndex]
      // token 之间的内容（空白）原样保留
      html += escapeHtml(text.slice(position, token.start)) + renderToken(token, lang)
      position = token.end
      tokenIndex += 1
    }
    html += escapeHtml(text.slice(position, lineEnd))
    lines.push(`<div class="tokenote-line">${html}</div>`)

    if (newline === -1) break
    lineStart = newline + 1
    // 末尾换行不再多出一句空行
    if (lineStart === text.length) break
  }

  return lines.join('')
}

/**
 * 生成完整的 HTML 页面。
 *
 * @param {RenderInput} input
 */
export function renderPage(input) {
  return `<!doctype html>
<html lang="${escapeHtml(input.lang)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${escapeHtml(input.text.trim().split('\n')[0].slice(0, 60))}</title>
<style>
:root { color-scheme: light dark; background: Canvas; color: CanvasText }
body { max-width: 46rem; margin: 3rem auto; padding: 0 1.25rem; font-family: system-ui, sans-serif }
</style>
</head>
<body>
${renderFragment(input)}
</body>
</html>
`
}
