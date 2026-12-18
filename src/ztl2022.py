# -*- coding: utf-8 -*-
"""ZTL 2025+ (format 1009) -> ZBrush 2022 (format 1008) converter.

Reverse-engineered from paired files saved by ZBrush 2025.0.1 and 2022.0.5, and checked
against a survey of ~200 real 2025 files and ~50 real 2019-2024 files.

Chunk: tag u16 0x8003 | ver u16 | type u16 | size u32 (includes the 10-byte header).
Containers end with the marker 03 88 00 00.

Rules
  * file header 0x00..0x5C            -> 2022 template (format 1008, "2022.0.5")
  * top-level document chunks          -> 2022 template (document image / thumbnail)
  * mesh chunk, type 92 -> 84:
        drop payload[0:45]  (36-char GUID, NUL, 8 bytes)
        drop 8 bytes at payload offset 0x16C (after the first drop): u32 in {0,1}, u32 == 1
        after the mesh body comes a run of slots: a flag byte (0 = empty, 1 = chunks follow).
        2025 has 4 slots that 2022 lacks (3 between slots 14..34, 1 between 36..39), all of
        them empty except slot 21; rules are keyed by (attachment kind, slot):
            (13,4) slot 1/4, (13,3) slot 13       : drop 4 zero bytes after  [paired samples, load-tested]
            (13,3) slot 9, (13,4) slot 10         : drop 4 zero bytes after  [same slots in 2022 files]
            (12,1,10) slot 35 (texture map)       : drop 3 before, 1 after   [paired samples, load-tested]
            (7,) slot 40                          : drop 4 before            [2022 files: slot 36; load-tested]
            slot 21 = 2025-only feature (t13, t1, a full mesh chunk, t19): emptied, then the rule
                for whatever follows applies; geometry identical to 2025's export [load-tested]
            anything else                        : UNVERIFIED -> refused unless force=True
  * tool-palette chunk (type 10, payload starts 0b000000 0a000000), one per subtool:
        rebuilt from the 2022 palette template; items with the same name and size keep the
        source value.
  * every enclosing chunk gets its size recomputed.
The source file is never modified; output is verified after writing.
"""
import mmap
import os
import struct
import bisect

TAG = b'\x03\x80\x01\x00'
END = b'\x03\x88\x00\x00'
HDR_END = 0x5C
FMT_2025 = 1009
FMT_2022 = 1008

# ---------------- mesh slot layout ----------------
# After the mesh body (from the 0x16C field on) come raw data, a type-2 chunk (size 260), then a
# run of slots.  Each slot is a flag byte: 0 = empty, 1 = one or more chunks follow.  Slots 1 and 2
# always hold the mesh itself.  ZBrush 2025 writes 42 slots, ZBrush 2022 writes 38; both end with
# the same 12-byte trailer.  Surveyed on ~45,000 meshes (2025) and ~5,800 meshes (2022), including
# the same model saved by both versions (slots 6/16/42 in 2025 = 6/16/38 in 2022):
#   slots 1..21 are the same in both versions;
#   slot 23 is new in 2025 (empty, or the 2025-only feature (13,1,92,19): t13, t1, a full mesh, t19);
#   two more new slots lie in 24..36, and slot 41 is new (empty, or (2,) seen only in 2025);
#   texture slots 37/38 -> 34/35, slot 40 ('u32', 14) -> 37, slot 42 (7,) -> 38.
#   Slot 40/37 holds a flag, 4 raw bytes, then a type-14 chunk (2022 dragonGirl.ztl: 37; 2025: 40).
# ZBrush 2024 (format 1008, mesh type 91) uses the same 42-slot layout.
# This agrees with every case v1.2 load-tested in ZBrush 2022 (docs/真实ZTL转换.md), where the
# slots were counted from the last data slot instead of from the mesh.
NEW25_GROUPS = ((13, 1, 92, 19), (13, 1, 93, 19))
NEW25_SLOT = 23
SLOTS_2025 = 42
SLOTS_2022 = 38
TRAILER = 12
DROP_SLOTS = (24, 25, 41)     # + NEW25_SLOT; any empty slot of the right range gives the same bytes
BODY_C2 = TAG + b'\x02\x00' + struct.pack('<I', 260)
KNOWN_KINDS = {(13, 4), (13, 3), (12, 1, 10), (7,)}
U32_14 = ('u32', 14)      # flag, 4 raw bytes, type-14 chunk


