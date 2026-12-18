# -*- coding: utf-8 -*-
"""ZPR (ZBrush project) 2025+ -> one ZBrush 2022 ZTL per tool.

Layout (checked on ZPR files saved by ZBrush 2022.0.5 and 2025.0.1):
  header 0x00..0x5C (format number at 0x50, like a ZTL; "RPZ" marker instead of "LTZ")
  top-level chunks: 12 (image), 1 (doc info), 10 (thumbnail), 13/14 (project), 123 (end)
  project chunk payload starts with a table: u32 n (= 14), then n u64 absolute file offsets of
  its sections.  Section 5 is the tool list: a type-1 chunk whose payload is a run of
      flag byte (1 = tool, 2 = the tool that was active on the canvas) + a 1004 "ZTool" chunk
  closed by flag 0 + a type-2 chunk naming the built-in tools in the palette.
  Each 1004 chunk is byte-for-byte the same kind of chunk a .ztl file holds, so every tool is
  written out as a 2025 ZTL and passed through ztl2022.convert().
The source file is never modified.
"""
import mmap
import os
import re
import struct

import ztl2022 as Z

TOOLS_SECTION = 5


class ZprError(Z.ConvertError):
    pass


def _top(d):
    o = Z.HDR_END; out = []
    while o < len(d):
        h = Z._hdr(d, o, len(d))
        if not h:
            break
        out.append((o, h[0], h[1])); o += h[1]
    return out


def _tool_name(d, a, b, k):
    """A readable name for the tool: its first name chunk (type 12), else 'Tool<k>'."""
    p = d.find(Z.TAG + b'\x0c\x00', a, min(b, a + 4096))
    if p >= 0:
        h = Z._hdr(d, p, b)
        if h and h[1] < 600:
            raw = bytes(d[p + 12:p + h[1]]).split(b'\0')[0]
            for enc in ('utf-8', 'gbk', 'cp932', 'latin1'):
                try:
                    s = raw.decode(enc); break
                except UnicodeDecodeError:
                    continue
            s = re.split(r'[\\/]', s)[-1]
            s = re.sub(r'\.(ztl|zpr)$', '', s, flags=re.I).strip()
            if s:
                return s
    return 'Tool%d' % (k + 1)


def list_tools(d):
    """[(index, name, start, size, active)] for every tool chunk in a ZPR mapped as d."""
    if len(d) < 0x60 or not bytes(d[:11]) == b'ZBrush File':
        raise ZprError('不是 ZBrush 文件')
    if bytes(d[0x4C:0x4F]) != b'RPZ':
        raise ZprError('不是 ZPR 项目文件')
    proj = [t for t in _top(d) if t[1] in (13, 14)]
    if len(proj) != 1:
        raise ZprError('项目文件结构异常：找不到项目数据块')
    o, _, size = proj[0]
    s = o + 10
    n = struct.unpack_from('<I', d, s)[0]
    if not 6 <= n <= 64:
        raise ZprError('项目文件结构异常：分段表长度 %d' % n)
    secs = struct.unpack_from('<%dQ' % n, d, s + 4)
    ts = secs[TOOLS_SECTION]
    h = Z._hdr(d, ts, o + size)
    if not h or h[0] != 1:
        raise ZprError('项目文件结构异常：工具段 @%x' % ts)
    te = ts + h[1]
    q = ts + 10; tools = []
    while q < te - 4:
        flag = d[q]; q += 1
        h = Z._hdr(d, q, te)
        if not h:
            raise ZprError('项目文件结构异常：工具列表 @%x' % q)
        if flag == 0:
            break                           # list of built-in tools: nothing to convert
        if flag not in (1, 2) or h[0] != 1004:
            raise ZprError('项目文件结构异常：工具 @%x 类型 %d 标志 %d' % (q, h[0], flag))
        tools.append((len(tools), _tool_name(d, q + 10, q + h[1], len(tools)), q, h[1], flag == 2))
        q += h[1]
    if not tools:
        raise ZprError('项目里没有可转换的工具')
    return tools


def file_tools(path):
    with open(path, 'rb') as fh:
        d = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            return [(i, nm, sz, act) for i, nm, _, sz, act in list_tools(d)]
        finally:
            d.close()


