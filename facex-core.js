// facex-core: 小米穿戴固件 -> 表盘 .bin 的纯前端实现（无依赖）
// 供 facex-web.html 使用；同一份代码可在 Node 里直测。

// ------------------------------------------------------------------ PNG ---
/** 最简 PNG 编码器（RGBA，deflate 用 stored 块，无需压缩库）。 */
export function encodePng(w, h, rgba) {
  const raw = new Uint8Array(h * (w * 4 + 1));
  for (let y = 0; y < h; y++) {
    raw[y * (w * 4 + 1)] = 0; // filter: none
    raw.set(rgba.subarray(y * w * 4, (y + 1) * w * 4), y * (w * 4 + 1) + 1);
  }
  const idat = zlibStore(raw);

  const chunk = (type, data) => {
    const out = new Uint8Array(12 + data.length);
    const v = new DataView(out.buffer);
    v.setUint32(0, data.length);
    out[4] = type.charCodeAt(0); out[5] = type.charCodeAt(1);
    out[6] = type.charCodeAt(2); out[7] = type.charCodeAt(3);
    out.set(data, 8);
    v.setUint32(8 + data.length, crc32(out.subarray(4, 8 + data.length)));
    return out;
  };

  const ihdr = new Uint8Array(13);
  const hv = new DataView(ihdr.buffer);
  hv.setUint32(0, w); hv.setUint32(4, h);
  ihdr[8] = 8; ihdr[9] = 6; // bit depth 8, colour type RGBA
  const sig = new Uint8Array([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
  const parts = [sig, chunk('IHDR', ihdr), chunk('IDAT', idat), chunk('IEND', new Uint8Array(0))];
  const total = parts.reduce((n, p) => n + p.length, 0);
  const out = new Uint8Array(total);
  let p = 0;
  for (const part of parts) { out.set(part, p); p += part.length; }
  return out;
}

function adler32(bytes) {
  let a = 1, b = 0;
  for (let i = 0; i < bytes.length; i++) {
    a = (a + bytes[i]) % 65521;
    b = (b + a) % 65521;
  }
  return ((b << 16) | a) >>> 0;
}

/** zlib 容器 + stored deflate 块（不压缩，速度最快，PNG 仍完全合法）。 */
function zlibStore(data) {
  const MAX = 65535;
  const blocks = Math.max(1, Math.ceil(data.length / MAX));
  const out = new Uint8Array(2 + blocks * 5 + data.length + 4);
  out[0] = 0x78; out[1] = 0x01;
  let p = 2;
  for (let i = 0; i < blocks; i++) {
    const start = i * MAX;
    const len = Math.min(MAX, data.length - start);
    out[p++] = i === blocks - 1 ? 1 : 0;
    out[p++] = len & 0xff; out[p++] = (len >> 8) & 0xff;
    out[p++] = ~len & 0xff; out[p++] = (~len >> 8) & 0xff;
    out.set(data.subarray(start, start + len), p);
    p += len;
  }
  const ad = adler32(data);
  out[p++] = (ad >>> 24) & 0xff; out[p++] = (ad >>> 16) & 0xff;
  out[p++] = (ad >>> 8) & 0xff; out[p++] = ad & 0xff;
  return out.subarray(0, p);
}

/** 把表盘自带预览图编码成 PNG；没有预览就返回 null。 */
export function previewPng(face) {
  if (!face || !face.preview) return null;
  return encodePng(face.preview.w, face.preview.h, face.preview.rgba);
}

// ------------------------------------------------------------------ zip ---
const CRC_TABLE = (() => {
  const t = new Uint32Array(256);
  for (let i = 0; i < 256; i++) {
    let c = i;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    t[i] = c >>> 0;
  }
  return t;
})();

export function crc32(bytes) {
  let c = 0xffffffff;
  for (let i = 0; i < bytes.length; i++) c = CRC_TABLE[(c ^ bytes[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

/** 打包成 zip（store，不压缩——表盘本来就是二进制资源，压了反而慢）。文件名按 UTF-8 标记。 */
export function makeZip(entries) {
  const enc = new TextEncoder();
  const parts = [];
  const central = [];
  let offset = 0;
  for (const e of entries) {
    const name = enc.encode(e.name);
    const data = e.data;
    const crc = crc32(data);
    const lh = new Uint8Array(30 + name.length);
    const lv = new DataView(lh.buffer);
    lv.setUint32(0, 0x04034b50, true);
    lv.setUint16(4, 20, true);
    lv.setUint16(6, 0x0800, true);
    lv.setUint16(8, 0, true);
    lv.setUint16(10, 0, true);
    lv.setUint16(12, 0x21, true);
    lv.setUint32(14, crc, true);
    lv.setUint32(18, data.length, true);
    lv.setUint32(22, data.length, true);
    lv.setUint16(26, name.length, true);
    lv.setUint16(28, 0, true);
    lh.set(name, 30);
    parts.push(lh, data);

    const ch = new Uint8Array(46 + name.length);
    const cv = new DataView(ch.buffer);
    cv.setUint32(0, 0x02014b50, true);
    cv.setUint16(4, 20, true);
    cv.setUint16(6, 20, true);
    cv.setUint16(8, 0x0800, true);
    cv.setUint16(10, 0, true);
    cv.setUint16(12, 0, true);
    cv.setUint16(14, 0x21, true);
    cv.setUint32(16, crc, true);
    cv.setUint32(20, data.length, true);
    cv.setUint32(24, data.length, true);
    cv.setUint16(28, name.length, true);
    cv.setUint32(42, offset, true);
    ch.set(name, 46);
    central.push(ch);

    offset += lh.length + data.length;
  }
  const cdSize = central.reduce((n, c) => n + c.length, 0);
  const end = new Uint8Array(22);
  const ev = new DataView(end.buffer);
  ev.setUint32(0, 0x06054b50, true);
  ev.setUint16(8, entries.length, true);
  ev.setUint16(10, entries.length, true);
  ev.setUint32(12, cdSize, true);
  ev.setUint32(16, offset, true);
  const size = offset + cdSize + end.length;
  const out = new Uint8Array(size);
  let p = 0;
  for (const part of parts) { out.set(part, p); p += part.length; }
  for (const c of central) { out.set(c, p); p += c.length; }
  out.set(end, p);
  return out;
}

/** 文件系统安全的名称：只去掉真正非法的字符，中文原样保留。 */
export function safeFileName(s, fallback = '表盘') {
  const cleaned = String(s || '')
    .replace(/[\\/:*?"<>|\u0000-\u001f]/g, '_')
    .replace(/\s+/g, ' ')
    .trim()
    .replace(/[.\s]+$/, '');
  const cut = [...cleaned].slice(0, 60).join('');
  return cut || fallback;
}

/** 重名时补 (2)、(3)… 保证 zip 里不互相覆盖。 */
export function uniqueNames(names) {
  const seen = new Map();
  return names.map((n) => {
    const k = n.toLowerCase();
    const hit = seen.get(k) || 0;
    seen.set(k, hit + 1);
    if (!hit) return n;
    const dot = n.lastIndexOf('.');
    const stem = dot > 0 ? n.slice(0, dot) : n;
    const ext = dot > 0 ? n.slice(dot) : '';
    return stem + ' (' + (hit + 1) + ')' + ext;
  });
}

const FACE_MAGIC = [0x5a, 0xa5, 0x34, 0x12];
const RLE_MAGIC = [0xe0, 0x21, 0xa5, 0x5a];
const LOCALES = ['en_US','zh_CN','zh_TW','ja_JP','es_ES','fr_FR','de_DE','ru_RU','pt_BR','pt_PT','it_IT','ko_KR','tr_TR','nl_NL','th_TH','sv_SE','da_DK','vi_VN','nb_NO','pl_PL','fi_FI','in_ID','el_GR','ro_RO','cs_CZ','uk_UA','hu_HU','sk_SK','ar_EG','iw_IL','zh_HK'];

const dv = (b) => new DataView(b.buffer, b.byteOffset, b.byteLength);
const u8 = (b, o) => b[o];
const u16le = (b, o) => dv(b).getUint16(o, true);
const u32le = (b, o) => dv(b).getUint32(o, true);
const u32be = (b, o) => dv(b).getUint32(o, false);

function cstr(b, off, max) {
  let end = off;
  const lim = Math.min(off + max, b.length);
  while (end < lim && b[end] !== 0) end++;
  return new TextDecoder('utf-8').decode(b.subarray(off, end));
}

// ---------------------------------------------------------------- ZIP ---
/** 纯 JS 的 raw-deflate 解码，作为 DecompressionStream 缺失时的兜底（老 WebView）。 */
function inflateRawFallback(src) {
  let bitPos = 0;
  const bit = () => {
    const v = (src[bitPos >> 3] >> (bitPos & 7)) & 1;
    bitPos++;
    return v;
  };
  const bits = (n) => {
    let v = 0;
    for (let i = 0; i < n; i++) v |= bit() << i;
    return v;
  };
  const out = [];
  const build = (lengths) => {
    const maxLen = Math.max(...lengths);
    const counts = new Uint16Array(maxLen + 1);
    for (const l of lengths) if (l) counts[l]++;
    const offs = new Uint16Array(maxLen + 1);
    for (let i = 1; i < maxLen; i++) offs[i + 1] = offs[i] + counts[i];
    const sym = new Uint16Array(lengths.length);
    for (let s = 0; s < lengths.length; s++) if (lengths[s]) sym[offs[lengths[s]]++] = s;
    return { counts, sym, maxLen };
  };
  const decode = (t) => {
    let code = 0, first = 0, index = 0;
    for (let len = 1; len <= t.maxLen; len++) {
      code |= bit();
      const count = t.counts[len];
      if (code - first < count) return t.sym[index + (code - first)];
      index += count;
      first = (first + count) << 1;
      code <<= 1;
    }
    throw new Error('inflate: 霍夫曼码非法');
  };
  const LBASE = [3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258];
  const LEXT = [0,0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,0];
  const DBASE = [1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577];
  const DEXT = [0,0,0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7,8,8,9,9,10,10,11,11,12,12,13,13];
  let fixedLit = null, fixedDist = null;
  let last = 0;
  while (!last) {
    last = bit();
    const type = bits(2);
    if (type === 0) {
      bitPos = (bitPos + 7) & ~7;
      const len = src[bitPos >> 3] | (src[(bitPos >> 3) + 1] << 8);
      bitPos += 32;
      const start = bitPos >> 3;
      for (let i = 0; i < len; i++) out.push(src[start + i]);
      bitPos = (start + len) * 8;
      continue;
    }
    let lit, dist;
    if (type === 1) {
      if (!fixedLit) {
        const l = new Array(288);
        for (let i = 0; i < 144; i++) l[i] = 8;
        for (let i = 144; i < 256; i++) l[i] = 9;
        for (let i = 256; i < 280; i++) l[i] = 7;
        for (let i = 280; i < 288; i++) l[i] = 8;
        fixedLit = build(l);
        fixedDist = build(new Array(30).fill(5));
      }
      lit = fixedLit; dist = fixedDist;
    } else if (type === 2) {
      const hlit = bits(5) + 257, hdist = bits(5) + 1, hclen = bits(4) + 4;
      const order = [16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15];
      const clen = new Array(19).fill(0);
      for (let i = 0; i < hclen; i++) clen[order[i]] = bits(3);
      const ct = build(clen);
      const lengths = [];
      while (lengths.length < hlit + hdist) {
        const sym = decode(ct);
        if (sym < 16) lengths.push(sym);
        else if (sym === 16) { const prev = lengths[lengths.length - 1]; const n = 3 + bits(2); for (let i = 0; i < n; i++) lengths.push(prev); }
        else if (sym === 17) { const n = 3 + bits(3); for (let i = 0; i < n; i++) lengths.push(0); }
        else { const n = 11 + bits(7); for (let i = 0; i < n; i++) lengths.push(0); }
      }
      lit = build(lengths.slice(0, hlit));
      dist = build(lengths.slice(hlit));
    } else throw new Error('inflate: 块类型非法');
    for (;;) {
      const sym = decode(lit);
      if (sym < 256) { out.push(sym); continue; }
      if (sym === 256) break;
      const li = sym - 257;
      const len = LBASE[li] + bits(LEXT[li]);
      const di = decode(dist);
      const d = DBASE[di] + bits(DEXT[di]);
      for (let i = 0; i < len; i++) out.push(out[out.length - d]);
    }
  }
  return new Uint8Array(out);
}

async function inflateRaw(bytes) {
  if (typeof DecompressionStream === 'function') {
    try {
      const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate-raw'));
      return new Uint8Array(await new Response(stream).arrayBuffer());
    } catch (e) {
      // 落到下面的纯 JS 实现
    }
  }
  return inflateRawFallback(bytes);
}

/** 读 zip 的中央目录，返回 [{name, size, get()}]。支持 store / deflate。 */
export function readZip(buf) {
  const b = buf;
  let eocd = -1;
  const start = Math.max(0, b.length - 66000);
  for (let i = b.length - 22; i >= start; i--) {
    if (u32le(b, i) === 0x06054b50) { eocd = i; break; }
  }
  if (eocd < 0) throw new Error('不是 zip 文件');
  const count = u16le(b, eocd + 10);
  let p = u32le(b, eocd + 16);
  const out = [];
  for (let i = 0; i < count; i++) {
    if (u32le(b, p) !== 0x02014b50) break;
    const method = u16le(b, p + 10);
    const csize = u32le(b, p + 20);
    const usize = u32le(b, p + 24);
    const nlen = u16le(b, p + 28);
    const elen = u16le(b, p + 30);
    const clen = u16le(b, p + 32);
    const lho = u32le(b, p + 42);
    const name = new TextDecoder('utf-8').decode(b.subarray(p + 46, p + 46 + nlen));
    const dataStart = lho + 30 + u16le(b, lho + 26) + u16le(b, lho + 28);
    out.push({
      name, method, size: usize,
      async get() {
        const raw = b.subarray(dataStart, dataStart + csize);
        if (method === 0) return raw;
        if (method === 8) return inflateRaw(raw);
        throw new Error('不支持的压缩方式 ' + method);
      },
    });
    p += 46 + nlen + elen + clen;
  }
  return out;
}

// -------------------------------------------------------------- romfs ---
function romfsHeader(data, off) {
  if (off + 17 > data.length) throw new Error('romfs 越界');
  const nxt = u32be(data, off);
  const spec = u32be(data, off + 4);
  const size = u32be(data, off + 8);
  let end = off + 16;
  const lim = Math.min(off + 256, data.length);
  while (end < lim && data[end] !== 0) end++;
  return {
    off, next: nxt & ~0xf, flag: nxt & 0xf, spec, size,
    name: new TextDecoder('utf-8').decode(data.subarray(off + 16, end)),
    dataOff: (end + 1 + 15) & ~15,
  };
}

/** 遍历 vela romfs，产出 {path, size, data()} */
export function romfsWalk(data, onProgress) {
  const root = romfsHeader(data, 0x20);
  const out = [];
  const seen = new Set();
  const stack = [[root, '']];
  let guard = 0;
  while (stack.length && guard++ < 500000) {
    const [d, prefix] = stack.pop();
    let off = d.spec;
    while (off && !seen.has(off)) {
      seen.add(off);
      const h = romfsHeader(data, off);
      const path = prefix + '/' + h.name;
      if (h.flag === 9) stack.push([h, path]);
      else if (h.flag === 2 && h.dataOff + h.size <= data.length) {
        out.push({ path, size: h.size, off: h.dataOff });
      }
      off = h.next;
    }
    if (onProgress && (guard & 1023) === 0) onProgress(guard);
  }
  return out;
}

// --------------------------------------------------------------- 表盘 ---
const isFace = (b) => b.length >= 0xa8 + 0x58 && FACE_MAGIC.every((v, i) => b[i] === v);

export function faceMeta(b) {
  const m = {
    id: cstr(b, 0x28, 24),
    name: '', nameI18n: false, locales: [],
    previewOff: u32le(b, 0x20),
    faces: u16le(b, 0x1c),
    styles: u16le(b, 0x1e),
  };
  if (b[0x68] === 0xff && b[0x69] === 0xff && b[0x6a] === 0xff && b[0x6b] === 0xff) {
    m.nameI18n = true;
    const tab = u32le(b, 0x74), tsize = u32le(b, 0x78);
    if (tsize >= 8 && tab + tsize <= b.length) {
      const bits = new DataView(b.buffer, b.byteOffset + tab, 8).getBigUint64(0, true);
      let p = tab + 8;
      const lens = [];
      for (let i = 0; i < 64; i++) {
        if ((bits >> BigInt(i)) & 1n) { lens.push([i, u32le(b, p)]); p += 4; }
      }
      let off = p;
      for (const [i, len] of lens) {
        const txt = new TextDecoder('utf-8').decode(b.subarray(off, off + len));
        m.locales.push([LOCALES[i] || ('bit' + i), txt]);
        off += len;
      }
      const pick = m.locales.filter(([, v]) => v.trim());
      const zh = pick.find(([k]) => k === 'zh_CN');
      m.name = (zh && zh[1]) || (pick.length ? pick[0][1] : '');
    }
    if (!m.name) m.name = '(i18n)';
  } else {
    m.name = cstr(b, 0x68, 0x3c);
  }
  return m;
}

/** 预览图: 返回 {w,h,rgba} */
export function decodePreview(b) {
  const off = u32le(b, 0x20);
  if (!off || off + 12 > b.length) return null;
  const sign = b[off], flags = b[off + 1];
  const w = u16le(b, off + 4), h = u16le(b, off + 6);
  const len = u32le(b, off + 8);
  const payload = b.subarray(off + 12, off + 12 + len);
  if (payload.length < len || !w || !h) return null;
  let raw;
  const isRle = (flags & 4) && payload.length >= 8 && RLE_MAGIC.every((v, i) => payload[i] === v);
  if (isRle) {
    const word = u32le(payload, 4);
    const rawLen = word >>> 4, unit = word & 0xf;
    if (![1, 2, 4].includes(unit)) return null;
    const out = new Uint8Array(rawLen);
    let o = 0, p = 8;
    while (o < rawLen && p < payload.length) {
      const c = payload[p++];
      if (c & 0x80) { const n = (c & 0x7f) * unit; out.set(payload.subarray(p, p + n), o); o += n; p += n; }
      else { for (let k = 0; k < c; k++) { out.set(payload.subarray(p, p + unit), o); o += unit; } p += unit; }
    }
    raw = out;
  } else raw = payload;
  const n = w * h;
  const rgba = new Uint8ClampedArray(n * 4);
  if (sign === 0x00) {
    if (raw.length < n * 4) return null;
    for (let i = 0; i < n; i++) {
      rgba[i * 4] = raw[i * 4 + 2]; rgba[i * 4 + 1] = raw[i * 4 + 1];
      rgba[i * 4 + 2] = raw[i * 4]; rgba[i * 4 + 3] = raw[i * 4 + 3];
    }
  } else if (sign === 0x10) {
    if (raw.length < 1024 + n) return null;
    for (let i = 0; i < n; i++) {
      const k = raw[1024 + i] * 4;
      rgba[i * 4] = raw[k + 2]; rgba[i * 4 + 1] = raw[k + 1];
      rgba[i * 4 + 2] = raw[k]; rgba[i * 4 + 3] = k + 3 < raw.length ? raw[k + 3] : 255;
    }
  } else return null;
  return { w, h, rgba };
}

/** 手环装机前的自检项 */
export function verifyFace(b) {
  const bad = [];
  if (!isFace(b)) return ['不是 5A A5 34 12 表盘'];
  const m = faceMeta(b);
  if (!/^\d+$/.test(m.id)) bad.push('ID 非纯数字: ' + m.id);
  if (!m.name || m.name === '(i18n)') bad.push('name 为空');
  if (!decodePreview(b)) bad.push('预览图无法解码 (0x20=' + m.previewOff + ')');
  return bad;
}

// ------------------------------------------------------------ 提取入口 ---
const SECTS = [0x08, 0x18, 0x20, 0x28, 0x30, 0x40, 0x48, 0x50];

/** 从 5A A5 34 12 起点推算表盘占多少字节（老固件的裸 yaffs2 镜像这么抠）。 */
function estimateFaceSize(b, limit) {
  const n = u16le(b, 0x1c);
  let end = 0;
  const pv = u32le(b, 0x20);
  const strides = (n >= 1 && n <= 16) ? [0x58, 0xb0] : [0x58];
  let best = null;
  for (const stride of strides) {
    if (0xa8 + n * stride > limit) continue;
    end = 0xa8 + n * stride;
    if (pv > 0 && pv < limit && pv + 12 <= limit) end = Math.max(end, pv + 12 + u32le(b, pv + 8));
    let good = true;
    for (let f = 0; f < Math.max(n, 1) && good; f++) {
      const base = 0xa8 + f * stride;
      for (const off of SECTS) {
        if (base + off + 8 > limit) { good = false; break; }
        const cnt = u32le(b, base + off), tab = u32le(b, base + off + 4);
        if (!cnt) continue;
        if (cnt > 4096 || tab + cnt * 16 > limit) { good = false; break; }
        for (let i = 0; i < cnt; i++) {
          const e = tab + i * 16;
          const doff = u32le(b, e + 8), dlen = u32le(b, e + 12);
          if (dlen && doff + dlen <= limit) end = Math.max(end, doff + dlen);
        }
      }
    }
    if (good) best = best === null ? end : Math.max(best, end);
  }
  if (best === null) best = end;
  return best >= 0xa8 + 0x58 && best <= limit ? best : 0;
}

function findMagic(b, from) {
  for (let i = from; i + 4 <= b.length; i++) {
    if (b[i] === 0x5a && b[i + 1] === 0xa5 && b[i + 2] === 0x34 && b[i + 3] === 0x12) return i;
  }
  return -1;
}

function carveFaces(blob, log) {
  const out = [];
  let pos = findMagic(blob, 0);
  while (pos >= 0 && out.length < 256) {
    const next = findMagic(blob, pos + 4);
    const ceil = next > pos ? next - pos : 64 * 1024 * 1024;
    let size = estimateFaceSize(blob.subarray(pos), Math.min(blob.length - pos, 64 * 1024 * 1024));
    if (size && ceil > 0xa8 && size > ceil) size = Math.floor(ceil / 16) * 16;
    if (size) {
      const data = blob.subarray(pos, pos + size);
      if (isFace(data) && !verifyFace(data).length) {
        const meta = faceMeta(data);
        if (meta.id || meta.name) {
          out.push({
            path: 'carve@0x' + pos.toString(16), size, meta,
            preview: decodePreview(data), blob: data, problems: [],
          });
          pos += size;
          if (log && out.length % 4 === 0) log('carve 已识别 ' + out.length + ' 个…');
          continue;
        }
      }
    }
    pos = findMagic(blob, pos + 4);
  }
  return out;
}

export async function scanFirmware(buf, onProgress) {
  const log = onProgress || (() => {});
  let rom = null;
  let isZip = buf[0] === 0x50 && buf[1] === 0x4b;
  if (isZip) {
    log('读取固件 zip…');
    const entries = readZip(buf);
    const hit = entries.find((e) => /vela_resource\.bin$/.test(e.name));
    if (!hit) throw new Error('固件包里没有 vela_resource.bin');
    log('解压 ' + hit.name + ' (' + (hit.size / 1048576).toFixed(1) + ' MB)…');
    rom = await hit.get();
  } else rom = buf;
  log('遍历 romfs…');
  const entries = romfsWalk(rom, (n) => log('romfs 已扫 ' + n + ' 项…'));
  log('romfs 共 ' + entries.length + ' 项，筛表盘…');
  const faces = [];
  for (const e of entries) {
    if (!e.path.startsWith('/watchface/') || !e.path.endsWith('.bin')) continue;
    const blob = rom.subarray(e.off, e.off + e.size);
    if (!isFace(blob)) {
      if (blob[0] === 0x50 && blob[1] === 0x4b) {
        // Zepp OS 项目包：表盘本体就是个 zip，读 app.json 取 ID 与名称
        let info = { id: '', name: '' };
        try {
          const inner = readZip(blob);
          for (const ie of inner) {
            if (!/(^|\/)(app|manifest)\.json$/.test(ie.name)) continue;
            const j = JSON.parse(new TextDecoder('utf-8').decode(await ie.get()));
            info.id = String(j.appId || j.package || j.id || info.id);
            info.name = String(j.name || j.appName || info.name);
            if (info.id || info.name) break;
          }
        } catch (err) {
          info.name = '';
        }
        faces.push({
          path: e.path, size: e.size, kind: 'zip', preview: null, blob, problems: [],
          meta: { id: info.id, name: info.name, faces: 0, styles: 0 },
        });
      }
      continue;
    }
    const meta = faceMeta(blob);
    const pv = decodePreview(blob);
    faces.push({ path: e.path, size: e.size, meta, preview: pv, blob, problems: verifyFace(blob) });
  }
  if (!faces.length && !isZip) {
    log('没有 vela romfs，按 magic 抠裸镜像…');
    const carved = carveFaces(rom, log);
    log('carve 完成，共 ' + carved.length + ' 个');
    faces.push(...carved);
  }
  return faces;
}

export function patchId(blob, id) {
  const out = new Uint8Array(blob);
  const enc = new TextEncoder().encode(String(id).slice(0, 24));
  out.fill(0, 0x28, 0x28 + 24);
  out.set(enc.subarray(0, 24), 0x28);
  return out;
}

export function patchName(blob, name) {
  const out = new Uint8Array(blob);
  const enc = new TextEncoder().encode(name);
  out.fill(0, 0x68, 0xa4);
  out.set(enc.subarray(0, 0x3c), 0x68);
  // 名称改为定长后，清掉 i18n 表指针
  new DataView(out.buffer).setUint32(0x74, 0, true);
  new DataView(out.buffer).setUint32(0x78, 0, true);
  return out;
}