def _slot_layout(d, p, e, nslots=SLOTS_2025):
    """Parse the slot run of a mesh chunk ending at e.
    Returns ([(slot, kinds, (start, end))], {slot: flag offset}), or None if the bytes do not fit."""
    j = d.find(BODY_C2, p, e)
    if j < 0:
        return None
    q = j + 260
    slots = []; flag_at = {}
    for n in range(1, nslots + 1):
        if q >= e - 4:
            return None
        b = d[q]; flag_at[n] = q; q += 1
        if b == 0:
            continue
        if b != 1:
            return None
        a = q; kinds = []
        h4 = _hdr(d, q + 4, e)
        if not _hdr(d, q, e) and h4 and h4[0] == 14:
            kinds.append('u32'); q += 4
        while True:
            h = _hdr(d, q, e)
            if not h:
                break
            kinds.append(h[0]); q += h[1]
        if not kinds or kinds == ['u32']:
            return None
        slots.append((n, tuple(kinds), (a, q)))
    if e - 4 - q != TRAILER:
        return None
    if [x[:2] for x in slots[:2]] != [(1, (13, 4)), (2, (13, 4))]:
        return None
    return slots, flag_at


def _slot_ok(n, kind):
    """Is a 2025 slot holding this kind known to map onto ZBrush 2022?"""
    if n == NEW25_SLOT:
        return kind in NEW25_GROUPS
    if kind == U32_14:
        return n == 40
    if kind not in KNOWN_KINDS:
        return False
    return n <= 21 or n in (37, 38) or n == SLOTS_2025


class ConvertError(Exception):
    pass


class Unverified(ConvertError):
    pass


def _hdr(d, o, end):
    if o + 10 > end or d[o:o + 4] != TAG:
        return None
    typ, size = struct.unpack_from('<HI', d, o + 4)
    if size < 10 or o + size > end:
        return None
    return typ, size


def _chain(d, p, end):
    q = p; k = 0
    while True:
        h = _hdr(d, q, end)
        if not h:
            return q, k
        q += h[1]; k += 1


def _child_chain_start(d, s, e):
    p = s
    while True:
        i = d.find(TAG, p, e - 10)
        if i < 0:
            return None
        if _hdr(d, i, e):
            q, k = _chain(d, i, e)
            if k >= 1 and e - q < 64:
                return i
        p = i + 1


def _iter_find(d, needle, start=0, end=None):
    end = len(d) if end is None else end
    i = start
    while True:
        i = d.find(needle, i, end)
        if i < 0:
            return
        yield i
        i += 1


MESH_2025 = (92, 93)      # 2025 writes type 92; 2026 writes type 93 with the same layout


def _is_mesh(d, i):
    return d[i:i + 4] == TAG and d[i + 4] in MESH_2025 and d[i + 5] == 0 and d[i + 18:i + 19] == b'-' and d[i + 46] == 0


# Source generations.  ZBrush 2024 (format 1008, like 2022) writes mesh chunks of type 91: the
# 2025 type-92 layout without the 45-byte GUID prefix (same 8-byte field at 0x16C, same 42 slots).
#   kind: (mesh chunk type, bytes to drop at the start of the payload)
SOURCES = {'2025': (MESH_2025, 45), '2024': ((91,), 0)}


def _is_mesh_of(d, i, kind):
    mt, pre = SOURCES[kind]
    if kind == '2025':
        return _is_mesh(d, i)
    if d[i:i + 4] != TAG or d[i + 4] not in mt or d[i + 5] != 0:
        return False
    h = _hdr(d, i, len(d))
    if not h or h[1] < 0x200 or d[i + h[1] - 4:i + h[1]] != END:
        return False
    f = i + 10 + pre + 0x16C
    return d[f + 4:f + 8] == b'\x01\x00\x00\x00' and d[f:f + 4] in (b'\0\0\0\0', b'\x01\0\0\0')


