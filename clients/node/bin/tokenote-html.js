#!/usr/bin/env node
import { writeFile } from 'node:fs/promises'
import { text as readAll } from 'node:stream/consumers'
import { parseArgs } from 'node:util'

import { generateHtml } from '../src/index.js'

const USAGE = `用法: tokenote-html <语言> [内容] [选项]

语言: ja 日语 | en 英语 | zh 中文 | ko 韩语
不写内容时从标准输入读取。

选项:
  -o, --output <文件>  写入文件，默认输出到终端
      --fragment       只输出可嵌入页面的片段
      --url <地址>     服务地址，默认 $TOKENOTE_URL 或 http://localhost:3000
  -h, --help           显示帮助

示例:
  tokenote-html ja "東京都に行きます。" -o out.html
  tokenote-html en < article.txt > out.html`

async function main() {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: {
      output: { type: 'string', short: 'o' },
      fragment: { type: 'boolean' },
      url: { type: 'string' },
      help: { type: 'boolean', short: 'h' },
    },
  })
  if (values.help) {
    console.log(USAGE)
    return
  }

  const [lang, content, ...rest] = positionals
  if (!lang || rest.length || (content === undefined && process.stdin.isTTY)) {
    throw new Error(`参数不正确，内容里有空格时请加引号\n\n${USAGE}`)
  }

  const html = await generateHtml({
    lang,
    text: content ?? (await readAll(process.stdin)),
    fragment: values.fragment,
    baseUrl: values.url,
  })
  if (values.output) {
    await writeFile(values.output, html)
    console.error(`已生成 ${values.output}`)
  } else {
    process.stdout.write(html)
  }
}

main().catch((error) => {
  console.error(error.message)
  process.exitCode = 1
})
