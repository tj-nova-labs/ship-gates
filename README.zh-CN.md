<p align="center"><img src="docs/hero.png" alt="ship-gates" width="100%"></p>

# ship-gates · 网页上线前门禁

**静态网站部署前跑一条命令，每一项检查都对应一次真实翻车。** 有问题退出码为 1，可以直接放进 CI。

<p align="center"><img src="docs/demo.gif" alt="ship-gates demo" width="100%"></p>


| 检查 | 抓什么 |
|---|---|
| `favicon` | 缺 `favicon.ico` / `apple-touch-icon.png`、图标写成 `data:` 内联、触屏图标尺寸不够；线上 `/favicon.ico` **返回 200 却是一个 HTML 页面**（被 SPA 兜底路由吃了，书签和分享卡片拿不到图） |
| `icon` | 占位图标：色块上放几个字母的 SVG（有 `<text>`、图元少于 5 个、没有层次），或字节数小到不可能是真图的触屏图标 |
| `robots` | 两个会漏私有路径的坑：具名爬虫组（GPTBot、ClaudeBot…）**不继承** `*` 组的 Disallow；组里第一条写 `Allow: /` 会让按首条匹配的爬虫忽略下面全部 Disallow。按首条匹配爬虫的读法逐条推算，不靠肉眼看 |
| `robots-template` | 生成 robots.txt：每个 AI 爬虫具名组都重复私有路径，Disallow 写在前面；`--policy no-training` 挡只做训练采集的爬虫，保留搜索和问答引擎 |
| `links` | 每个页面里所有本地 `href`/`src` 都能对上磁盘上的文件（按静态托管的解析规则：`/about` → `about.html` 或 `about/index.html`） |
| `leaks` | 要发布的目录里混进了脚本、`.env`、备份、source map、密钥或 `.git` |
| `leaks-live` | 线上同样的检查，而且做对了：很多托管对**任何路径都回 200**，状态码说明不了问题。探测先按路径形状标定「不存在」长什么样，再拿一个确定已部署的文件做正向对照；判断不了就报「判不了」，绝不报「干净」 |
| `buttons` | 指向 `#` / `javascript:void(0)` 的链接，以及没有事件、id、data 属性、表单角色的 `<button>` |

## 上手

```bash
pip install git+https://github.com/tj-nova-labs/ship-gates
shipgates check ./public                                  # 全部本地检查
shipgates check ./public --url https://www.example.com    # 再加线上图标和泄露探测
shipgates robots-template --private /admin,/api/ > public/robots.txt
```

clone 下来可以直接对自带夹具试：`python -m shipgates check examples/broken-site`（10 项不通过）、`examples/good-site`（通过）。

## 原则

只用标准库，Python 3.9+，Linux / macOS / Windows 都能跑；判断不了就说判断不了；每项检查都有一个必须失败的坏例子，并且故意弄坏检查时测试会报错；线上探测只发 GET、每条路径一次，只探测你自己的或获授权的网站。

## 许可

MIT。