def source_kind(d):
    """'2025' / '2024' for files this module converts, '2022' for files ZBrush 2022 already reads,
    None for anything else.  d: bytes or mmap of the whole file."""
    if len(d) < 0x60 or not bytes(d[:11]) == b'ZBrush File':
        return None
    fmt = struct.unpack_from('<I', d, 80)[0]
    if fmt == FMT_2025:
        return '2025'
    if fmt != FMT_2022:
        return None
    for i in _iter_find(d, TAG + b'\x5b\x00', HDR_END):
        if _is_mesh_of(d, i, '2024'):
            return '2024'
    return '2022'


def path_source_kind(path):
    with open(path, 'rb') as fh:
        if os.fstat(fh.fileno()).st_size < 0x60:
            return None
        d = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            return source_kind(d)
        finally:
            d.close()


def _is_palette(d, i):
    return d[i:i + 6] == TAG + b'\x0a\x00' and d[i + 10:i + 18] == b'\x0b\x00\x00\x00\x0a\x00\x00\x00'


def _iter_wellformed(d, start, end, skip_ranges=()):
    """All chunks (any type) that fit and end with the END marker."""
    sr = sorted(skip_ranges); starts = [a for a, b in sr]
    for i in _iter_find(d, TAG, start, end):
        if i + 10 > end:
            return
        if sr:
            k = bisect.bisect_right(starts, i) - 1
            if k >= 0 and sr[k][0] < i < sr[k][1]:
                continue
        typ, size = struct.unpack_from('<HI', d, i + 4)
        if size >= 14 and i + size <= end and d[i + size - 4:i + size] == END:
            yield i, size


# ---------------- palette ----------------
def _palette_items(p):
    import re
    items = []; i = 0
    while True:
        i = p.find(TAG + b'\x05\x00', i)
        if i < 0:
            return items
        size = struct.unpack_from('<I', p, i + 6)[0]
        if size < 10 or i + size > len(p):
            i += 1; continue
        blk = p[i:i + size]
        names = [m.group() for m in re.finditer(rb'[A-Za-z][ -~]{2,}', blk)]
        items.append((i, size, b'|'.join(names)))
        i += size


def _merged_palette(src, tmpl):
    src_items = {}
    for (o, s, n) in _palette_items(src):
        if n and n not in src_items:
            src_items[n] = src[o:o + s]
    out = bytearray(tmpl); kept = 0
    for (o, s, n) in _palette_items(tmpl):
        b = src_items.get(n)
        if n and b is not None and len(b) == s:
            out[o:o + s] = b; kept += 1
    return bytes(out), kept


# ---------------- template ----------------
class Template:
    """header + top-level doc chunks + one tool palette, all from a file saved by ZBrush 2022."""

    def __init__(self, header, docs, palette):
        self.header, self.docs, self.palette = header, docs, palette

    @classmethod
    def from_ztl(cls, path, fmt=FMT_2022):
        t = open(path, 'rb').read()
        if struct.unpack_from('<I', t, 80)[0] != fmt:
            raise ConvertError('template is not a %d-format file' % fmt)
        o = HDR_END; docs = []
        while True:
            typ, size = _hdr(t, o, len(t))
            if typ == 1004:
                break
            docs.append(t[o:o + size]); o += size
        i = next(i for i in _iter_find(t, TAG + b'\x0a\x00') if _is_palette(t, i))
        size = struct.unpack_from('<I', t, i + 6)[0]
        return cls(t[:HDR_END], b''.join(docs), t[i:i + size])

    def to_bin(self, path):
        with open(path, 'wb') as f:
            for part in (self.header, self.docs, self.palette):
                f.write(struct.pack('<I', len(part))); f.write(part)

    @classmethod
    def from_bin(cls, path):
        b = open(path, 'rb').read(); parts = []; o = 0
        for _ in range(3):
            n = struct.unpack_from('<I', b, o)[0]; parts.append(b[o + 4:o + 4 + n]); o += 4 + n
        return cls(*parts)


# ---------------- analysis ----------------
def file_format(path):
    with open(path, 'rb') as f:
        h = f.read(96)
    if len(h) < 92 or not h.startswith(b'ZBrush File'):
        return None, None
    fmt = struct.unpack_from('<I', h, 80)[0]
    ver = h[84:92].split(b'\0')[0].decode('latin1', 'replace')
    return fmt, ver


