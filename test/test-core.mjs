// facex-core 的纯 JS 自测：不依赖浏览器，node 直接跑。
import { makeZip, crc32, safeFileName, uniqueNames, readZip, encodePng } from '../facex-core.js';

let fails = 0;
const check = (cond, msg) => {
  console.log((cond ? '  ok   ' : '  FAIL ') + msg);
  if (!cond) fails++;
};

// --- 名称处理 ---
check(safeFileName('a/b:c*?') === 'a_b_c__', 'safeFileName 换掉非法字符');
check(safeFileName('   ') === '表盘', 'safeFileName 空串退回默认');
check(safeFileName('中文名') === '中文名', 'safeFileName 保留中文');
const uq = uniqueNames(['a.bin', 'a.bin', 'a.bin']);
check(JSON.stringify(uq) === JSON.stringify(['a.bin', 'a (2).bin', 'a (3).bin']), 'uniqueNames 补后缀');

// --- CRC32 ---
check(crc32(new TextEncoder().encode('123456789')) === 0xcbf43926, 'crc32 标准向量');

// --- zip 往返 ---
const payload = new Uint8Array(1000);
for (let i = 0; i < payload.length; i++) payload[i] = i & 0xff;
const zip = makeZip([
  { name: '光隙.bin', data: payload },
  { name: '光隙.png', data: payload.slice(0, 100) },
]);
const entries = readZip(zip);
check(entries.length === 2, 'zip 可被自己读回，条目数 2');
check(entries[0].name === '光隙.bin', 'zip 中文名 UTF-8 往返');
const back = await entries[0].get();
check(back.length === payload.length && back.every((v, i) => v === payload[i]), 'zip 数据往返一致');

// --- PNG ---
const rgba = new Uint8Array(4 * 4 * 4).fill(0x40);
const png = encodePng(4, 4, rgba);
const sig = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a];
check(sig.every((b, i) => png[i] === b), 'PNG 签名正确');
const dv = new DataView(png.buffer, png.byteOffset, png.byteLength);
check(dv.getUint32(16) === 4 && dv.getUint32(20) === 4, 'PNG 宽高正确');

console.log('');
console.log(fails ? fails + ' 项失败' : '全部通过');
process.exit(fails ? 1 : 0);
