#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""facex 回归测试：合成 fixture + 真固件（有则跑）。"""
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import facex  # noqa: E402


def build_romfs(tree):
    """构造最小 vela romfs 镜像。"""
    out = bytearray(0x20)
    out.extend(b'\x00' * 16)

    def align(n):
        return (n + 15) // 16 * 16

    def emit_file(name, payload):
        off = len(out)
        out.extend(b'\x00' * 16)
        out.extend(name.encode() + b'\x00')
        out.extend(b'\x00' * (align(len(out)) - len(out)))
        out.extend(payload)
        out.extend(b'\x00' * (align(len(out)) - len(out)))
        hdr = bytearray(16)
        struct.pack_into('>I', hdr, 0, 2)
        struct.pack_into('>I', hdr, 8, len(payload))
        out[off:off + 16] = hdr
        return off

    def emit_dir(name, node):
        off = len(out)
        out.extend(b'\x00' * 16)
        out.extend(name.encode() + b'\x00')
        out.extend(b'\x00' * (align(len(out)) - len(out)))
        kids = [emit_dir(k, v) if isinstance(v, dict) else emit_file(k, v) for k, v in node.items()]
        for i, c in enumerate(kids):
            nxt = kids[i + 1] if i + 1 < len(kids) else 0
            struct.pack_into('>I', out, c, (nxt & ~0xF) | (struct.unpack_from('>I', out, c)[0] & 0xF))
        hdr = bytearray(16)
        struct.pack_into('>I', hdr, 0, 9)
        struct.pack_into('>I', hdr, 4, kids[0] if kids else 0)
        out[off:off + 16] = hdr
        return off

    kids = [emit_dir(k, v) if isinstance(v, dict) else emit_file(k, v) for k, v in tree.items()]
    for i, c in enumerate(kids):
        nxt = kids[i + 1] if i + 1 < len(kids) else 0
        struct.pack_into('>I', out, c, (nxt & ~0xF) | (struct.unpack_from('>I', out, c)[0] & 0xF))
    hdr = bytearray(16)
    struct.pack_into('>I', hdr, 0, 9)
    struct.pack_into('>I', hdr, 4, kids[0] if kids else 0)
    out[0x20:0x30] = hdr
    return bytes(out)