def plan(d, force=False):
    """Return (edits, info). edits: list of (start, end, replacement_bytes)."""
    src = source_kind(d)
    if src not in SOURCES:
        raise ConvertError('不是 ZBrush 2025 及以后版本保存的 ZTL（格式号不是 1009）')
    mt, pre = SOURCES[src]
    o = HDR_END; tops = []
    while o < len(d):
        h = _hdr(d, o, len(d))
        if not h:
            break
        tops.append((o, h[0], h[1])); o += h[1]
    if o != len(d) or not tops or tops[-1][1] != 1004 or sum(1 for t in tops if t[1] == 1004) != 1:
        raise ConvertError('文件顶层结构异常：%s' % [t[1] for t in tops])
    zs = tops[-1][0]
    edits = []; info = {'meshes': 0, 'palettes': 0, 'kinds': {}, 'unverified': [], 'zs': zs, 'strips': [],
                        'source': src}
    outer = []
    cands = sorted(j for t in mt for j in _iter_find(d, TAG + bytes((t, 0)), zs))
    for i in cands:
        if not _is_mesh_of(d, i, src):
            continue
        if any(a <= i < b for a, b in info['strips']):
            continue
        size = struct.unpack_from('<I', d, i + 6)[0]
        s, e = i + 10, i + size
        if e > len(d) or d[e - 4:e] != END:
            raise ConvertError('网格块 @%x 缺少结束标记' % i)
        # a mesh nested inside another mesh outside slot 23: the tail of the layer list (slot 15,
        # C3 chunk) may hold '01 + u32 + (13, 1, mesh, 19)'.  2021/2022 files carry the same group,
        # so the inner mesh is converted like any other one (chunk sizes are fixed up afterwards).
        if any(a < i < b for a, b in outer):
            info['nested'] = info.get('nested', 0) + 1
        outer.append((i, e))
        f = s + pre + 0x16C
        if d[f + 4:f + 8] != b'\x01\x00\x00\x00' or d[f:f + 4] not in (b'\0\0\0\0', b'\x01\0\0\0'):
            raise ConvertError('网格块 @%x 的 0x16C 字段不符合预期：%s' % (i, bytes(d[f:f + 8]).hex()))
        lay = _slot_layout(d, f + 8, e)
        if lay is None:
            info['unverified'].append((i, ('layout',)))
            if not force:
                continue
            raise ConvertError('网格块 @%x 的附属数据排布无法识别' % i)
        slots, flag_at = lay
        data = [(n, k) for n, k, _ in slots if n > 2]
        for n, k in data:
            info['kinds'][k] = info['kinds'].get(k, 0) + 1
        bad = [(k, n) for n, k in data if not _slot_ok(n, k)]
        if bad:
            info['unverified'].extend((i, x) for x in bad)
            if not force:
                continue
            used = {n for n, _ in data}
            if used & set(DROP_SLOTS) or (NEW25_SLOT in used and
                                           next(k for n, k in data if n == NEW25_SLOT) not in NEW25_GROUPS):
                raise ConvertError('网格块 @%x 在 2022 没有的槽位上有数据' % i)
        edits.append((i + 4, i + 6, b'\x54\x00'))
        if pre:
            edits.append((s, s + pre, b''))
        edits.append((f, f + 8, b''))
        # drop the 4 slots ZBrush 2022 does not have: all empty, except slot 23, which may hold
        # the 2025-only feature -- that is removed together with its flag
        g = next((r for n, k, r in slots if n == NEW25_SLOT), None)
        fa = flag_at[NEW25_SLOT]
        if g:
            edits.append((fa, g[1], b''))
            info['strips'].append((fa + 1, g[1]))
            info['dropped_features'] = info.get('dropped_features', 0) + 1
        else:
            edits.append((fa, fa + 1, b''))
        for n in DROP_SLOTS:
            edits.append((flag_at[n], flag_at[n] + 1, b''))
        info['meshes'] += 1
    if info['unverified'] and not force:
        ks = sorted({k for _, k in info['unverified']}, key=str)
        ex = Unverified('文件含尚未在 ZBrush 2022 中验证过的网格结构 %s（共 %d 处），为避免写出 ZBrush 无法打开的文件，已停止。'
                         % (', '.join(str(k) for k in ks), len(info['unverified'])))

        ex.info = info
        raise ex
    if info['meshes'] == 0:
        raise ConvertError('没有找到网格数据块')
    return edits, info


