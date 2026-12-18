# facex

> 从小米穿戴固件包里，把出厂表盘**原样导出成可直接安装的 `.bin`**。

[English](README_EN.md) · **[:globe_with_meridians: 在线版](https://dian-sen.github.io/facex/) · 短链 [is.gd/JqknZl](https://is.gd/JqknZl)** · [格式笔记](docs/format.md) · [常见问题](docs/faq.md) · [更新日志](CHANGELOG.md)

![python](https://img.shields.io/badge/python-3.8%2B-3776ab) ![deps](https://img.shields.io/badge/dependencies-none-success) ![license](https://img.shields.io/badge/license-MIT-blue)

---

## 它解决什么问题

小米手环 / 手表的固件包里塞着全部出厂表盘，但它们被封在 `vela_resource.bin` 这个 Vela romfs 里。
市面上多数工具要么只能拆成 PNG「看得见」，要么只能装不能提。

facex 只做一件事：**把 `/watchface/<id>/resource.bin` 原样抠出来给你**。
不重新编码、不重新打包，导出的文件与固件里那份 `sha256` 完全一致——装机链路认的就是这个。

## 特性

- **三种固件形态都能吃**：官方 zip 包、裸 `vela_resource.bin`、裸 yaffs2 镜像（手环 8 等老包）
- **预览图同步导出**：每个表盘自带一张预览 PNG，与 `.bin` 同名成对
- **一键改名**：文件名默认取表盘名，`--rename` 可整段改写（同时改头部 60 字节定长名称）
- **换 ID 共存**：`--reid` / `--reid-base` 改表盘 ID，装进手环不覆盖官方表盘，批量时自动避让
- **装机前自检**：`verify` 按真实装机门禁判定；`--deep` 走 section 定义表
- **零依赖**：CLI 只用 Python 标准库；网页版是单个 HTML 文件，离线可用

## 快速开始

```bash
git clone https://github.com/dian-sen/facex.git
cd facex

# 列出固件里所有表盘
python3 facex.py list 你的固件.bin

# 导出全部（.bin + 预览图 + 打包 zip）
python3 facex.py extract 你的固件.bin -o out

# 只要其中某一个，并改个名
python3 facex.py extract 你的固件.bin -o out --contains 光隙 --rename 我的表盘
```

输出：

```
out/
├── 表盘包_8个_2026-12-18.zip    ← 每个表盘 名.bin + 名.png 一对
├── 光隙.bin
├── 光隙.png
└── faces.json                    ← ID / 名称 / 大小 / sha256 / 校验结果
```

### 网页版（在线）

| | |
|---|---|
| 完整地址 | **https://dian-sen.github.io/facex/** |
| 短链 | **https://is.gd/JqknZl** |

[![扫码打开在线版](docs/qr-online.svg)](https://dian-sen.github.io/facex/)

手机扫码直接打开（`docs/qr-online.png` 是同内容的位图版）：

直接用浏览器打开上面地址，拖入固件即可，不用装任何东西。

### 网页版（离线单文件）

直接双击 `facex-web.html`，把固件拖进去：卡片列出所有表盘 + 预览图，勾选后一键导出。
全部在浏览器内存里完成，文件不上传。

```bash
python3 serve.py 8777     # 可选：起本地服务，手机同局域网打开
```

## 支持范围

| 固件形态 | 处理方式 | 实测机型 |
|---|---|---|
| 官方 zip（含 `vela_resource.bin`） | 解压 → 解析 Vela romfs | 手环 11 `q66cn`、手环 10 Pro `p67cn` |
| 裸 `vela_resource.bin` | 直接解析 romfs | — |
| 裸 yaffs2 镜像 | 按 `5A A5 34 12` 抠取，尺寸由 section 表推算 | 手环 8 `m66gl` |
| Zepp OS 项目包 | 原样导出，读 `app.json` 取 ID/名称 | 手环 7 系 |

## 已验证

| 固件 | 表盘数 | 导出字节与固件一致 | 深度校验 |
|---|---|---|---|
| 手环 11 `q66cn` fw4.100.179（66.7 MB） | 8 | 8/8 | 8/8 |
| 手环 10 Pro `p67cn` fw4.103.053（111.8 MB） | 17 | 17/17 | 17/17 |
| 手环 8 `m66gl` fw2.1.8（48.4 MB，裸 yaffs2） | 7 | 7/7 | 7/7 |

网页版与 CLI 对同一固件的抠取结果逐字节一致（sha256 比对）。

## 命令行

| 命令 | 说明 |
|---|---|
| `list <固件>` | 列出所有表盘（ID / 名称 / 大小 / 预览 / 来源），`--json` 输出 JSON |
| `extract <固件> -o <目录>` | 导出，见下表 |
| `inspect <表盘.bin>` | 打印头部信息与布局判定 |
| `verify <表盘.bin> [--deep]` | 装机前自检 |
| `preview <表盘.bin> -o p.png` | 单独抠预览图 |

### `extract` 的参数

| 参数 | 作用 |
|---|---|
| `--id 12 34` | 按表盘 ID 精确导出 |
| `--index 0-2,5` | 按 `list` 的序号导出 |
| `--contains 关键词` | 名称 / ID 含该子串 |
| `--rename 名字` | 改写表盘名称（0x68 起 60 字节定长） |
| `--reid 900000001` | 改写 ID，装机不覆盖官方表盘 |
| `--reid-base 900000001` | 批量递增，自动跳过固件已占用 ID |
| `--no-preview` | 只要 `.bin`，不导出预览图 |
| `--deep` | 深度校验（走 section 定义表） |
| `--manifest` | 把 `faces.json` 一起塞进 zip |

### 导出产物规则

| 情形 | 产物 |
|---|---|
| 单个 + 带预览（默认） | `表盘包_1个_日期.zip` → 内含 `名.bin` + `名.png` |
| 单个 + `--no-preview` | 直接一个 `名.bin`，不打包 |
| 多个 | `表盘包_N个_日期.zip` → 每个表盘 `名.bin` + `名.png` 一对 |

重名自动补 `(2)`、`(3)`…；名称为空时退回 ID。

## 装进手环

导出的 `.bin` 走第三方链路安装：

| 工具 | 平台 | 说明 |
|---|---|---|
| [minstall](https://github.com/HyperionD/minstall) | Linux / Android | Rust，SPP/RFCOMM ch5 + authkey |
| [miband-hack](https://github.com/ptrinh/miband-hack) | 浏览器 | Web Serial / Web Bluetooth，无需装软件 |
| [openmemeband](https://github.com/TouchTechClub/openmemeband) | Android | Kotlin，协议文档最全 |
| AstroBox | 多端 | 设备页 → 表盘 → `+` → 选本地 `.bin` |

> `miband-hack` 自带的结构校验会拒绝面数 > 4 的多样式表盘，那是**安装器自身的限制**，
> 文件本身没问题；换 minstall / AstroBox 即可。详见 [faq](docs/faq.md)。

## 固件从哪下

- [AstralSightStudios/MiWearFirmwareArchives](https://github.com/AstralSightStudios/MiWearFirmwareArchives)（上游）
- [hrk666666/firmware-archives-public](https://github.com/hrk666666/firmware-archives-public)（镜像）

## 开发

仓库结构：

```
facex.py                     CLI（纯标准库）
facex-core.js                网页版的同一套格式实现
_web_template.html           网页版模板
build.py                     把 core 内联进模板 -> facex-web.html
serve.py                     本地静态服务
test_facex.py                Python 回归测试（合成 fixture）
test/test-core.mjs           JS 核心自测（命名 / CRC32 / zip / PNG）
docs/format.md               二进制格式笔记
docs/faq.md                  常见问题
```

改完代码跑：

```bash
python3 test_facex.py        # Python 端
node test/test-core.mjs      # JS 端
python3 build.py             # 重建 facex-web.html
```

两套测试都不需要真固件，合成 fixture 就够。

## 格式笔记

romfs 条目结构、表盘主头、面头 stride、section 定义项、预览图三种编码、i18n 名称表、
以及 `.face`（Lua 表盘）为什么和 `.bin` 不兼容——全在 [docs/format.md](docs/format.md)。

## 致谢

格式结论参考并交叉验证了这些项目：

- [utsabfdahal/band10-toolkit](https://github.com/utsabfdahal/band10-toolkit) — 头部与预览偏移
- [TouchTechClub/openmemeband](https://github.com/TouchTechClub/openmemeband) — 协议与预览编码文档
- [ptrinh/miband-hack](https://github.com/ptrinh/miband-hack) — 结构校验规则
- [xaiojie/band11-lab](https://github.com/xaiojie/band11-lab) — romfs 解析
- [AIR-pixel/miband11-watchface-maker](https://github.com/AIR-pixel/miband11-watchface-maker) — `.face` 布局

## 许可

MIT。与小米公司无任何关联；固件与表盘版权归原厂所有，本工具只做本地解析。