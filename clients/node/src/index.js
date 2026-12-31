import { tokenize } from './client.js'
import { renderFragment, renderPage } from './render.js'

export { tokenize, renderFragment, renderPage }

/**
 * 分词并生成 HTML。
 *
 * @param {object} input
 * @param {import('./client.js').Lang} input.lang
 * @param {string} input.text
 * @param {boolean} [input.fragment] 只返回可嵌入页面的片段，默认返回完整页面
 * @param {string} [input.baseUrl] 服务地址
 * @param {Record<string, unknown>} [input.options] 引擎参数，例如日语的 { mode: 'A' }
 * @returns {Promise<string>}
 */
export async function generateHtml({ lang, text, fragment = false, baseUrl, options }) {
  const [tokens] = await tokenize({ lang, texts: [text], baseUrl, options })
  const render = fragment ? renderFragment : renderPage
  return render({ lang, text, tokens })
}