# ---------------- 2026 -> 2025 ----------------
# ZBrush 2026 keeps format 1009 but writes mesh chunks of type 93; their layout is the 2025 type 92
# one byte for byte (same GUID, 0x16C field, 42 slots).  For ZBrush 2025 the type becomes 92; the
# file header, top-level document chunks and tool palettes come from a file saved by ZBrush 2025.
MESH_2026 = 93


def has_2026_mesh(d):
    if len(d) < 0x60 or bytes(d[:11]) != b'ZBrush File' or struct.unpack_from('<I', d, 80)[0] != FMT_2025:
        return False
    return any(_is_mesh(d, i) for i in _iter_find(d, TAG + bytes((MESH_2026, 0)), HDR_END))


def path_has_2026_mesh(path):
    with open(path, 'rb') as fh:
        if os.fstat(fh.fileno()).st_size < 0x60:
            return False
        d = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            return has_2026_mesh(d)
        finally:
            d.close()


def plan_to2025(d, force=False):
    if len(d) < 0x60 or struct.unpack_from('<I', d, 80)[0] != FMT_2025:
        raise ConvertError('不是 ZBrush 2026 保存的 ZTL（格式号不是 1009）')
    o = HDR_END; tops = []
    while o < len(d):
        h = _hdr(d, o, len(d))
        if not h:
            break
        tops.append((o, h[0], h[1])); o += h[1]
    if o != len(d) or not tops or tops[-1][1] != 1004 or sum(1 for t in tops if t[1] == 1004) != 1:
        raise ConvertError('文件顶层结构异常：%s' % [t[1] for t in tops])
    zs = tops[-1][0]
    edits = []; info = {'meshes': 0, 'palettes': 0, 'kinds': {}, 'unverified': [], 'zs': zs, 'strips': [],
                        'source': '2026', 'target': '2025'}
    for i in _iter_find(d, TAG + bytes((MESH_2026, 0)), zs):
        if not _is_mesh(d, i):
            continue
        size = struct.unpack_from('<I', d, i + 6)[0]
        if i + size > len(d) or d[i + size - 4:i + size] != END:
            raise ConvertError('网格块 @%x 缺少结束标记' % i)
        edits.append((i + 4, i + 5, bytes((92,))))
        info['meshes'] += 1
    if info['meshes'] == 0:
        raise ConvertError('没有 2026 格式的网格块（2025 应能直接打开）')
    return edits, info