def rle(raw, unit=4):
    out = bytearray(b'\xe0\x21\xa5\x5a')
    out += struct.pack('<I', (len(raw) << 4) | unit)
    i, n = 0, len(raw)
    while i < n:
        best = 1
        while best < 127 and i + (best + 1) * unit <= n and raw[i:i + unit] == raw[i + best * unit:i + (best + 1) * unit]:
            best += 1
        if best >= 3:
            out.append(best)
            out += raw[i:i + unit]
            i += best * unit
        else:
            lit = min((n - i) // unit, 4) or 1
            out.append(0x80 | lit)
            out += raw[i:i + lit * unit]
            i += lit * unit
    return bytes(out)


def make_face(fid, name, w=36, h=88, compress=True, i18n=None):
    raw = bytearray()
    for y in range(h):
        for x in range(w):
            raw += bytes(((x * 7) & 0xFF, (y * 5) & 0xFF, (x + y) & 0xFF, 0xFF))
    raw = bytes(raw)
    payload = rle(raw) if compress else raw
    flags = 4 if compress else 0
    blk = bytes([0x00, flags, 0, 0]) + struct.pack('<HHI', w, h, len(payload)) + payload
    tab_off = 0xA8 + 0x58
    data_off = tab_off + 16
    pdata = b'\x11' * 24
    preview_off = data_off + len(pdata)
    blob = bytearray(b'\x5a\xa5\x34\x12' + b'\x00' * 0x0C + struct.pack('<I', 0x800) + b'\x00' * 8)
    blob += struct.pack('<HH', 1, 0)
    blob += struct.pack('<I', preview_off) + b'\x00' * 4
    blob += fid.encode().ljust(24, b'\x00')[:24]
    blob += b'\x00' * (0x68 - len(blob))
    if i18n:
        blob += b'\xff\xff\xff\xff'
        blob += b'\x00' * (0x74 - len(blob))
        table_off = 0
        blob += struct.pack('<I', table_off)  # 占位，后面回填
        blob += struct.pack('<I', 0)
        blob += b'\x00' * (0xA8 - len(blob))
    else:
        blob += name.encode().ljust(0x3C, b'\x00')[:0x3C]
        blob += b'\x00' * (0xA8 - len(blob))
    face = bytearray(0x58)
    struct.pack_into('<I', face, 0x04, preview_off)
    struct.pack_into('<I', face, 0x08, 1)
    struct.pack_into('<I', face, 0x0C, tab_off)
    blob += face
    ent = bytearray(16)
    struct.pack_into('<I', ent, 8, data_off)
    struct.pack_into('<I', ent, 12, len(pdata))
    blob += ent + pdata + blk
    if i18n:
        table_off = len(blob)
        bits = 0
        strings = []
        for loc_bit, txt in i18n:
            bits |= 1 << loc_bit
            strings.append(txt.encode())
        tbl = struct.pack('<Q', bits)
        for s in strings:
            tbl += struct.pack('<I', len(s))
        for s in strings:
            tbl += s
        blob += tbl
        struct.pack_into('<I', blob, 0x74, table_off)
        struct.pack_into('<I', blob, 0x78, len(tbl))
    return bytes(blob), raw


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    return cond


def main():
    ok = True
    f1, raw1 = make_face('365001234', 'Sunrise')
    f2, raw2 = make_face('365001235', 'Classic', compress=False)
    f3, _ = make_face('365001236', '', i18n=[(0, 'English'), (1, '中文名')])
    rom = build_romfs({'watchface': {'a': {'resource.bin': f1}, 'b': {'resource.bin': f2}, 'c': {'resource.bin': f3}}, 'fonts': {'x.bin': b'\x00' * 8}})

    print('== romfs 遍历')
    paths = [p for p, h in facex.romfs_walk(rom)]
    ok &= check('/watchface/a/resource.bin' in paths, '找到 a 表盘')
    ok &= check('/watchface/c/resource.bin' in paths, '找到 c 表盘')

    print('== 扫描')
    faces = facex.scan(rom, 'mem')
    ok &= check(len(faces) == 3, '识别 3 个表盘（实际 %d）' % len(faces))
    ok &= check(faces[0]['type'] == 'v2', '类型 v2')
    by_id = {f['id']: f for f in faces}
    ok &= check(by_id['365001236']['name'] == '中文名', 'i18n 名称取 zh_CN（实际 %r）' % by_id['365001236']['name'])

    print('== 预览解码')
    for f, raw in ((f1, raw1), (f2, raw2)):
        pv = facex.decode_preview(f)
        ok &= check(pv is not None and pv[2] == raw, '预览 RGB 与原图一致 (%s)' % facex.face_meta(f)['name'])

    print('== 校验')
    for f in (f1, f2, f3):
        bad = facex.verify(f, deep=True)
        ok &= check(not bad, 'verify 通过 %s' % facex.face_meta(f)['id'])
    broken = bytearray(f1)
    broken[0] = 0
    ok &= check(bool(facex.verify(bytes(broken))), '坏 magic 被拒')
    truncated = f1[:200]
    ok &= check(bool(facex.verify(truncated)), '截断文件被拒')

    print('== 改写 ID / 名称')
    patched = bytearray(f1)
    patched[0x28:0x40] = b'900000001'.ljust(24, b'\x00')
    meta = facex.face_meta(bytes(patched))
    ok &= check(meta['id'] == '900000001', 'ID 改写生效')
    diff = [i for i in range(len(f1)) if f1[i] != patched[i]]
    ok &= check(all(0x28 <= i < 0x40 for i in diff), '只动了 ID 区间')

    print('== 端到端 CLI')
    with tempfile.TemporaryDirectory() as td:
        fw = os.path.join(td, 'fw.bin')
        open(fw, 'wb').write(rom)
        out = os.path.join(td, 'out')
        r = subprocess.run([sys.executable, os.path.join(HERE, 'facex.py'), 'extract', fw, '-o', out, '--preview', '--zip'],
                           capture_output=True, text=True)
        ok &= check(r.returncode == 0, 'extract 退出码 0')
        bins = [n for n in os.listdir(out) if n.endswith('.bin')]
        ok &= check(len(bins) == 3, '导出 3 个 .bin')
        ok &= check(all(open(os.path.join(out, n), 'rb').read() in (f1, f2, f3) for n in bins), '导出字节与源完全一致')
        ok &= check(os.path.exists(os.path.join(out, 'faces.json')), '生成 faces.json')
        zips = [n for n in os.listdir(out) if n.endswith('.zip')]
        ok &= check(len(zips) == 1 and zips[0].startswith('表盘包_'), '生成 表盘包_*.zip')
        import zipfile as _zf
        with _zf.ZipFile(os.path.join(out, zips[0])) as z:
            inner = sorted(i.filename for i in z.infolist())
            want = sorted([n for n in bins] + [n[:-4] + '.png' for n in bins])
            ok &= check(inner == want, 'zip 内含全部 .bin + 预览图（实际 %s）' % inner)
            ok &= check(all(z.read(n) in (f1, f2, f3) for n in inner if n.endswith('.bin')),
                        'zip 内 .bin 字节与源一致')
            ok &= check(all(z.read(n)[:8] == b'\x89PNG\r\n\x1a\n' for n in inner if n.endswith('.png')),
                        'zip 内 .png 是合法 PNG')
        ok &= check(sorted(bins) == ['Classic.bin', 'Sunrise.bin', '中文名.bin'],
                    '文件名为 表盘名.bin（实际 %s）' % sorted(bins))

    print('== 裸镜像抠表盘（手环 8 的 yaffs2 包）')
    raw = b'\x00' * 0x1000 + f1 + b'\x00' * 0x100 + f2 + b'\x00' * 0x100
    carved = facex.carve_faces(raw, 'mem')
    ok &= check(len(carved) == 2, '抠出 2 个表盘（实际 %d）' % len(carved))
    ok &= check(bool(carved) and carved[0]['blob'] == f1, '第 1 个字节一致')

    print('\n' + ('全部通过' if ok else '有失败项'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
