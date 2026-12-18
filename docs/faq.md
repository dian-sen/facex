# 常见问题

## 为什么导出的是 `.bin` 而不是 PNG？

装机认的就是 `.bin`。表盘是已编译二进制，图片、图组、控件、跳转全是指向绝对偏移的引用。
facex 只做「提取 + 原样导出 + 可选改 ID/名称」，其余字节一个不动，所以导出的文件与固件里
那份 `sha256` 完全一致。预览图是**附带**产出，不是产物本体。

## `.face` 和 `.bin` 有什么区别？能互相转换吗？

`.face` 是 Vela **Lua 动态表盘**的容器，里面装的是 `lua/main.lua` + 一堆 PNG 帧；
`.bin`（v2 族）里只有编译后的 section 块。两者 magic 相同但布局完全不同，**互不转换**。
详见 [format.md](format.md) 第 4 节。

## 导出的 `.bin` 能直接装吗？

能。走第三方链路：

- [minstall](https://github.com/HyperionD/minstall) — Rust，SPP/RFCOMM ch5 + authkey
- [miband-hack](https://github.com/ptrinh/miband-hack) — 浏览器 Web Serial / Web Bluetooth
- [openmemeband](https://github.com/TouchTechClub/openmemeband) — Kotlin
- AstroBox — 设备页 → 表盘 → `+` → 选本地 `.bin`

## 为什么我的表盘装上去没变化 / 覆盖了官方表盘？

表盘 ID 相同会覆盖。导出时加 `--reid 900000001`（或 `--reid-base` 批量）换新 ID，
就能和官方表盘共存。批量模式会用固件里已有的 ID 做避让。

## `verify --deep` 报「面数异常」怎么办？

那是**可编辑 / 相册类表盘**，它们的 `0x1C` 字段不是面数，头部布局另有一套。
facex 遇到这种情况会判为 `unknown` 并只校验活动样式。
导出字节仍然与固件完全一致，装机不受影响。

## 为什么网页版导出的 PNG 比 CLI 的大？

网页版用内置的纯 JS PNG 编码器（stored deflate，不走压缩算法），保证离线可用、
不依赖 canvas 或压缩库；CLI 用 zlib 压缩。**像素逐点一致**，只是体积不同。

## 支持哪些机型？

凡是 Vela / HyperOS 系（手环 8 / 9 / 9 Pro / 10 / 10 Pro / 11、Redmi Watch 系列、小米手表 S3/S4/S5）：
走 romfs 解析。手环 8 这类老包是裸 yaffs2 镜像，走 magic 抠取。
手环 4/5/6 的 `.res` 华米老格式暂不支持。

## 固件从哪下？

- [AstralSightStudios/MiWearFirmwareArchives](https://github.com/AstralSightStudios/MiWearFirmwareArchives)（上游）
- [hrk666666/firmware-archives-public](https://github.com/hrk666666/firmware-archives-public)（镜像）

## 改完代码要跑什么？

`python3 test_facex.py` 用合成 fixture 覆盖了 romfs 遍历、i18n 名称、预览解码（压缩/未压缩）、
结构校验、ID/名称改写、端到端 CLI（含 zip 内容）；`node test/test-core.mjs` 覆盖 JS 端的
命名、CRC32、zip 往返、PNG 编码。没有真固件也能全跑。