def _safe(name):
    s = re.sub(r'[\\/:*?"<>|\x00-\x1f]', '_', name).strip(' .')
    return s[:60] or 'Tool'


def out_names(src, tools):
    """Output file names: <project>_<NN>_<tool name>_to2022.ztl (unique)."""
    base = os.path.splitext(os.path.basename(src))[0]
    seen = set(); out = []
    for i, nm, *_ in tools:
        f = '%s_%02d_%s_to2022.ztl' % (base, i + 1, _safe(nm))
        while f.lower() in seen:
            f = f[:-4] + '_.ztl'
        seen.add(f.lower()); out.append(f)
    return out


def convert(src, out_dir, template, force=False, progress=None, only=None):
    """Convert every tool of a 2025+ ZPR to a 2022 ZTL in out_dir.
    Returns [(index, name, active, out_path or None, info or exception)]; never touches src."""
    if Z.path_source_kind(src) not in Z.SOURCES:
        raise ZprError('不是 ZBrush 2025 及以后版本保存的 ZPR（格式号不是 1009）')
    os.makedirs(out_dir, exist_ok=True)
    with open(src, 'rb') as fh:
        d = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            tools = list_tools(d)
            names = out_names(src, tools)
            total = sum(t[3] for t in tools) or 1; done = 0; res = []
            for (i, nm, a, size, act), fname in zip(tools, names):
                if only is not None and i not in only:
                    continue
                dst = os.path.join(out_dir, fname)
                tmp = dst + '.2025.part'
                try:
                    with open(tmp, 'wb') as w:
                        w.write(bytes(d[:Z.HDR_END]))
                        Z._copy(d, a, a + size, w)
                    pr = None
                    if progress:
                        pr = (lambda f, base=done: progress((base + f * size) / total))
                    info = Z.convert(tmp, dst, template, force=force, progress=pr)
                    res.append((i, nm, act, dst, info))
                except Z.ConvertError as e:
                    res.append((i, nm, act, None, e))
                finally:
                    if os.path.exists(tmp):
                        os.remove(tmp)
                done += size
                if progress:
                    progress(done / total)
            return res
        finally:
            d.close()
            try:
                os.rmdir(out_dir)        # only succeeds when nothing was written
            except OSError:
                pass


def main_tool(tools):
    """The tool the user was working on: the one marked active on the canvas; if none is marked,
    the largest one.  tools: list_tools() result."""
    if not tools:
        raise ZprError('项目里没有可转换的工具')
    act = [t for t in tools if t[4]]
    return act[0] if act else max(tools, key=lambda t: t[3])


def convert_main(src, dst, template, force=False, progress=None, target='2022'):
    """Convert only the tool in use (main_tool) of a ZPR to one ZTL at dst: target '2022'
    (template from 2022) or '2025' (2026 projects only, template from 2025).
    Returns (index, name, n_tools, info); raises ConvertError / ZprError.  Never touches src."""
    if target == '2025':
        if not Z.path_has_2026_mesh(src):
            raise ZprError('不是 ZBrush 2026 保存的 ZPR（没有 2026 格式的网格块）')
    elif Z.path_source_kind(src) not in Z.SOURCES:
        raise ZprError('不是 ZBrush 2025 及以后版本保存的 ZPR（格式号不是 1009）')
    if os.path.abspath(src) == os.path.abspath(dst):
        raise ZprError('输出文件不能覆盖源文件')
    with open(src, 'rb') as fh:
        d = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            tools = list_tools(d)
            i, nm, a, size, act = main_tool(tools)
            tmp = dst + '.2025.part'
            try:
                with open(tmp, 'wb') as w:
                    w.write(bytes(d[:Z.HDR_END]))
                    Z._copy(d, a, a + size, w)
                info = Z.convert(tmp, dst, template, force=force, progress=progress, target=target)
            finally:
                if os.path.exists(tmp):
                    os.remove(tmp)
            return i, nm, len(tools), info
        finally:
            d.close()


if __name__ == '__main__':
    import sys
    tm = Z.Template.from_bin(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'template2022.bin'))
    for r in convert(sys.argv[1], sys.argv[2], tm, force='--force' in sys.argv):
        print(r[0] + 1, r[1], '(当前)' if r[2] else '', r[3] or ('失败：%s' % r[4]))
