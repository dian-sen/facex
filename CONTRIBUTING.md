# 贡献指南

## 环境

只需 Python 3.8+ 和 Node 18+（后者只在改网页版或跑 JS 测试时需要）。无第三方依赖。

## 改完代码

```bash
python3 test_facex.py        # Python 回归测试
node test/test-core.mjs      # JS 核心测试
python3 build.py             # 重建 facex-web.html（改了 facex-core.js 或模板后必跑）
```

## 提 PR 前

- 两套测试都要绿
- 如果动了格式解析，在 PR 描述里说明**用哪份固件验证的**（机型代号 + 固件版本）
- 如果新增机型支持，附上 `python3 facex.py list` 的输出

## 关于新机型

遇到不支持的表盘，先跑：

```bash
python3 facex.py list 固件.bin --json
```

如果什么都没找到，大概率是：

1. 固件不是 Vela 系（手环 4/5/6 的 `.res` 是华米老格式）
2. 表盘 magic 不是 `5A A5 34 12`
3. 裸镜像里表盘被压缩或加密了

欢迎开 issue 附上（脱敏后的）固件信息。

## 代码风格

- Python 用标准库；函数保持小，格式常量集中在顶部
- JS 侧（`facex-core.js`）必须保持无依赖、可在 Node 里直接 import 测试
- 注释写「为什么」，不写「做了什么」
