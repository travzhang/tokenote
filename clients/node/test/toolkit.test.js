import assert from 'node:assert/strict'
import { once } from 'node:events'
import { createServer } from 'node:http'
import { text as readAll } from 'node:stream/consumers'
import { test } from 'node:test'

import { generateHtml, renderFragment, renderPage, tokenize } from '../src/index.js'

/** 启动一个返回固定响应的假服务。 */
async function fakeService(t, status, body) {
  const requests = []
  const server = createServer(async (req, res) => {
    requests.push({ url: req.url, body: JSON.parse(await readAll(req)) })
    res.writeHead(status).end(typeof body === 'string' ? body : JSON.stringify(body))
  })
  server.listen(0, '127.0.0.1')
  await once(server, 'listening')
  t.after(() => server.close())
  return { baseUrl: `http://127.0.0.1:${server.address().port}`, requests }
}

function token(text, start, pos, rest = {}) {
  return { text, start, end: start + text.length, lemma: text, pos, rawPos: [pos], ...rest }
}

test('按词性加样式，保留空白、标点和 emoji', () => {
  const html = renderFragment({
    lang: 'en',
    text: ' So 😀\nhappy.',
    tokens: [
      token('So', 1, 'adverb'),
      token('😀', 4, 'other'),
      token('happy', 7, 'adjective'),
      token('.', 12, 'other'),
    ],
  })
  assert.ok(
    html.includes(
      '<div class="tokenote-text" lang="en"><div class="tokenote-line"> <span data-style="leaf" title="副词">So</span> ' +
        '😀</div><div class="tokenote-line"><span data-style="wavy" title="形容词">happy</span>.</div></div>',
    ),
    html,
  )
})

test('换行当作一句，每句单独成行', () => {
  const html = renderFragment({
    lang: 'ja',
    text: '猫です。\n犬です。',
    tokens: [
      token('猫', 0, 'noun'),
      token('です', 1, 'auxiliary'),
      token('。', 3, 'other'),
      token('犬', 5, 'noun'),
      token('です', 6, 'auxiliary'),
      token('。', 8, 'other'),
    ],
  })
  assert.ok(html.includes('<div class="tokenote-line"><span data-style="pill" title="名词">猫</span>'))
  assert.equal([...html.matchAll(/<div class="tokenote-line">/g)].length, 2)
})

test('悬停提示包含原形和读音', () => {
  const html = renderFragment({
    lang: 'ja',
    text: '行き',
    tokens: [token('行き', 0, 'verb', { lemma: '行く', pronunciation: { system: 'katakana', text: 'イキ' } })],
  })
  assert.ok(html.includes('title="动词 · 原形: 行く · 读音: イキ"'))
})

test('汉字上方标注平假名，送假名不重复标注', () => {
  const html = renderFragment({
    lang: 'ja',
    text: '日本で食べる',
    tokens: [
      token('日本', 0, 'noun', { pronunciation: { system: 'katakana', text: 'ニッポン' } }),
      token('で', 2, 'particle', { pronunciation: { system: 'katakana', text: 'デ' } }),
      token('食べる', 3, 'verb', { pronunciation: { system: 'katakana', text: 'タベル' } }),
    ],
  })
  assert.ok(html.includes('<ruby>日本<rt>にっぽん</rt></ruby>'))
  assert.ok(html.includes('<span data-style="dot" title="助词 · 读音: デ">で</span>'))
  assert.ok(html.includes('<ruby>食<rt>た</rt></ruby>べる'))
  assert.ok(!html.includes('<ruby>で'))
})

test('汉语拼音、韩语发音和英语 IPA 标在词上方', () => {
  const zh = renderFragment({
    lang: 'zh',
    text: '北京',
    tokens: [token('北京', 0, 'noun', { pronunciation: { system: 'pinyin', text: 'běi jīng' } })],
  })
  assert.ok(zh.includes('<ruby>北<rt>běi</rt></ruby><ruby>京<rt>jīng</rt></ruby>'))

  const ko = renderFragment({
    lang: 'ko',
    text: '같이',
    tokens: [token('같이', 0, 'adverb', { pronunciation: { system: 'romanization', text: 'gachi' } })],
  })
  assert.ok(ko.includes('<ruby>같이<rt>gachi</rt></ruby>'))

  const en = renderFragment({
    lang: 'en',
    text: 'hello',
    tokens: [token('hello', 0, 'noun', { pronunciation: { system: 'ipa', text: 'həˈloʊ', variants: { us: 'həˈloʊ', gb: 'həˈləʊ', rp: 'həˈləʊ' } } })],
  })
  assert.ok(en.includes('<ruby>hello<rt>həˈloʊ</rt></ruby>'))
  assert.ok(en.includes('美式: həˈloʊ · 英式: həˈləʊ · RP: həˈləʊ'))
})

test('图例只列出用到的词性', () => {
  const html = renderFragment({
    lang: 'zh',
    text: '我猫',
    tokens: [token('我', 0, 'noun'), token('猫', 1, 'noun')],
  })
  assert.match(html, /<ul class="tokenote-legend"[^>]*><li><span data-style="pill">名词<\/span><\/li><\/ul>/)
})

test('转义原文里的 HTML', () => {
  const text = '<script>"&\''
  const page = renderPage({
    lang: 'en',
    text,
    tokens: [token(text, 0, 'noun', { lemma: '"><img>' })],
  })
  assert.ok(!page.includes('<script>'))
  assert.ok(!page.includes('<img>'))
  assert.ok(page.includes('&lt;script&gt;&quot;&amp;&#39;'))
})

test('generateHtml 发送请求并返回完整页面或片段', async (t) => {
  const { baseUrl, requests } = await fakeService(t, 200, {
    results: [{ tokens: [token('猫', 0, 'noun')] }],
  })
  const input = { lang: 'ja', text: '猫', baseUrl: `${baseUrl}/`, options: { mode: 'A' } }
  assert.match(await generateHtml(input), /^<!doctype html>/)
  assert.match(await generateHtml({ ...input, fragment: true }), /^<style>/)
  assert.deepEqual(requests[0], {
    url: '/v1/tokenize',
    body: { lang: 'ja', texts: ['猫'], options: { mode: 'A' } },
  })
})

test('服务返回的错误原样抛出', async (t) => {
  const { baseUrl } = await fakeService(t, 400, { error: '语言未启用: ko' })
  await assert.rejects(tokenize({ lang: 'ko', texts: ['a'], baseUrl }), { message: '语言未启用: ko' })
})

test('响应不是 JSON 或连不上服务时给出明确提示', async (t) => {
  const { baseUrl } = await fakeService(t, 502, '<html>')
  await assert.rejects(tokenize({ lang: 'en', texts: ['a'], baseUrl }), /HTTP 502/)
  await assert.rejects(
    tokenize({ lang: 'en', texts: ['a'], baseUrl: 'http://127.0.0.1:1' }),
    /无法连接分词服务: http:\/\/127\.0\.0\.1:1/,
  )
})
