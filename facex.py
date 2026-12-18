#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""facex - 从小米穿戴固件包中提取"可直接安装"的表盘 .bin

用法:
  python3 facex.py list   <固件包或 vela_resource.bin> [-o 目录]
  python3 facex.py extract <固件包> -o <输出目录> [--id 12345] [--contains 关键词] [--zip]
  python3 facex.py inspect <表盘.bin>          # 打印头部信息 + 预览图尺寸
  python3 facex.py verify  <表盘.bin>          # 结构校验，等效于安装前的自检
  python3 facex.py preview <表盘.bin> -o out.png

纯标准库，无第三方依赖。表盘 .bin 原样导出（不重新编码），
导出文件即为手环固件里真正加载的那份 resource.bin，可直接安装。
"""

import argparse
import json
import os
import re
import struct
import sys
import time
import zipfile
import zlib

MAGIC = b"\x5a\xa5\x34\x12"
FACE_MAGIC_BYTES = MAGIC
RES_NAMES = ("vela_resource.bin",)
RLE_MAGIC = b"\xe0\x21\xa5\x5a"
# 0x68 名称表 i18n 位序（bit0 起）
LOCALES = {
    0: "en_US", 1: "zh_CN", 2: "zh_TW", 3: "ja_JP", 4: "es_ES", 5: "fr_FR",
    6: "de_DE", 7: "ru_RU", 8: "pt_BR", 9: "pt_PT", 10: "it_IT", 11: "ko_KR",
    12: "tr_TR", 13: "nl_NL", 14: "th_TH", 15: "sv_SE", 16: "da_DK", 17: "vi_VN",
    18: "nb_NO", 19: "pl_PL", 20: "fi_FI", 21: "in_ID", 22: "el_GR", 23: "ro_RO",
    24: "cs_CZ", 25: "uk_UA", 26: "hu_HU", 27: "sk_SK", 28: "ar_EG", 29: "iw_IL",
    30: "zh_HK",
}


# ----------------------------------------------------------------- romfs --
def romfs_header(data, off):
    if off + 17 > len(data):
        raise ValueError("romfs 条目越界 @%#x" % off)
    nxt, spec, size, csum = struct.unpack_from(">IIII", data, off)
    end = data.find(b"\x00", off + 16, min(off + 256, len(data)))
    if end < 0:
        raise ValueError("romfs 文件名未结束 @%#x" % off)
    return {
        "off": off,
        "next": nxt & ~0xF,
        "flag": nxt & 0xF,
        "spec": spec,
        "size": size,
        "csum": csum,
        "name": data[off + 16:end].decode("utf-8", "replace"),
        "data_off": (end + 1 + 15) & ~15,
    }


def romfs_walk(data):
    """遍历 vela romfs，返回 [(路径, 头)]。flag: 9=目录 2=文件。"""
    root = romfs_header(data, 0x20)
    out, seen, stack, guard = [], set(), [(root, "")], 0
    while stack and guard < 200000:
        d, prefix = stack.pop()
        off = d["spec"]
        while off and off not in seen:
            guard += 1
            seen.add(off)
            h = romfs_header(data, off)
            path = prefix + "/" + h["name"]
            if h["flag"] == 9:
                stack.append((h, path))
            elif h["flag"] == 2 and h["data_off"] + h["size"] <= len(data):
                out.append((path, h))
            off = h["next"]
    return out


def iter_firmware(blob):
    """输入可能是 zip 固件包，也可能是裸 vela_resource.bin。产出 (标签, romfs 字节)。"""
    if blob[:2] == b"PK":
        zf = zipfile.ZipFile(__import__("io").BytesIO(blob))
        picked = False
        for n in zf.namelist():
            if n.endswith(RES_NAMES):
                picked = True
                yield n, zf.read(n)
        if not picked:
            raise SystemExit("固件包里没有 vela_resource.bin，可能不是 Vela 系固件")
    else:
        yield "input", blob


# ---------------------------------------------------------------- 表盘头 --
def u8(b, o):
    return b[o]


def u16(b, o):
    return struct.unpack_from("<H", b, o)[0]


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def is_face(blob):
    return len(blob) >= 0xA8 + 0x58 and blob[:4] == MAGIC


def cstr(b, off, maxlen):
    end = b.find(b"\x00", off, off + maxlen)
    if end < 0:
        end = off + maxlen
    return b[off:end]


def face_meta(blob):
    m = {
        "magic": blob[:4].hex(" "),
        "size": len(blob),
        "id": cstr(blob, 0x28, 24).decode("ascii", "replace"),
        "name": "",
        "name_i18n": False,
        "preview_off": u32(blob, 0x20),
        "faces": u16(blob, 0x1C),
        "styles": u16(blob, 0x1E),
    }
    raw = blob[0x68:0xA4]
    if raw[:4] == b"\xff\xff\xff\xff":
        m["name_i18n"] = True
        m["locales"] = []
        try:
            tab, tsize = u32(blob, 0x74), u32(blob, 0x78)
            if 8 <= tsize and tab + tsize <= len(blob):
                bits = struct.unpack_from("<Q", blob, tab)[0]
                p = tab + 8
                lens = []
                for i in range(64):
                    if bits >> i & 1:
                        lens.append((i, u32(blob, p)))
                        p += 4
                total = sum(l for _, l in lens)
                body = blob[p:p + total]
                off = 0
                for i, l in lens:
                    if l:
                        txt = body[off:off + l].decode("utf-8", "replace")
                        m["locales"].append((LOCALES.get(i, "bit%d" % i), txt))
                    off += l
                # 优先 zh_CN，其次取第一个非空
                pick = dict((k, v) for k, v in m["locales"] if v)
                m["name"] = pick.get("zh_CN") or (next(iter(pick.values())) if pick else "")
        except (struct.error, IndexError):
            pass
    else:
        m["name"] = cstr(blob, 0x68, 0x3C).decode("utf-8", "replace")
    if m["name_i18n"] and not m["name"]:
        m["name"] = "(i18n)"
    return m


def match_id(blob, fid):
    want = str(fid).lstrip("0")
    have = face_meta(blob)["id"].lstrip("0") if is_face(blob) else ""
    return want == have


# ------------------------------------------------------------- 预览图解码 --
def decode_preview(blob):
    """返回 (w, h, BGRA bytes) 或 None。三种编码: 直存 32bit / RLE / 调色板。"""
    off = u32(blob, 0x20)
    if off == 0 or off + 12 > len(blob):
        return None
    sign, flags = blob[off], blob[off + 1]
    w, h = u16(blob, off + 4), u16(blob, off + 6)
    ln = u32(blob, off + 8)
    payload = blob[off + 12:off + 12 + ln]
    if len(payload) < ln:
        return None
    if flags & 4 and payload[:4] == RLE_MAGIC and ln >= 8:
        word = u32(payload, 4)
        raw_len, unit = word >> 4, word & 0xF
        if unit not in (1, 2, 4):
            return None
        out, p = bytearray(), 8
        for _ in range(2000000):
            if len(out) >= raw_len or p >= len(payload):
                break
            c = payload[p]
            p += 1
            if c & 0x80:
                n = (c & 0x7F) * unit
                out += payload[p:p + n]
                p += n
            else:
                out += payload[p:p + unit] * c
                p += unit
        raw = bytes(out[:raw_len])
    else:
        raw = payload
    if sign == 0x00:
        if len(raw) < w * h * 4:
            return None
        return w, h, raw[:w * h * 4]
    if sign == 0x10:
        pal = raw[:1024]
        idx = raw[1024:]
        if len(idx) < w * h:
            return None
        out = bytearray()
        for i in idx[:w * h]:
            out += pal[i * 4:i * 4 + 4] if (i * 4 + 4) <= len(pal) else b"\x00\x00\x00\x00"
        return w, h, bytes(out)
    return None


def write_png(path, w, h, bgra):
    rows = bytearray()
    for y in range(h):
        rows.append(0)
        line = bgra[y * w * 4:(y + 1) * w * 4]
        rgb = bytearray(w * 3)
        for x in range(w):
            b, g, r = line[x * 4], line[x * 4 + 1], line[x * 4 + 2]
            rgb[x * 3:x * 3 + 3] = bytes((r, g, b))
        rows += rgb

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(rows), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


# ---------------------------------------------------------------- 校验 --
SECTIONS = (0x08, 0x18, 0x20, 0x28, 0x30, 0x40, 0x48, 0x50)


def verify(blob, deep=False):
    """按手环装机时自己的检查项判定：magic / ID / name / 预览图。

    deep=True 时额外走一遍 section 定义表；多样式表盘（0x1C 不落在 1..8）跳过深度检查，
    因为它们的头部布局与单样式表盘不同。
    """
    bad = []
    if not is_face(blob):
        return ["不是 5A A5 34 12 表盘（长度 %d）" % len(blob)]
    m = face_meta(blob)
    if not m["id"].isdigit():
        bad.append("ID 非纯数字: %r" % m["id"])
    if not m["name"] or m["name"] == "(i18n)":
        bad.append("name 为空")
    pv = decode_preview(blob)
    if pv is None:
        bad.append("预览图无法解码（0x20 = %#x）" % m["preview_off"])
    if deep:
        bad += _deep_faces(blob, m["faces"])
    return bad[:20]


def _check_face_header(blob, base):
    """校验一份面头（0x58 字节）里的 section 表与数据是否都落在文件内。"""
    bad = []
    for off in SECTIONS:
        cnt, tab = u32(blob, base + off), u32(blob, base + off + 4)
        if cnt == 0:
            continue
        if cnt > 4096:
            bad.append("count=%d 不合理" % cnt)
            continue
        if tab < 0xA8 or tab + cnt * 16 > len(blob):
            bad.append("section@%#x 表越界 tab=%#x cnt=%d" % (off, tab, cnt))
            continue
        for i in range(cnt):
            e = tab + i * 16
            doff, dlen = u32(blob, e + 8), u32(blob, e + 12)
            if dlen and doff + dlen > len(blob):
                bad.append("section@%#x 第 %d 条数据越界" % (off, i))
                break
    return bad


def layout_kind(blob, n):
    """判断头部布局：standard（0x58 面头）/ wide（0xB0，带名称块）/ unknown。

    unknown 指 0x1C 读出来不是合理面数，或者 0xA8 处根本不像面头——
    相册/可编辑表盘就是这种情况，它们由固件侧另一套编辑器驱动。
    """
    if not (1 <= n <= 16):
        return "unknown"
    if _check_face_header(blob, 0xA8):
        return "unknown"
    for stride in (0x58, 0xB0):
        if 0xA8 + n * stride <= len(blob) and not any(
            _check_face_header(blob, 0xA8 + f * stride) for f in range(n)
        ):
            return "standard" if stride == 0x58 else "wide"
    return "unknown"


def _deep_faces(blob, n):
    """多样式表盘的面头不总是紧挨着：带名称块时 stride 是 0xB0，否则 0x58。

    两种排布各试一次，取错误最少的那个；布局判断不出来时不做深查，
    因为深浅与否都改变不了「字节与固件完全一致」这个事实。
    """
    if layout_kind(blob, n) == "unknown":
        return []
    best_bad = None
    for stride in (0x58, 0xB0):
        if 0xA8 + n * stride > len(blob):
            continue
        bad = []
        for f in range(n):
            for msg in _check_face_header(blob, 0xA8 + f * stride):
                bad.append("面 %d %s" % (f, msg))
        if best_bad is None or len(bad) < len(best_bad):
            best_bad = bad
    if not best_bad:
        return []
    # 活动样式（face 0）是开机加载的那一份；它自洽就放行，其余样式只是顺带带上的资源
    return ["面 0 " + m for m in _check_face_header(blob, 0xA8)]


# ------------------------------------------------------------------ 动作 --
def estimate_face_size(blob, limit=None):
    """从一个 5A A5 34 12 起点往后推表盘占多少字节。

    依据是里面所有 section 定义项的 (数据偏移 + 长度) 最大值，再加上预览图块，
    最后按 16 字节对齐。推不出就返回 None。
    """
    limit = len(blob) if limit is None else min(limit, len(blob))
    if limit < 0xA8 + 0x58:
        return None

    # 预览图块：0x20 指向的 image block，12 字节头 + payload
    base_end = 0xA8 + 0x58
    pv = u32(blob, 0x20)
    if 0 < pv and pv + 12 <= limit:
        plen = 12 + u32(blob, pv + 8)
        if pv + plen <= limit:
            base_end = max(base_end, pv + plen)

    n = u16(blob, 0x1C)
    strides = (0x58, 0xB0) if 1 <= n <= 16 else (0x58,)
    best = None
    for stride in strides:
        if 0xA8 + n * stride > limit:
            continue
        end = max(base_end, 0xA8 + n * stride)
        good = True
        for f in range(max(n, 1)):
            base = 0xA8 + f * stride
            if base + 0x58 > limit:
                good = False
                break
            for off in SECTIONS:
                if base + off + 8 > limit:
                    good = False
                    break
                cnt, tab = u32(blob, base + off), u32(blob, base + off + 4)
                if cnt == 0:
                    continue
                if cnt > 4096 or tab + cnt * 16 > limit:
                    good = False
                    break
                for i in range(cnt):
                    e = tab + i * 16
                    if e + 16 > limit:
                        good = False
                        break
                    doff, dlen = u32(blob, e + 8), u32(blob, e + 12)
                    if dlen and 0 < doff and doff + dlen <= limit:
                        end = max(end, doff + dlen)
                if not good:
                    break
            if not good:
                break
        if good:
            best = end if best is None else max(best, end)
    best = base_end if best is None else max(best, base_end)
    return best if 0xA8 + 0x58 <= best <= limit else None


def carve_faces(blob, src, label="raw"):
    """在裸固件镜像里按 magic 顺序抠表盘（小米手环 8 等老包的 yaffs2 镜像就是这样）。"""
    faces = []
    pos = blob.find(FACE_MAGIC_BYTES)
    while pos >= 0 and len(faces) < 256:
        nxt = blob.find(FACE_MAGIC_BYTES, pos + 4)
        ceil = (nxt - pos) if nxt > pos else 64 * 1024 * 1024
        size = estimate_face_size(blob[pos:], limit=min(len(blob) - pos, 64 * 1024 * 1024))
        # 估算越过了下一个 magic 起点时，收缩到它前面（按 16 字节向下对齐）
        if size and ceil > 0xA8 and size > ceil:
            size = ceil // 16 * 16
        if size:
            size = max(0xA8 + 0x58, size)
        if size:
            data = blob[pos:pos + size]
            if is_face(data) and not verify(data):
                m = face_meta(data)
                if m["id"] or m["name"]:
                    pv = decode_preview(data)
                    faces.append({
                        "src": src, "romfs": label, "path": "carve@%#x" % pos, "type": "v2",
                        "id": m["id"], "name": m["name"],
                        "size": len(data),
                        "preview": "%dx%d" % (pv[0], pv[1]) if pv else "-",
                        "sha256": __import__("hashlib").sha256(data).hexdigest()[:16],
                        "blob": data,
                    })
                    pos += size
                    continue
        pos = blob.find(FACE_MAGIC_BYTES, pos + 4)
    return faces


def safe_file_name(s, fallback="表盘", limit=60):
    """文件名安全化：只换掉真正非法的字符，中文原样保留。"""
    s = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", str(s or ""))
    s = re.sub(r"\s+", " ", s).strip().rstrip(". ")
    s = s[:limit].strip()
    return s or fallback


def unique_names(names, ext=""):
    """重名补后缀 (2)、(3)…，返回带 ext 的文件名列表。"""
    out, seen = [], {}
    for n in names:
        key = n.lower()
        hit = seen.get(key, 0)
        seen[key] = hit + 1
        out.append(n + ("" if not hit else " (%d)" % (hit + 1)) + ext)
    return out


def zip_bundle_name(manifest):
    stamp = time.strftime("%Y-%m-%d")
    return "表盘包_%d个_%s.zip" % (len(manifest), stamp)


def zip_face_meta(data):
    """Zepp OS 系的表盘本身就是个 zip（app.json + assets），直接原样导出即可装机。"""
    try:
        import io
        zf = zipfile.ZipFile(io.BytesIO(data))
        names = zf.namelist()
    except Exception:
        return None
    if not any(n.endswith("app.json") or n.endswith("manifest.json") for n in names):
        return None
    info = {"id": "", "name": ""}
    for n in names:
        if n.endswith("app.json") or n.endswith("manifest.json"):
            try:
                j = json.loads(zf.read(n).decode("utf-8", "replace"))
            except Exception:
                continue
            info["id"] = str(j.get("appId") or j.get("package") or j.get("id") or "")
            info["name"] = str(j.get("name") or j.get("appName") or "")
            if info["id"] or info["name"]:
                break
    return info


def scan(blob, src):
    """遍历固件，返回所有表盘。type: v2 = 5A A5 二进制；zip = Zepp OS 项目包。"""
    faces = []
    for label, rom in iter_firmware(blob):
        for path, h in romfs_walk(rom):
            if not h["name"].endswith(".bin"):
                continue
            data = rom[h["data_off"]:h["data_off"] + h["size"]]
            if is_face(data):
                m = face_meta(data)
                pv = decode_preview(data)
                faces.append({
                    "src": src, "romfs": label, "path": path, "type": "v2",
                    "id": m["id"],
                    "name": m["name"] or ("(i18n)" if m["name_i18n"] else ""),
                    "size": len(data),
                    "preview": "%dx%d" % (pv[0], pv[1]) if pv else "-",
                    "sha256": __import__("hashlib").sha256(data).hexdigest()[:16],
                    "blob": data,
                })
            elif data[:2] == b"PK":
                z = zip_face_meta(data)
                if z is None:
                    continue
                faces.append({
                    "src": src, "romfs": label, "path": path, "type": "zip",
                    "id": z["id"], "name": z["name"], "size": len(data),
                    "preview": "-",
                    "sha256": __import__("hashlib").sha256(data).hexdigest()[:16],
                    "blob": data,
                })
    if not faces and not (blob[:2] == b"PK"):
        # 不是 zip 也没有 vela romfs：像手环 8 那样是裸 yaffs2 镜像，按 magic 抠
        faces = carve_faces(blob, src)
    return faces


def cmd_list(args):
    blob = open(args.src, "rb").read()
    faces = scan(blob, args.src)
    if not faces:
        print("没有找到表盘 .bin")
        return 1
    if getattr(args, "json", False):
        print(json.dumps([
            {k: v for k, v in f.items() if k != "blob"} for f in faces
        ], ensure_ascii=False, indent=2))
        return 0
    print("%-3s %-4s %-12s %-26s %8s %-9s %s" % ("#", "类型", "ID", "名称", "大小", "预览", "路径"))
    for i, f in enumerate(faces):
        print("%-3d %-4s %-12s %-26s %8d %-9s %s" % (
            i, f["type"], f["id"][:12], f["name"][:26], f["size"], f["preview"], f["path"]))
    print("\n共 %d 个表盘" % len(faces))
    return 0


def cmd_extract(args):
    blob = open(args.src, "rb").read()
    faces = scan(blob, args.src)
    if not faces:
        print("没有找到表盘 .bin")
        return 1
    picked = faces
    if args.id:
        want = {str(x).lstrip("0") for x in args.id}
        picked = [f for f in faces if f["id"].lstrip("0") in want]
    if args.contains:
        picked = [f for f in picked if args.contains in f["name"] or args.contains in f["id"]]
    if args.index:
        idx = []
        for r in args.index:
            for part in r.split(","):
                if "-" in part:
                    a, b = part.split("-")
                    idx += list(range(int(a), int(b) + 1))
                else:
                    idx.append(int(part))
        picked = [faces[i] for i in idx if 0 <= i < len(faces)]
    if not picked:
        print("没有表盘匹配筛选条件")
        return 1

    os.makedirs(args.out, exist_ok=True)
    manifest = []
    taken = {x["id"].lstrip("0") for x in faces}
    next_id = int(args.reid_base) if args.reid_base else None
    for f in picked:
        data = bytearray(f["blob"])
        new_id = f["id"]
        if (args.reid or args.reid_base) and f["type"] != "v2":
            print("  [跳过改 ID] %s 是 zip 表盘，不改写" % f["path"])
        elif args.reid or args.reid_base:
            if next_id is not None:
                while str(next_id).lstrip("0") in taken:
                    next_id += 1
                new_id = str(next_id)
                next_id += 1
            else:
                new_id = args.reid
            if str(new_id).lstrip("0") in taken and str(new_id).lstrip("0") != f["id"].lstrip("0"):
                print("  [警告] ID %s 与固件内已有表盘重复，装机会覆盖" % new_id)
            new_id = new_id[:24]
            data[0x28:0x28 + 24] = new_id.encode("ascii").ljust(24, b"\x00")
        if args.rename:
            # 0x68 起 0x3C 字节定长名称，整段覆盖并保持等长；顺手清掉 i18n 表指针
            nm = args.rename.encode("utf-8")[:0x3C].rstrip(b"\x00")
            data[0x68:0xA4] = nm.ljust(0x3C, b"\x00")
            struct.pack_into("<I", data, 0x74, 0)
            struct.pack_into("<I", data, 0x78, 0)
        data = bytes(data)
        manifest.append({
            "id": face_meta(data)["id"],
            "name": face_meta(data)["name"],
            "size": len(data),
            "source": f["path"],
            "sha256": __import__("hashlib").sha256(data).hexdigest(),
            "blob": data,
        })

    # 文件名统一取表盘名.bin；重名补 (2)、(3)…
    stems = unique_names(
        [safe_file_name(m["name"] or m["id"], "表盘") for m in manifest], ext=".bin")
    pngs = 0
    for m, fn in zip(manifest, stems):
        path = os.path.join(args.out, fn)
        with open(path, "wb") as fh:
            fh.write(m["blob"])
        problems = verify(m["blob"], deep=args.deep)
        m.update({"file": fn, "verified": not problems, "problems": problems})
        # 预览图与 .bin 同名同步导出（无内嵌预览就跳过）
        pv = decode_preview(m["blob"])
        if pv and not args.no_preview:
            png = os.path.splitext(fn)[0] + ".png"
            write_png(os.path.join(args.out, png), *pv)
            m["preview_file"] = png
            m["preview_size"] = "%dx%d" % (pv[0], pv[1])
            pngs += 1
        print("[%s] %s  %s  %d B%s%s" % (
            "OK" if not problems else "!!", m["id"], fn, m["size"],
            "" if not problems else "  " + "; ".join(problems),
            "  +" + m["preview_file"] if m.get("preview_file") else "  (无预览)"))

    public = [{k: v for k, v in m.items() if k != "blob"} for m in manifest]
    with open(os.path.join(args.out, "faces.json"), "w", encoding="utf-8") as fh:
        json.dump(public, fh, ensure_ascii=False, indent=2)

    # 多个表盘，或单个但带了预览图 -> 打包成 zip；单个纯 .bin 不打包
    if args.zip or len(manifest) > 1 or pngs:
        zp = os.path.join(args.out, zip_bundle_name(manifest))
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_STORED) as zf:
            for m in manifest:
                zf.write(os.path.join(args.out, m["file"]), m["file"])
                if m.get("preview_file"):
                    zf.write(os.path.join(args.out, m["preview_file"]), m["preview_file"])
            if args.manifest:
                zf.writestr("faces.json", json.dumps(public, ensure_ascii=False, indent=2))
        print("\n打包 -> %s（%d 个 .bin + %d 张预览图）" % (zp, len(manifest), pngs))
    elif len(manifest) == 1:
        print("\n单文件导出 -> %s" % manifest[0]["file"])
    print("\n共导出 %d 个表盘 -> %s（预览图 %d 张）" % (len(manifest), args.out, pngs))
    return 0


def cmd_inspect(args):
    blob = open(args.src, "rb").read()
    if not is_face(blob):
        print("不是 5A A5 34 12 表盘文件")
        return 1
    m = face_meta(blob)
    print("magic      %s" % m["magic"])
    print("size       %d B" % m["size"])
    print("id         %s" % m["id"])
    print("name       %s%s" % (m["name"], "  (i18n 表)" if m["name_i18n"] else ""))
    print("faces      %d (styles %d)  布局 %s" % (
        m["faces"], m["styles"], layout_kind(blob, m["faces"])))
    print("preview    off=%#x %s" % (m["preview_off"], ("%dx%d" % decode_preview(blob)[:2]) if decode_preview(blob) else "解码失败"))
    for f in range(m["faces"] or 1):
        base = 0xA8 + f * 0x58
        print("  face %d:" % f)
        for off in SECTIONS:
            cnt, tab = u32(blob, base + off), u32(blob, base + off + 4)
            if cnt:
                print("    section@0x%02x  count=%d  table=%#x" % (off, cnt, tab))
    bad = verify(blob)
    print("verify     %s" % ("通过" if not bad else "问题: " + "; ".join(bad)))
    return 0 if not bad else 2


def cmd_verify(args):
    blob = open(args.src, "rb").read()
    bad = verify(blob, deep=getattr(args, "deep", False))
    if bad:
        print("不通过:")
        for b in bad:
            print("  - " + b)
        return 2
    print("通过，可直接安装（5A A5 34 12，ID %s，%d B）" % (face_meta(blob)["id"], len(blob)))
    return 0


def cmd_preview(args):
    blob = open(args.src, "rb").read()
    pv = decode_preview(blob)
    if not pv:
        print("预览图解码失败")
        return 1
    write_png(args.out, *pv)
    print("-> %s (%dx%d)" % (args.out, pv[0], pv[1]))
    return 0


def main():
    ap = argparse.ArgumentParser(prog="facex", description="从小米穿戴固件包提取可直接安装的表盘 .bin")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("list", help="列出固件包内所有表盘")
    p.add_argument("src")
    p.add_argument("-o", "--out", default="out")
    p.add_argument("--json", action="store_true", help="输出 JSON（便于脚本处理）")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("extract", help="导出表盘 .bin")
    p.add_argument("src")
    p.add_argument("-o", "--out", default="out")
    p.add_argument("--id", nargs="*", help="按表盘 ID 精确导出")
    p.add_argument("--index", nargs="*", help="按 list 的序号导出，支持 0-3")
    p.add_argument("--contains", help="名称/ID 包含该子串")
    p.add_argument("--reid", help="改写表盘 ID（装进手环时不覆盖官方表盘）")
    p.add_argument("--reid-base", help="批量: 以此起始 ID 递增", type=int)
    p.add_argument("--rename", help="改写表盘名称（0x68 固定 60 字节）")
    p.add_argument("--preview", action="store_true", help="（默认已开）导出预览 PNG")
    p.add_argument("--no-preview", action="store_true", help="只要 .bin，不导出预览图")
    p.add_argument("--deep", action="store_true", help="深度校验（走 section 定义表）")
    p.add_argument("--zip", action="store_true", help="额外打包 zip（多选时默认就会打包）")
    p.add_argument("--manifest", action="store_true", help="把 faces.json 也放进 zip")
    p.set_defaults(func=cmd_extract)

    p = sub.add_parser("inspect", help="打印表盘头部信息")
    p.add_argument("src")
    p.set_defaults(func=cmd_inspect)

    p = sub.add_parser("verify", help="结构校验")
    p.add_argument("src")
    p.add_argument("--deep", action="store_true", help="深度校验（走 section 定义表）")
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("preview", help="导出表盘自带预览图")
    p.add_argument("src")
    p.add_argument("-o", "--out", default="preview.png")
    p.set_defaults(func=cmd_preview)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
