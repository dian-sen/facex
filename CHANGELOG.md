# Changelog

## v1.0.0

首个版本。

### 提取

- 官方 zip 固件（含 `vela_resource.bin`）→ 解析 Vela romfs → 导出 `/watchface/<id>/resource.bin`
- 裸 `vela_resource.bin` 直接解析
- 裸 yaffs2 镜像（手环 8 等无 romfs 的老包）按 `5A A5 34 12` 抠取，尺寸由 section 表 + 预览块推算
- Zepp OS 项目包（内部是 zip 的表盘）原样导出并读 `app.json` 取 ID/名称

### 导出

- 文件名 = **表盘名**，`--rename` 可整段改写（同时清 i18n 名称表指针）
- **预览图与 .bin 同步导出**：同名 `.png`
- 单个带预览 / 多个 → 打包 `表盘包_N个_日期.zip`，包内每个表盘 `名.bin` + `名.png` 一对
- 单个 `--no-preview` → 直接给裸 `名.bin`
- 重名自动补 `(2)`、`(3)`…；名称为空退回 ID
- `--reid` / `--reid-base` 改写表盘 ID，批量时自动跳过固件已占用 ID

### 校验

- `verify` 按真实装机门禁判定（magic / ID / 名称 / 预览图）
- `verify --deep` 走 section 定义表；自动识别面头 stride `0x58` / `0xB0`

### 界面

- CLI（纯标准库）
- 单文件网页版（离线，拖入固件、卡片预览、批量导出 zip）

### 已验证

| 固件 | 表盘数 | 字节一致 | 深度校验 |
|---|---|---|---|
| 手环 11 `q66cn` fw4.100.179 | 8 | 8/8 | 8/8 |
| 手环 10 Pro `p67cn` fw4.103.053 | 17 | 17/17 | 17/17 |
| 手环 8 `m66gl` fw2.1.8（裸 yaffs2） | 7 | 7/7 | 7/7 |