def convert(src, dst, template, force=False, progress=None, target='2022'):
    """Convert src to dst: target '2022' (2024/2025/2026 -> ZBrush 2022 ZTL, template from 2022) or
    '2025' (2026 -> ZBrush 2025 ZTL, template from 2025).  Returns info dict.  Never touches src."""
    if os.path.abspath(src) == os.path.abspath(dst):
        raise ConvertError('输出文件不能覆盖源文件')
    with open(src, 'rb') as fh:
        d = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            edits, info = (plan_to2025 if target == '2025' else plan)(d, force)
            zs = info['zs']
            pals = []
            for i in _iter_find(d, TAG + b'\x0a\x00', zs):
                if _is_palette(d, i):
                    size = struct.unpack_from('<I', d, i + 6)[0]
                    if d[i + size - 4:i + size] != END:
                        raise ConvertError('工具面板块 @%x 缺少结束标记' % i)
                    new, _ = _merged_palette(bytes(d[i:i + size]), template.palette)
                    pals.append((i, i + size))
                    edits.append((i, i + size, new))
            info['palettes'] = len(pals)
            edits.sort()
            for a, b in zip(edits, edits[1:]):
                if a[1] > b[0]:
                    raise ConvertError('改写区域重叠 @%x/@%x' % (a[0], b[0]))
            es = [a for a, _, _ in edits]
            cum = [0]
            for (a, b, r) in edits:
                cum.append(cum[-1] + len(r) - (b - a))
            fixes = []; n_in = 0
            skips = pals + [(a - 1, b) for a, b in info['strips']]
            for (c, z) in _iter_wellformed(d, zs, len(d), skips):
                n_in += 1
                lo = bisect.bisect_left(es, c + 10)
                hi = bisect.bisect_right(es, c + z - 1)
                dl = cum[hi] - cum[lo]
                if dl:
                    fixes.append((c + 6, c + 10, struct.pack('<I', z + dl)))
            allr = sorted(edits + fixes)
            for a, b in zip(allr, allr[1:]):
                if a[1] > b[0]:
                    raise ConvertError('改写区域重叠 @%x/@%x' % (a[0], b[0]))
            tmp = dst + '.part'
            try:
                with open(tmp, 'wb') as out:
                    out.write(template.header); out.write(template.docs)
                    pos = zs; done = 0; total = len(d)
                    for (a, b, r) in allr:
                        _copy(d, pos, a, out); out.write(r); pos = b
                        if progress and a - done > 64 << 20:
                            done = a; progress(0.8 * a / total)
                    _copy(d, pos, len(d), out)
            except BaseException:
                # 写入中途出错（磁盘满、权限等）也不留下半成品
                if os.path.exists(tmp):
                    os.remove(tmp)
                raise
        finally:
            d.close()
    try:
        _verify(tmp, len(template.header) + len(template.docs), n_in, info)
    except Exception:
        os.remove(tmp); raise
    try:
        os.replace(tmp, dst)
    except OSError as e:
        # 旧输出文件被 ZBrush 占用 / 只读时替换会失败：删掉 .part，不留半成品
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise ConvertError('无法写入输出文件 %s（可能正被 ZBrush 或其他程序占用，或为只读）：%s'
                           % (os.path.basename(dst), e.strerror or e))
    if progress:
        progress(1.0)
    return info


def _copy(d, a, b, out, step=16 << 20):
    while a < b:
        n = min(step, b - a); out.write(d[a:a + n]); a += n


def _verify(path, body_start, n_in, info):
    with open(path, 'rb') as fh:
        r = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            to25 = info.get('target') == '2025'
            if struct.unpack_from('<I', r, 80)[0] != (FMT_2025 if to25 else FMT_2022):
                raise ConvertError('校验失败：文件头')
            o = HDR_END
            while o < len(r):
                h = _hdr(r, o, len(r))
                if not h:
                    break
                o += h[1]
            if o != len(r):
                raise ConvertError('校验失败：顶层块未对齐到文件末尾')
            if to25:
                if any(_is_mesh(r, i) for i in _iter_find(r, TAG + bytes((MESH_2026, 0)), body_start)):
                    raise ConvertError('校验失败：仍有 2026 格式网格块')
            elif not info['unverified'] and (
                    any(_is_mesh(r, i) for t in MESH_2025 for i in _iter_find(r, TAG + bytes((t, 0)), body_start)) or
                    any(_is_mesh_of(r, i, '2024') for i in _iter_find(r, TAG + b'\x5b\x00', body_start))):
                raise ConvertError('校验失败：仍有 2025 格式网格块')
            pals = []
            for i in _iter_find(r, TAG + b'\x0a\x00', body_start):
                if _is_palette(r, i):
                    pals.append((i, i + struct.unpack_from('<I', r, i + 6)[0]))
            n_out = sum(1 for _ in _iter_wellformed(r, body_start, len(r), pals))
            if n_out != n_in or len(pals) != info['palettes']:
                raise ConvertError('校验失败：数据块数量 %d -> %d，面板块 %d -> %d'
                                   % (n_in, n_out, info['palettes'], len(pals)))
            info['chunks'] = n_out
        finally:
            r.close()


if __name__ == '__main__':
    import sys
    tm = Template.from_ztl(sys.argv[3]) if sys.argv[3].lower().endswith('.ztl') else Template.from_bin(sys.argv[3])
    print(convert(sys.argv[1], sys.argv[2], tm, force='--force' in sys.argv))
