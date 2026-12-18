# 格式笔记

这份文档记录 facex 解析小米穿戴固件时用到的全部二进制结构。
内容来自对真实固件（手环 11 `q66cn`、手环 10 Pro `p67cn`、手环 8 `m66gl`）的逐字节分析，
并与其他开源实现交叉验证。**不是官方规范**。

所有多字节整数均为小端序，唯一例外是 romfs 的条目头（大端）。

## 1. 固件包的三种形态

| 形态 | magic / 特征 | 处理方式 |
|---|---|---|
| 官方 zip 包 | `PK\x03\x04` | 解出 `vela_resource.bin` 再解析 romfs |
| 裸 vela_resource.bin | 无 zip 头，`0x20` 处是 romfs 根目录条目 | 直接解析 romfs |
| 裸 yaffs2 镜像 | `78 56 34 12` + 版本串（手环 8） | 全盘搜 `5A A5 34 12` 抠表盘 |

固件 zip 内的典型成员：

```
ota.sh                刷机脚本
vela_ap.bin           应用处理器固件
vela_ota.bin          OTA 载荷
vela_resource.bin     资源分区（Vela 版 romfs），表盘在里面
META-INF/*            签名
```

## 2. Vela romfs

条目头 16 字节，**大端**：

```
offset  size  field
+0      4     next_filehdr  低 4 位 = 类型（9=目录，2=普通文件，0=./..），高位 = 同级下一条目偏移
+4      4     spec_info     目录时 = 第一个子条目偏移
+8      4     size          文件长度
+12     4     checksum
+16     ...   文件名（NUL 结尾）
```

文件数据从 `align16(条目偏移 + 16 + 名字长度 + 1)` 开始，长度 = `size`。

根目录条目固定在 `0x20`。`/watchface/<id>/resource.bin` 就是要找的表盘本体；
`/watchface/aod/<id>/resource.bin` 是息屏表盘。

## 3. 表盘 `.bin`（v2 族，`5A A5 34 12`）

### 3.1 主头 `0x00–0xA7`

| 偏移 | 长度 | 字段 |
|---:|---:|---|
| `0x00` | 4 | magic `5A A5 34 12` |
| `0x04` | 1 | 未知（多样式表盘非 0） |
| `0x10` | 4 | 设备标志，常见 `0x00000800` |
| `0x1C` | 2 | 面数（1 普通，2 含 AOD，多值 = 多样式） |
| `0x1E` | 2 | 样式数 |
| `0x20` | 4 | 预览图块偏移 |
| `0x28` | 24 | 表盘 ID（ASCII 十进制，NUL 填充） |
| `0x68` | 0x3C | 名称（UTF-8，NUL 填充）；`FF FF FF FF` 表示走 i18n 表 |
| `0x74` | 4 | i18n 名称表偏移 |
| `0x78` | 4 | i18n 名称表大小 |

### 3.2 面头 `0x58` 字节一份

从 `0xA8` 起，共「面数」份。每份里 8 个 section 各占一对 `u32`（count, 绝对偏移）：

| 面头内偏移 | section | 内容 |
|---:|---:|---|
| `+0x04` | — | 该面的预览图偏移 |
| `+0x08` | 0 | 基础元素 |
| `+0x18` | 2 | 单图资源 |
| `+0x20` | 3 | 图组 |
| `+0x28` | 4 | 动画 |
| `+0x30` | 5 | JS / Lua 脚本 |
| `+0x40` | 7 | 控件属性 |
| `+0x48` | 8 | 可编辑属性 |
| `+0x50` | 9 | 跳转属性 |

**多样式表盘的面头不一定紧挨着**：带名称块时 stride 是 `0xB0`，否则 `0x58`。
`facex.py inspect` 会输出判定结果（standard / wide / unknown）。

### 3.3 section 定义项（16 字节）

| 偏移 | 长度 | 字段 |
|---:|---:|---|
| `+0x00` | 2 | index |
| `+0x03` | 1 | type |
| `+0x08` | 4 | 数据绝对偏移 |
| `+0x0C` | 4 | 数据长度 |

### 3.4 预览图块

`0x20` 指向的位置：

```
u8   sign    0x00 = 32 位 BGRA，0x10 = 调色板
u8   flags   0 = 原样，4 = RLE 压缩
u16  pad
u16  width
u16  height
u32  payload 长度
...  payload
```

**压缩 payload**（`flags & 4`）：

```
+0  4  magic E0 21 A5 5A
+4  4  u32 = rawLength << 4 | unit       unit = 每个 RLE 单元字节数（1/2/4）
+8  ...  run 序列
```

每个 run 的控制字节 `c`：

- `c & 0x80` 置位 → 字面量：复制接下来 `(c & 0x7F) × unit` 字节
- 否则 → 重复：把接下来 `unit` 字节重复 `c` 次

解出来的像素顺序是 **B, G, R, A**（直通 alpha，非预乘）。

**调色板**（`sign = 0x10`）：raw = 1024 字节调色板（256 × BGRA）+ 每像素 1 字节索引。

### 3.5 i18n 名称表

仅在 `0x68` 为 `FF FF FF FF` 时使用：

```
u64  语言位图      bit0=en_US, bit1=zh_CN, bit2=zh_TW, bit3=ja_JP, ...
u32  长度 × N      每个置位的语言一个
utf8 字符串 × N    依次排布
```

完整位序见 `facex.py` 的 `LOCALES`。手环 11 的 6 个官方表盘全走这条路。

## 4. `.face`（Lua 表盘）不是这个格式

`.face` 是 Vela Lua 动态表盘的容器，magic 也是 `5A A5 34 12`，但布局完全不同：

```
[0,64)     文件头      [4]=0, [5]=ID 长度(=10), [40,50)=ID
[64,172)   Title       [104,120) 固定 16 字节标题
[172,272)  元数据      [216] 文件数 N
272 起     (N+1)×16    索引表，末条是哨兵
...        数据区      lua/main.lua + lua/face_XX.png，4 字节对齐
末尾       431 KB      尾部位图 212×520 RGBA8888（固定）
```

里面的内容是**真文件**（Lua 脚本 + PNG 帧）；v2 族 `.bin` 里只有编译后的 section 块，
没有 Lua、没有独立 PNG。两者互不兼容，改后缀没用。

## 5. 装机门禁

| 安装器 | 检查项 | 多样式表盘（`0x1C > 4`） |
|---|---|---|
| minstall（Rust/SPP） | magic + ID 纯数字 | 能装 |
| AstroBox | magic + ID | 能装 |
| miband-hack（浏览器） | 面数 1–4 + section 表越界检查 | 被安装器自身的检查拦下 |

`facex.py verify` 按真实门禁判定（magic / ID / 名称 / 预览图可解码）；
`--deep` 才走 section 定义表。

## 6. 参考

- `utsabfdahal/band10-toolkit` → `docs/format.md`、`parser/binary.ts`（头部与预览偏移交叉验证）
- `TouchTechClub/openmemeband` → `docs/protocol/spec-face-rpk-formats.md`、`face-previews.md`
- `ptrinh/miband-hack` → `src/watchface/check.ts`（结构校验规则）
- `xaiojie/band11-lab` → `watchface/tools/extract_watchfaces.py`（romfs 解析）
- `AIR-pixel/miband11-watchface-maker` → `docs/face格式规范.md`（`.face` 布局）
