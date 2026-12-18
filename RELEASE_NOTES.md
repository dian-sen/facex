# facex v1.0.0

从小米穿戴固件包里提取**可直接安装**的表盘 `.bin`，字节原样，零依赖。

## 下载

| 文件 | 说明 |
|---|---|
| `facex-web-v1.0.0.html` | 单文件网页版，双击打开、拖入固件即可用（离线） |
| `facex.py` | CLI，Python 3.8+，无第三方依赖 |
| `facex-v1.0.0-src.zip` | 完整源码 |
| `SHA256SUMS.txt` | 校验和 |

## 亮点

- **三种固件形态**：官方 zip、裸 `vela_resource.bin`、裸 yaffs2 镜像（手环 8 等老包）
- **预览图同步导出**：每个表盘 `名.bin` + `名.png` 成对
- **一键改名 / 改 ID**：`--rename` 改头部名称，`--reid` 换 ID 与官方表盘共存
- **装机前自检**：`verify` 按真实装机门禁判定
- **网页版离线可用**：内置纯 JS PNG 编码器与 zip 打包器，不依赖 canvas 或压缩库

## 实测

| 固件 | 表盘数 | 导出字节与固件一致 | 深度校验 |
|---|---|---|---|
| 小米手环 11 `q66cn` fw4.100.179 | 8 | 8/8 | 8/8 |
| 小米手环 10 Pro `p67cn` fw4.103.053 | 17 | 17/17 | 17/17 |
| 小米手环 8 `m66gl` fw2.1.8（裸 yaffs2） | 7 | 7/7 | 7/7 |

## 用法

```bash
python3 facex.py list    固件.bin
python3 facex.py extract 固件.bin -o out
python3 facex.py extract 固件.bin -o out --contains 光隙 --rename 我的表盘
python3 facex.py verify  光隙.bin
```

网页版：打开 `facex-web-v1.0.0.html`，把固件拖进去，勾选表盘，导出 zip。

## 安装到设备

导出的 `.bin` 用 [minstall](https://github.com/HyperionD/minstall) /
[miband-hack](https://github.com/ptrinh/miband-hack) /
[openmemeband](https://github.com/TouchTechClub/openmemeband) 或 AstroBox 装回手环。

## 已知限制

- 手环 4/5/6 的华米 `.res` 老格式不支持
- 可编辑 / 相册类表盘的头部布局未完全逆向（导出字节仍与固件一致）
- `miband-hack` 自带校验会拒绝多样式表盘，属安装器限制，换 minstall / AstroBox 即可
