<p align="center"><img src="docs/header.png" alt="ship-gates" width="100%"></p>

<p align="center"><b>静态网站上线前的命令行和 GitHub Action：抓出漏到线上的 .env、.git（哪怕站点对任何路径都回 200）、会把私有路径漏给 AI 爬虫的 robots.txt、本地死链和坏掉的网站图标。不依赖任何第三方包。</b></p>

<p align="center"><a href="https://github.com/tj-nova-labs/ship-gates/actions/workflows/ci.yml"><img src="https://github.com/tj-nova-labs/ship-gates/actions/workflows/ci.yml/badge.svg" alt="CI"></a> <a href="https://pypi.org/project/ship-gates/"><img src="https://img.shields.io/pypi/v/ship-gates" alt="PyPI"></a></p>

## 上手

```bash
pip install ship-gates
ship-gates check ./public                                  # 要发布的目录
ship-gates check ./public --url https://www.example.com    # 再查线上
ship-gates robots-template --private /admin,/api/ > public/robots.txt
```

<p align="center"><img src="docs/demo.gif" alt="演示" width="100%"></p>

## 查什么
| 检查 | 抓什么 |
|---|---|
| `leaks-live` | 线上不该公开的文件。很多托管对任何路径都回 200，状态码说明不了问题：先按路径形状标定「不存在」长什么样，再拿已部署的文件做正向对照，判断不了就报「判不了」，绝不报「干净」 |
| `leaks` | 发布目录里混进的脚本、.env、备份、source map、密钥、.git |
| `robots` | 具名爬虫组不继承 `*` 组；组里第一条 `Allow: /` 会让按首条匹配的爬虫忽略后面全部 Disallow。逐条推算 |
| `links` | 每个本地 href / src 都能对上文件（按静态托管的解析规则） |
| `favicon` | 缺图标、`data:` 内联、触屏图标太小、线上 /favicon.ico 回 200 却是 HTML |
| `buttons` | 指向 # 的链接、没有任何事件的按钮（警告） |
| `icon` | 可选（`--strict-icon`）：色块加字母的占位图标 |

## 许可
MIT。
