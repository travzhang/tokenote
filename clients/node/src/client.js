/** @typedef {'ja' | 'en' | 'zh' | 'ko'} Lang */

/**
 * @typedef {object} Token
 * @property {string} text
 * @property {number} start UTF-16 偏移量，与 String.slice 一致
 * @property {number} end
 * @property {string} lemma
 * @property {'noun' | 'verb' | 'adjective' | 'adverb' | 'particle' | 'auxiliary' | 'other'} pos
 * @property {string[]} rawPos
 * @property {{ system: string, text: string, variants?: { us?: string, gb?: string, rp?: string } }} [pronunciation]
 * @property {string} [normalizedForm]
 * @property {boolean} [oov]
 * @property {Array<{ form: string, lemma?: string, pos?: string, tag?: string }>} [morphemes]
 */

const DEFAULT_BASE_URL = 'http://localhost:3000'

/**
 * 调用分词服务，返回值与 texts 一一对应。
 *
 * @param {object} input
 * @param {Lang} input.lang
 * @param {string[]} input.texts
 * @param {string} [input.baseUrl] 默认读取环境变量 TOKENOTE_URL，再默认 http://localhost:3000
 * @param {Record<string, unknown>} [input.options]
 * @returns {Promise<Token[][]>}
 */
export async function tokenize({ lang, texts, baseUrl, options }) {
  const base = baseUrl ?? process.env.TOKENOTE_URL ?? DEFAULT_BASE_URL
  const url = `${base.replace(/\/+$/, '')}/v1/tokenize`

  let response
  try {
    response = await fetch(url, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ lang, texts, options }),
      signal: AbortSignal.timeout(30_000),
    })
  } catch (cause) {
    const reason = cause.name === 'TimeoutError' ? '分词服务响应超时' : '无法连接分词服务'
    throw new Error(`${reason}: ${base}`, { cause })
  }

  const body = await response.json().catch(() => null)
  if (!response.ok || !body) {
    throw new Error(body?.error ?? `分词服务返回了异常响应: HTTP ${response.status}`)
  }
  return body.results.map((result) => result.tokens)
}
