# -*- coding: utf-8 -*-
"""
ZBridge — ZBrush 跨版本文件桥接器（独立可执行版）
===============================================
设计目标（与已评审的 GUI 设计稿一致）：
  1. 扩展版本兼容：以"版本注册表"为单一真相源，支持多版本谱系。
  2. 一键傻瓜化：转换 / GOZ 导出均为单按钮流程。
  3. 完整状态机：空状态 / 进行中 / 失败 / 大版本不兼容。
  4. 版本跳转：在预设版本集合中任意、随机、自由组合地直接跳转（非线性）。

关于"最大可跨越代数"：
  - 每一代 ZBrush 版本 = 谱系中的一个节点（generation node）。
  - 注册表层级直径 = 节点数 - 1，即架构可跨越的"最大连续代数"。
  - 真实可用跨度取决于每代之间标记（marker）是否经过验证。
  - 本构建内置 20 个版本节点 → 理论最大连续跨度为 19 代。
  - 真实文件转换（ztl2022.py，二进制逆向实现）：ZBrush 2025/2026 保存的 ZTL → 2022 格式
    （可在 ZBrush 2022/2023/2024 打开）。网格、细分、子工具、雕刻图层、Stager 阶段随网格数据
    一起迁移；已在 ZBrush 2022.0.5 中实测打开（单子工具逐顶点一致，多子工具 23 个全部载入）。
    含"带贴图网格"等尚未在 2022 中验证的结构时默认拒绝转换。
  - 下方"标记改写 / 链式跳转"只作用于合成测试文件（HEADER ... REV ... 文本标记），真实 ZTL
    不含这些文本标记；版本跳转面板的其余版本对仍属未实现。

传递逻辑（transfer logic）：
  - 转换即"边"：相邻两代之间的边只改写那一代专属的字节标记（REV / REC / 头串）。
  - 多级跨越 = 边链：source -> ... -> target，每一跳只改写一代标记，顺序流式落地。
  - 集合内任意直接跳转 = 用户定义子集构成子图，引擎一次性应用该子集所需的全部标记改写，
    不要求线性、不要求连续，可从任一节点直达同集合任意其他节点。

说明：ZTL 为 ZBrush 私有格式。本程序实现的转换核心采用参考插件证实的"头部标记改写"
技法，并将版本标记外置为可扩展注册表。工业级可靠转换需 ZBrush C++ SDK 与真实版式标记；
未经验证的跨代链路会被状态机标记为"需验证/大版本不兼容"，不会静默写出损坏文件。
"""

import os
import sys
import json
import queue
import random
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zb_i18n import tr, set_lang, get_lang, LANGS, FONTS, Msg, again, engine_error  # noqa: E402

# ======================================================================
# 1. 版本注册表（单一真相源 / single source of truth）
# ======================================================================
# 每个版本 = 一个"代"（generation）。order 为发布顺序索引（谱系位置）。
# header_token: 该版本 ZTL 头中可识别的 ASCII 特征串（检测 / 启发式改写用）。
# gen_markers : 向下一代（order-1）降级时改写的字节标记 [(高代字节, 低代字节), ...]。
# verified    : 该版本的标记是否已在真实文件上验证过。
# 注：除已证实的 2025->2022 直跳标记外，其余标记为"需由开发者按真实文件校准"。

VERSIONS = [
    {"id": "3.1",   "name": "ZBrush 3.1",   "year": 2008, "header_token": b"Brush 3.1",   "gen_markers": [], "verified": False},
    {"id": "3.5",   "name": "ZBrush 3.5",   "year": 2009, "header_token": b"Brush 3.5",   "gen_markers": [], "verified": False},
    {"id": "4.0",   "name": "ZBrush 4.0",   "year": 2010, "header_token": b"Brush 4.0",   "gen_markers": [], "verified": False},
    {"id": "4R2",   "name": "ZBrush 4R2",   "year": 2011, "header_token": b"Brush 4R2",   "gen_markers": [], "verified": False},
    {"id": "4R4",   "name": "ZBrush 4R4",   "year": 2012, "header_token": b"Brush 4R4",   "gen_markers": [], "verified": False},
    {"id": "4R6",   "name": "ZBrush 4R6",   "year": 2013, "header_token": b"Brush 4R6",   "gen_markers": [], "verified": False},
    {"id": "4R7",   "name": "ZBrush 4R7",   "year": 2014, "header_token": b"Brush 4R7",   "gen_markers": [], "verified": False},
    {"id": "2018",  "name": "ZBrush 2018",  "year": 2017, "header_token": b"Brush 2018",  "gen_markers": [], "verified": False},
    {"id": "2019",  "name": "ZBrush 2019",  "year": 2018, "header_token": b"Brush 2019",  "gen_markers": [], "verified": False},
    {"id": "2020",  "name": "ZBrush 2020",  "year": 2019, "header_token": b"Brush 2020",  "gen_markers": [], "verified": False},
    {"id": "2021",  "name": "ZBrush 2021",  "year": 2020, "header_token": b"Brush 2021",  "gen_markers": [], "verified": False},
    {"id": "2021.5","name": "ZBrush 2021.5","year": 2021, "header_token": b"Brush 2021.5","gen_markers": [], "verified": False},
    {"id": "2021.6","name": "ZBrush 2021.6","year": 2021, "header_token": b"Brush 2021.6","gen_markers": [], "verified": False},
    {"id": "2022",  "name": "ZBrush 2022",  "year": 2021, "header_token": b"Brush 2022",  "gen_markers": [], "verified": False},
    {"id": "2023",  "name": "ZBrush 2023",  "year": 2022, "header_token": b"Brush 2023",  "gen_markers": [], "verified": False},
    {"id": "2023.1","name": "ZBrush 2023.1","year": 2022, "header_token": b"Brush 2023.1","gen_markers": [], "verified": False},
    {"id": "2024",  "name": "ZBrush 2024",  "year": 2023, "header_token": b"Brush 2024",  "gen_markers": [], "verified": False},
    {"id": "2024.1","name": "ZBrush 2024.1","year": 2023, "header_token": b"Brush 2024.1","gen_markers": [], "verified": False},
    {"id": "2025",  "name": "ZBrush 2025",  "year": 2024, "header_token": b"Brush 2025",  "gen_markers": [], "verified": True},
    {"id": "2026",  "name": "ZBrush 2026",  "year": 2025, "header_token": b"Brush 2026",  "gen_markers": [], "verified": False},
]

BY_ID = {v["id"]: v for v in VERSIONS}
ORDER = [v["id"] for v in VERSIONS]
ORDER_IDX = {vid: i for i, vid in enumerate(ORDER)}

# 已证实的"直跳"标记集（source -> target，一次性改写，参考插件同技法）。
# 2025 -> 2022：REV 1009->1008, REC92->REC84，并改写头串。
DIRECT_MARKERS = {
    ("2025", "2022"): [
        (b"REV 1009", b"REV 1008"),
        (b"REC92",    b"REC84"),
        (b"Brush 2025", b"Brush 2022"),
    ],
    ("2022", "2025"): [  # 逆向（升级）采用反向标记
        (b"REV 1008", b"REV 1009"),
        (b"REC84",    b"REC92"),
        (b"Brush 2022", b"Brush 2025"),
    ],
}


# ======================================================================
# 2. 引擎：检测 / 规划 / 转换
# ======================================================================
def detect_version(data: bytes):
    """扫描字节，按 header_token 命中识别当前版本（取发布序最大的命中）。"""
    hits = [v["id"] for v in VERSIONS if v["header_token"] in data]
    if not hits:
        return None
    # 取 order 最大者（最新版本优先，避免旧串被新文件包含时误判）
    return max(hits, key=lambda vid: ORDER_IDX[vid])


def collect_markers(src_id, dst_id):
    """
    生成 source->target 所需的所有标记改写列表。
    返回 (markers, method, verified)。
      - method = "direct"  : 命中已证实直跳表。
      - method = "chain"   : 沿谱系逐代链式改写。
      - verified           : 该路径是否全部经过验证。
    """
    if (src_id, dst_id) in DIRECT_MARKERS:
        return DIRECT_MARKERS[(src_id, dst_id)], "direct", True

    s, d = ORDER_IDX[src_id], ORDER_IDX[dst_id]
    if s == d:
        return [], "identity", True

    # 链式：从 src 朝 dst 逐代移动。
    # 方向决定标记改写方向：降级=高代标记→低代标记；升级=低代标记→高代标记。
    markers = []
    verified = True
    step = 1 if d > s else -1
    cur = s
    while cur != d:
        nxt = cur + step
        if step > 0:  # 升级：当前=低代(lo)，下一=高代(hi)
            lo_id, hi_id = ORDER[cur], ORDER[nxt]
            fwd = (lo_id, hi_id)        # 期望的升级直跳键（低→高）
            rev = (hi_id, lo_id)        # 降级直跳键（高→低），取其反向
            if fwd in DIRECT_MARKERS:
                markers.extend(DIRECT_MARKERS[fwd])
            elif rev in DIRECT_MARKERS:
                markers.extend([(b, a) for (a, b) in DIRECT_MARKERS[rev]])
            else:
                verified = False
                lt, ht = BY_ID[lo_id]["header_token"], BY_ID[hi_id]["header_token"]
                if lt and ht and lt != ht:
                    markers.append((lt, ht))
        else:  # 降级：当前=高代(hi)，下一=低代(lo)
            hi_id, lo_id = ORDER[cur], ORDER[nxt]
            if (hi_id, lo_id) in DIRECT_MARKERS:
                markers.extend(DIRECT_MARKERS[(hi_id, lo_id)])
            else:
                verified = False
                ht, lt = BY_ID[hi_id]["header_token"], BY_ID[lo_id]["header_token"]
                if ht and lt and ht != lt:
                    markers.append((ht, lt))
        cur = nxt
    return markers, "chain", verified


def apply_markers(data: bytes, markers):
    """流式改写：在内存中逐标记 replace，返回 (new_data, total_replacements)。"""
    out = data
    total = 0
    for needle, repl in markers:
        if needle == repl:
            continue
        cnt = out.count(needle)
        out = out.replace(needle, repl)
        total += cnt
    return out, total


def output_name(src_path, dst_id, ext="ztl", out_dir=None):
    p = Path(src_path)
    return str(Path(out_dir or p.parent) / f"{p.stem}_to{dst_id}.{ext}")


# ----------------------------------------------------------------------
# 2b. 真实 ZTL 二进制转换（2025/2026 → 2022 格式），见 ztl2022.py
# ----------------------------------------------------------------------
# 真实 ZTL 的文件头：偏移 0x50 为格式号（2025+ = 1009，2019~2024 = 1008），0x54 为版本字符串。
# 2022 格式文件可在 ZBrush 2022 / 2023 / 2024 中打开，因此这些目标版本共用同一份输出。
REAL_TARGETS = ("2022", "2023", "2023.1", "2024", "2024.1")


def _resource(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def real_version_id(ver):
    """把文件头版本字符串（如 '20250001' / '2022.0.5' / '2021.6.6'）映射到注册表 id。"""
    if not ver:
        return None
    v = ver.strip()
    if len(v) >= 4 and v[:4].isdigit():
        year = v[:4]
        rest = v[4:].lstrip(".")
        if year == "2021" and rest[:1] in ("5", "6"):
            return "2021." + rest[:1]
        if year in BY_ID:
            return year
    for vid in ORDER:
        if v.startswith(vid):
            return vid
    return None


def convert_real_ztl(src_path, dst_id, fmt, ver, opts, res):
    import ztl2022
    kind = ztl2022.path_source_kind(src_path)
    src_id = real_version_id(ver) or (kind if kind == "2024" else None)
    res["src_id"] = src_id or ver
    res["method"] = "binary"
    if dst_id == "2025":
        return convert_real_to2025(src_path, f"ZBrush {src_id}" if src_id else ver, opts, res)
    if kind not in ztl2022.SOURCES:
        res["state"] = "major_incompatible"
        res["detail"] = Msg("real_src_unsupported", ver=ver, fmt=fmt)
        return res
    if dst_id not in REAL_TARGETS:
        res["state"] = "major_incompatible"
        res["detail"] = Msg("real_dst_unsupported", dst=dst_id)
        return res
    tmpl = ztl2022.Template.from_bin(_resource("template2022.bin"))
    if is_zpr(src_path):
        return convert_real_zpr(src_path, dst_id, tmpl, opts, res)
    out_path = output_name(src_path, dst_id, "ztl", opts.get("out_dir"))
    try:
        info = ztl2022.convert(src_path, out_path, tmpl, force=bool(opts.get("force")),
                               progress=opts.get("progress"))
    except ztl2022.Unverified as e:
        res["state"] = "major_incompatible"
        try:      # 用引擎附带的结构信息重新组织成多语言消息
            unv = e.info["unverified"]
            ks = sorted({k for _, k in unv}, key=str)
            msg = Msg("unverified_struct", kinds=", ".join(str(k) for k in ks), n=len(unv))
        except Exception:
            msg = engine_error(e)
        res["detail"] = Msg("unverified_hint", e=msg)
        return res
    except ztl2022.ConvertError as e:
        res["state"] = "failure"; res["detail"] = Msg("convert_failed", e=engine_error(e)); return res
    res["out"] = out_path
    res["ok"] = True
    res["state"] = "done"
    res["replacements"] = info["meshes"]
    notes = []
    if info["unverified"]:
        notes.append(Msg("note_forced"))
    if info.get("dropped_features"):
        notes.append(Msg("note_dropped", n=info["dropped_features"]))
    if kind == "2025" and src_id != "2025":
        notes.append(Msg("note_src", ver=ver))
    detail = Msg("real_done", meshes=info["meshes"], palettes=info["palettes"], name=Path(out_path).name)
    if notes:
        detail = detail + " "
        for m in notes:
            detail = detail + m
    res["detail"] = detail
    return res


def is_zpr(path):
    """ZBrush 项目文件（.zpr）：文件头 0x4C 处为 'RPZ'（ZTL 为 'LTZ'）。"""
    try:
        with open(path, "rb") as f:
            h = f.read(0x50)
        return len(h) == 0x50 and h.startswith(b"ZBrush File") and h[0x4C:0x4F] == b"RPZ"
    except OSError:
        return False


def convert_real_to2025(src_path, ver, opts, res):
    """ZBrush 2026 保存的 ZTL / ZPR → 2025 格式 ZTL（网格类型 93 → 92，文件头和面板取自 2025）。"""
    import ztl2022
    import zpr2022
    if not ztl2022.path_has_2026_mesh(src_path):
        res["state"] = "major_incompatible"
        res["detail"] = Msg("not_2026", ver=ver or "?")
        return res
    tmpl = ztl2022.Template.from_bin(_resource("template2025.bin"))
    out_path = output_name(src_path, "2025", "ztl", opts.get("out_dir"))
    n = 1; name = None
    try:
        if is_zpr(src_path):
            _, name, n, info = zpr2022.convert_main(src_path, out_path, tmpl, progress=opts.get("progress"),
                                                    target="2025")
        else:
            info = ztl2022.convert(src_path, out_path, tmpl, progress=opts.get("progress"), target="2025")
    except ztl2022.ConvertError as e:
        res["state"] = "failure"; res["detail"] = Msg("convert_failed", e=engine_error(e)); return res
    res["out"] = out_path
    res["ok"] = True
    res["state"] = "done"
    res["replacements"] = info["meshes"]
    detail = Msg("real25_done", meshes=info["meshes"], name=Path(out_path).name)
    if name is not None:
        detail = Msg("zpr_tool_used", tool=Msg.raw(name)) + " " + detail
        if n > 1:
            detail = detail + " " + Msg("zpr_others", n=n - 1)
    res["detail"] = detail
    return res


def convert_real_zpr(src_path, dst_id, tmpl, opts, res):
    """ZPR 项目 → 只转保存时正在用的那个工具，输出一个 2022 格式 ZTL（<项目名>_to<版本>.ztl）。"""
    import ztl2022
    import zpr2022
    out_path = output_name(src_path, dst_id, "ztl", opts.get("out_dir"))
    try:
        i, name, n, info = zpr2022.convert_main(src_path, out_path, tmpl, force=bool(opts.get("force")),
                                                progress=opts.get("progress"))
    except ztl2022.Unverified as e:
        res["state"] = "major_incompatible"
        try:
            unv = e.info["unverified"]
            ks = sorted({k for _, k in unv}, key=str)
            msg = Msg("unverified_struct", kinds=", ".join(str(k) for k in ks), n=len(unv))
        except Exception:
            msg = engine_error(e)
        res["detail"] = Msg("unverified_hint", e=msg)
        return res
    except ztl2022.ConvertError as e:
        res["state"] = "failure"; res["detail"] = Msg("convert_failed", e=engine_error(e)); return res
    res["out"] = out_path
    res["ok"] = True
    res["state"] = "done"
    res["replacements"] = info["meshes"]
    detail = Msg("zpr_main", tool=Msg.raw(name), name=Path(out_path).name)
    if n > 1:
        detail = detail + " " + Msg("zpr_others", n=n - 1)
    if info.get("dropped_features"):
        detail = detail + " " + Msg("note_dropped", n=info["dropped_features"])
    if info["unverified"]:
        detail = detail + " " + Msg("note_forced")
    res["detail"] = detail
    return res


def convert_file(src_path, dst_id, opts=None):
    """
    核心转换。opts: {"no_verify": bool, "force": bool, "progress": callable, "out_dir": str|None}
    返回结果字典（供状态机消费）。
    """
    opts = opts or {}
    res = {"src": src_path, "dst": dst_id, "ok": False, "state": "failure",
           "detail": "", "out": None, "replacements": 0, "method": None}
    try:
        if not os.path.isfile(src_path):
            res["state"] = "failure"; res["detail"] = Msg("src_missing"); return res
        import ztl2022
        fmt, ver = ztl2022.file_format(src_path)
        if fmt is not None:
            return convert_real_ztl(src_path, dst_id, fmt, ver, opts, res)
        with open(src_path, "rb") as f:
            data = f.read()
        src_id = detect_version(data)
        if src_id is None:
            res["state"] = "failure"; res["detail"] = Msg("unknown_version"); return res
        res["src_id"] = src_id
        if src_id == dst_id:
            res["state"] = "empty"; res["detail"] = Msg("same_version"); return res

        markers, method, verified = collect_markers(src_id, dst_id)
        res["method"] = method
        if not markers and method != "identity":
            res["state"] = "major_incompatible"
            res["detail"] = Msg("no_markers", src=src_id, dst=dst_id)
            return res
        if not verified and not opts.get("force"):
            res["state"] = "major_incompatible"
            res["detail"] = Msg("unverified_path", src=src_id, dst=dst_id)
            return res

        new_data, repl = apply_markers(data, markers)
        res["replacements"] = repl
        if repl == 0 and not opts.get("force"):
            res["state"] = "major_incompatible"
            res["detail"] = Msg("no_match")
            return res

        out_path = output_name(src_path, dst_id, "ztl", opts.get("out_dir"))
        with open(out_path, "wb") as f:
            f.write(new_data)
        res["out"] = out_path
        res["ok"] = True
        res["state"] = "done"
        res["detail"] = Msg("rewrote", n=repl, method=method, name=Path(out_path).name)
        if not opts.get("no_verify") and not verified:
            res["detail"] += Msg("rewrote_unverified")
        return res
    except Exception as e:
        res["state"] = "failure"; res["detail"] = Msg("exception", e=str(e)); return res


def export_goz(converted_path, dst_id):
    """GOZ 导出：把已转换的 ztl 打包为 .goz（GoZBrush 项目包），与转换同等级一键。"""
    import zipfile
    goz_path = output_name(converted_path, dst_id, "goz") if converted_path.endswith(".ztl") \
        else str(Path(converted_path).with_suffix(".goz"))
    try:
        with zipfile.ZipFile(goz_path, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(converted_path, arcname=Path(converted_path).name)
            z.writestr("GoZProject.txt",
                       "ZBrush GoZ Project\n"
                       f"target_version={dst_id}\n"
                       f"source={Path(converted_path).name}\n"
                       f"generated={datetime.now().isoformat()}\n")
        return {"ok": True, "out": goz_path, "detail": Msg("goz_done", name=Path(goz_path).name)}
    except Exception as e:
        return {"ok": False, "out": None, "detail": Msg("goz_fail", e=str(e))}


def max_span_report():
    """输出程序可跨越的最大代数与各层级关联说明。"""
    nodes = len(VERSIONS)
    consecutive = nodes - 1
    verified_pairs = [f"{k[0]}->{k[1]}" for k in DIRECT_MARKERS]
    lines = [
        tr("rep_title"),
        tr("rep_nodes", n=nodes),
        tr("rep_span", n=consecutive),
        tr("rep_verified", pairs=", ".join(verified_pairs) if verified_pairs else tr("rep_none")),
        "",
        tr("rep_logic"),
        tr("rep_1"), tr("rep_2"), tr("rep_3"), tr("rep_4"), tr("rep_4b"), tr("rep_5"),
        "",
        tr("rep_lim"),
        tr("rep_lim2"),
    ]
    return "\n".join(lines)


# ======================================================================
# 3. GUI（Tkinter，零外部依赖，保证 exe 自包含）
# ======================================================================
APP_VERSION = "1.5.0"
APP_ID = "ZBridge.Desktop.1"


# ---------- 设置（便携优先：exe 同目录可写就存这里，否则 %APPDATA%\ZBridge） ----------
def _app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def _settings_path():
    cand = os.path.join(_app_dir(), "zbridge_settings.json")
    try:
        if os.path.exists(cand):
            if os.access(cand, os.W_OK):
                return cand
        else:
            with open(cand, "a", encoding="utf-8"):
                pass
            os.remove(cand)
            return cand
    except OSError:
        pass
    base = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "ZBridge")
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "zbridge_settings.json")


class Settings:
    DEFAULTS = {"onboarded": False, "target": "2022", "out_mode": "same", "out_dir": "",
                "goz": False, "geometry": "", "lang": "auto"}

    def __init__(self):
        self.path = _settings_path()
        self.data = dict(self.DEFAULTS)
        try:
            with open(self.path, encoding="utf-8") as f:
                self.data.update(json.load(f))
        except (OSError, ValueError):
            pass

    def __getitem__(self, k):
        return self.data.get(k, self.DEFAULTS.get(k))

    def __setitem__(self, k, v):
        self.data[k] = v

    def save(self):
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
        except OSError:
            pass


# ---------- 文件信息（加入列表时即识别版本，提前告诉用户能不能转） ----------
def inspect_file(path):
    """返回 dict(ver_text, convertible, reason, size)。只读文件头，很快。"""
    info = {"ver_text": tr("ver_unknown"), "convertible": False, "reason": "", "size": 0}
    try:
        info["size"] = os.path.getsize(path)
        import ztl2022
        fmt, ver = ztl2022.file_format(path)
        if fmt is not None:
            kind = ztl2022.path_source_kind(path)
            vid = real_version_id(ver) or (kind if kind == "2024" else None)
            info["ver_text"] = f"ZBrush {vid or ver or '?'}" + (" · ZPR" if is_zpr(path) else "")
            if kind in ztl2022.SOURCES:
                info["convertible"] = True
            else:
                info["reason"] = tr("already_old") if fmt == ztl2022.FMT_2022 \
                    else tr("fmt_unsupported", fmt=fmt)
            return info
        with open(path, "rb") as f:
            head = f.read(4096)
        sid = detect_version(head)
        if sid:
            info["ver_text"] = tr("test_file", sid=sid)
            info["convertible"] = True
        else:
            info["reason"] = tr("not_ztl")
    except OSError as e:
        info["reason"] = tr("cannot_read", e=e.strerror or e)
    except Exception as e:          # 文件头损坏等：标为不可转换，不影响其他文件
        info["convertible"] = False
        info["reason"] = tr("header_bad", e=e)
    return info


def _work_area():
    """主显示器可用区域（去掉任务栏）→ (left, top, right, bottom)；拿不到时返回 None。"""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        rc = wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rc), 0):   # SPI_GETWORKAREA
            return rc.left, rc.top, rc.right, rc.bottom
    except Exception:
        pass
    return None


def _default_geometry(w, h):
    """首次启动：窗口不超过可用区域并居中，避免状态栏被任务栏压住（高缩放屏常见）。"""
    wa = _work_area()
    if not wa:
        return f"{w}x{h}"
    l, t, r, b = wa
    frame = 40                                   # 标题栏 + 边框的大致高度
    w = min(w, r - l - 16)
    h = min(h, b - t - frame - 16)
    return f"{w}x{h}+{l + (r - l - w) // 2}+{t + max(0, (b - t - h - frame) // 2)}"


def _visible_geometry(geo):
    """上次保存的窗口位置如果已不在任何显示器上（拔了副屏、改了分辨率），只保留大小，
    否则窗口会开在屏幕外"看不见"。"""
    import re
    m = re.fullmatch(r"(\d+)x(\d+)([+-]-?\d+)([+-]-?\d+)", geo or "")
    if not m:
        return geo
    w, h = int(m.group(1)), int(m.group(2))
    x, y = int(m.group(3).replace("+-", "-").lstrip("+")), int(m.group(4).replace("+-", "-").lstrip("+"))
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes
            u32 = ctypes.windll.user32
            u32.MonitorFromPoint.restype = ctypes.c_void_p
            u32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
            # 标题栏中点必须落在某个显示器上（MONITOR_DEFAULTTONULL = 0）
            if not u32.MonitorFromPoint(wintypes.POINT(x + w // 2, y + 15), 0):
                return f"{w}x{h}"
        except Exception:
            return f"{w}x{h}"
    return geo


def human_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def reveal_in_explorer(path):
    try:
        if os.path.isfile(path):
            import subprocess
            subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        elif os.path.isdir(path):
            os.startfile(path)
    except Exception:
        pass


# ---------- Windows 拖放（WM_DROPFILES，纯 ctypes，无第三方依赖） ----------
class _WinDrop:
    WM_DROPFILES = 0x0233
    GWLP_WNDPROC = -4

    def __init__(self, widget, callback):
        import ctypes
        from ctypes import wintypes
        self.ok = False
        if sys.platform != "win32":
            return
        u32, sh32 = ctypes.windll.user32, ctypes.windll.shell32
        LRESULT = ctypes.c_ssize_t
        WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT,
                                     wintypes.WPARAM, wintypes.LPARAM)
        u32.CallWindowProcW.restype = LRESULT
        u32.CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT,
                                        wintypes.WPARAM, wintypes.LPARAM]
        setlp = getattr(u32, "SetWindowLongPtrW", None) or u32.SetWindowLongW
        setlp.restype = ctypes.c_void_p
        setlp.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
        sh32.DragQueryFileW.restype = wintypes.UINT
        sh32.DragQueryFileW.argtypes = [ctypes.c_void_p, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT]
        sh32.DragFinish.argtypes = [ctypes.c_void_p]
        sh32.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
        u32.GetParent.restype = wintypes.HWND
        u32.GetParent.argtypes = [wintypes.HWND]
        u32.DefWindowProcW.restype = LRESULT
        u32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        self._old = None

        widget.update_idletasks()
        hwnd = u32.GetParent(widget.winfo_id()) or widget.winfo_id()

        def proc(h, msg, wp, lp):
            if msg == self.WM_DROPFILES:
                try:
                    n = sh32.DragQueryFileW(wp, 0xFFFFFFFF, None, 0)
                    files = []
                    for i in range(n):
                        ln = sh32.DragQueryFileW(wp, i, None, 0) + 1
                        buf = ctypes.create_unicode_buffer(ln)
                        sh32.DragQueryFileW(wp, i, buf, ln)
                        files.append(buf.value)
                    sh32.DragFinish(wp)
                    # 这里运行在 Tk 事件循环内部（Tcl 正持有锁、Python 已让出 GIL），
                    # 绝不能再调用任何 tkinter 方法（如 after），否则直接 Fatal Python error 闪退。
                    # 只把路径交给纯 Python 的回调（放进队列），由 _poll_events 在主循环里处理。
                    callback(files)
                except Exception:
                    pass
                return 0
            if not self._old:          # 子类化尚未完成时到达的消息交给默认处理
                return u32.DefWindowProcW(h, msg, wp, lp)
            return u32.CallWindowProcW(self._old, h, msg, wp, lp)

        self._proc = WNDPROC(proc)          # 保持引用，防止被回收
        sh32.DragAcceptFiles(hwnd, True)
        self._old = setlp(hwnd, self.GWLP_WNDPROC, ctypes.cast(self._proc, ctypes.c_void_p))
        self.hwnd = hwnd
        self.ok = bool(self._old)


class Theme:
    BG = "#0b1513"
    SIDEBAR = "#0e1b18"
    SURFACE = "#12211e"
    SURFACE2 = "#182b27"
    BORDER = "#223c36"
    TEXT = "#e3efec"
    SUB = "#93aaa4"
    MUTED = "#5f7872"
    TEAL = "#25c2b0"
    TEAL_D = "#1c9c8d"
    ORANGE = "#ff8a4c"
    VIOLET = "#8b7cff"
    RED = "#ff5d6c"
    GREEN = "#39d98a"
    YELLOW = "#f3c15a"
    INK = "#06120f"
    FONT = "Microsoft YaHei UI"
    MONO = "Consolas"


STATE_META = {
    "empty":              ("st_empty", Theme.MUTED),
    "in_progress":        ("st_in_progress", Theme.TEAL),
    "done":               ("st_done", Theme.GREEN),
    "partial":            ("st_partial", Theme.YELLOW),
    "failure":            ("st_failure", Theme.RED),
    "major_incompatible": ("st_major_incompatible", Theme.RED),
    "cancelled":          ("st_cancelled", Theme.YELLOW),
}

ROW_STATUS = {
    "ready":   ("row_ready", "ready"),
    "skip":    ("row_skip", "skip"),
    "queued":  ("row_queued", "queued"),
    "running": ("row_running", "running"),
    "done":    ("row_done", "done"),
    "failure": ("row_failure", "failure"),
    "major_incompatible": ("row_major_incompatible", "warn"),
    "empty":   ("row_empty", "skip"),
    "cancelled": ("row_cancelled", "skip"),
}


class ZBridgeApp:
    T = Theme

    def __init__(self, root, initial_files=()):
        self.root = root
        self.settings = Settings()
        self.scale = max(1.0, root.winfo_fpixels("1i") / 96.0)
        self.state = "empty"
        self.files = {}            # iid -> {"path", "info", "result"}
        self.worker = None
        self.cancel_flag = threading.Event()
        self.events = queue.Queue()
        self.pages = {}
        self.nav_items = {}
        self._last_summary = None
        self._log_entries = []
        self._lab_entries = []
        set_lang(self.settings["lang"])
        self._apply_font()

        root.title(tr("win_title"))
        root.configure(bg=self.T.BG)
        root.minsize(self.px(900), self.px(620))
        geo = _visible_geometry(self.settings["geometry"])
        root.geometry(geo if geo else _default_geometry(self.px(1060), self.px(720)))
        self._load_images()
        self._style()
        self._build()
        self._set_state("empty")
        self.log(Msg("started", v=APP_VERSION))
        root.protocol("WM_DELETE_WINDOW", self._on_close)
        root.after(60, self._poll_events)

        try:
            self.drop = _WinDrop(root, lambda files: self.events.put(("drop", files)))
        except Exception:
            self.drop = None
        if initial_files:
            root.after(100, lambda: self.add_files(initial_files))
        if not self.settings["onboarded"]:
            root.after(350, self.show_onboarding)

    # ------------------------------------------------------------------ 基础
    def px(self, n):
        return int(round(n * self.scale))

    def font(self, size=10, weight="normal", family=None):
        return (family or self.T.FONT, size, weight)

    def _load_images(self):
        self.img_logo = self.img_big = None
        try:
            self.img_logo = tk.PhotoImage(file=_resource(os.path.join("assets", "zbridge_64.png")))
            if self.scale < 1.4:
                self.img_logo = self.img_logo.subsample(2)   # 32px
            self.img_big = tk.PhotoImage(file=_resource(os.path.join("assets", "zbridge.png")))
            self.img_big_small = self.img_big.subsample(2)   # 128px
            self.root.iconphoto(True, self.img_big)
        except Exception:
            pass
        try:
            self.root.iconbitmap(default=_resource(os.path.join("assets", "zbridge.ico")))
        except Exception:
            pass

    def _style(self):
        T = self.T
        st = ttk.Style()
        st.theme_use("clam")
        st.configure(".", background=T.BG, foreground=T.TEXT, font=self.font(10),
                     bordercolor=T.BORDER, lightcolor=T.SURFACE, darkcolor=T.SURFACE,
                     troughcolor=T.SURFACE, focuscolor=T.TEAL)
        st.configure("Treeview", background=T.SURFACE, fieldbackground=T.SURFACE,
                     foreground=T.TEXT, rowheight=self.px(30), borderwidth=0,
                     font=self.font(10))
        st.map("Treeview", background=[("selected", T.SURFACE2)],
               foreground=[("selected", T.TEXT)])
        st.configure("Treeview.Heading", background=T.SIDEBAR, foreground=T.SUB,
                     font=self.font(9, "bold"), relief="flat", borderwidth=0,
                     padding=(self.px(8), self.px(6)))
        st.map("Treeview.Heading", background=[("active", T.SURFACE2)])
        st.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        st.configure("Vertical.TScrollbar", background=T.SURFACE2, troughcolor=T.SURFACE,
                     bordercolor=T.SURFACE, arrowcolor=T.SUB, gripcount=0, relief="flat")
        st.map("Vertical.TScrollbar", background=[("active", T.BORDER)])
        st.configure("Z.Horizontal.TProgressbar", background=T.TEAL, troughcolor=T.SURFACE2,
                     bordercolor=T.SURFACE2, lightcolor=T.TEAL, darkcolor=T.TEAL,
                     thickness=self.px(6))
        st.configure("TCombobox", fieldbackground=T.SURFACE2, background=T.SURFACE2,
                     foreground=T.TEXT, arrowcolor=T.SUB, bordercolor=T.BORDER,
                     selectbackground=T.SURFACE2, selectforeground=T.TEXT,
                     padding=self.px(4))
        st.map("TCombobox", fieldbackground=[("readonly", T.SURFACE2)],
               foreground=[("readonly", T.TEXT)])
        self.root.option_add("*TCombobox*Listbox.background", T.SURFACE2)
        self.root.option_add("*TCombobox*Listbox.foreground", T.TEXT)
        self.root.option_add("*TCombobox*Listbox.selectBackground", T.TEAL)
        self.root.option_add("*TCombobox*Listbox.selectForeground", T.INK)

    # ---- 小部件工厂 ----
    def button(self, parent, text, cmd, kind="primary", color=None, size=10, padx=16, pady=7):
        T = self.T
        if kind == "primary":
            bg, fg, abg = color or T.TEAL, T.INK, color or T.TEAL_D
            font = self.font(size, "bold")
        elif kind == "ghost":
            bg, fg, abg = T.SURFACE2, T.TEXT, T.BORDER
            font = self.font(size)
        else:  # link
            bg, fg, abg = parent["bg"], color or T.TEAL, parent["bg"]
            font = self.font(size)
        b = tk.Button(parent, text=text, command=cmd, bg=bg, fg=fg, font=font,
                      activebackground=abg, activeforeground=fg, relief="flat", bd=0,
                      cursor="hand2", padx=self.px(padx), pady=self.px(pady),
                      disabledforeground=T.MUTED, highlightthickness=0)
        hover = T.TEAL_D if (kind == "primary" and not color) else (T.BORDER if kind == "ghost" else None)
        if hover:
            b.bind("<Enter>", lambda e: b["state"] != "disabled" and b.configure(bg=hover))
            b.bind("<Leave>", lambda e: b.configure(bg=bg))
        b._base_bg = bg
        return b

    def card(self, parent, title=None, step=None, **pack):
        T = self.T
        outer = tk.Frame(parent, bg=T.BORDER)
        outer.pack(fill=pack.get("fill", "x"), expand=pack.get("expand", False),
                   side=pack.get("side", "top"), pady=pack.get("pady", (0, self.px(12))))
        inner = tk.Frame(outer, bg=T.SURFACE, padx=self.px(18), pady=self.px(14))
        inner.pack(fill="both", expand=True, padx=1, pady=1)
        if title:
            hd = tk.Frame(inner, bg=T.SURFACE)
            hd.pack(fill="x", pady=(0, self.px(10)))
            if step:
                tk.Label(hd, text=step, bg=T.TEAL, fg=T.INK, font=self.font(9, "bold"),
                         width=2).pack(side="left", padx=(0, self.px(8)))
            tk.Label(hd, text=title, bg=T.SURFACE, fg=T.TEXT,
                     font=self.font(11, "bold")).pack(side="left")
            inner.header = hd
        return inner

    def label(self, parent, text, color=None, size=10, weight="normal", **kw):
        return tk.Label(parent, text=text, bg=parent["bg"], fg=color or self.T.TEXT,
                        font=self.font(size, weight), **kw)

    # ------------------------------------------------------------------ 布局
    def _build(self):
        T = self.T
        # 头部
        head = tk.Frame(self.root, bg=T.SIDEBAR, height=self.px(60))
        head.pack(fill="x")
        head.pack_propagate(False)
        tk.Frame(self.root, bg=T.BORDER, height=1).pack(fill="x")
        left = tk.Frame(head, bg=T.SIDEBAR)
        left.pack(side="left", padx=self.px(18))
        if self.img_logo:
            tk.Label(left, image=self.img_logo, bg=T.SIDEBAR).pack(side="left", padx=(0, self.px(10)))
        tk.Label(left, text="ZBridge", bg=T.SIDEBAR, fg=T.TEXT,
                 font=self.font(15, "bold")).pack(side="left")
        tk.Label(left, text="  " + tr("subtitle"), bg=T.SIDEBAR, fg=T.SUB,
                 font=self.font(10)).pack(side="left", pady=(self.px(4), 0))
        right = tk.Frame(head, bg=T.SIDEBAR)
        right.pack(side="right", padx=self.px(14))
        tk.Label(right, text=f"v{APP_VERSION}", bg=T.SURFACE2, fg=T.SUB, font=self.font(9),
                 padx=self.px(8), pady=self.px(2)).pack(side="right", padx=(self.px(8), 0))
        self.button(right, tr("btn_guide"), self.show_onboarding, kind="ghost", size=9,
                    padx=10, pady=4).pack(side="right")
        names = [n for _, n in LANGS]
        self.var_lang = tk.StringVar(value=dict(LANGS)[get_lang()])
        cb = ttk.Combobox(right, textvariable=self.var_lang, values=names, state="readonly",
                          width=9, font=self.font(9))
        cb.pack(side="right", padx=(0, self.px(10)))
        cb.bind("<<ComboboxSelected>>", lambda e: self.set_language(
            next(c for c, n in LANGS if n == self.var_lang.get())))
        self.lang_combo = cb
        tk.Label(right, text="🌐", bg=T.SIDEBAR, fg=T.SUB, font=self.font(10)
                 ).pack(side="right", padx=(0, self.px(4)))

        body = tk.Frame(self.root, bg=T.BG)
        body.pack(fill="both", expand=True)

        # 侧边栏
        side = tk.Frame(body, bg=T.SIDEBAR, width=self.px(176))
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        tk.Frame(body, bg=T.BORDER, width=1).pack(side="left", fill="y")
        tk.Frame(side, bg=T.SIDEBAR, height=self.px(12)).pack()
        for key, icon in (("convert", "⇄"), ("lab", "◇"), ("log", "≡"), ("about", "ⓘ")):
            self._nav_item(side, key, icon, tr("nav_" + key))
        tip = tk.Label(side, text=tr("side_tip"), bg=T.SIDEBAR, fg=T.MUTED,
                       font=self.font(9), justify="left")
        tip.pack(side="bottom", anchor="w", padx=self.px(18), pady=self.px(16))

        # 内容区
        self.content = tk.Frame(body, bg=T.BG)
        self.content.pack(side="left", fill="both", expand=True)
        for key, builder in (("convert", self._page_convert), ("lab", self._page_lab),
                             ("log", self._page_log), ("about", self._page_about)):
            f = tk.Frame(self.content, bg=T.BG, padx=self.px(22), pady=self.px(18))
            builder(f)
            self.pages[key] = f

        # 状态栏
        tk.Frame(self.root, bg=T.BORDER, height=1).pack(fill="x", side="bottom")
        bar = tk.Frame(self.root, bg=T.SIDEBAR, height=self.px(30))
        bar.pack(fill="x", side="bottom", before=body)
        bar.pack_propagate(False)
        self.state_dot = tk.Label(bar, text="●", bg=T.SIDEBAR, fg=T.MUTED, font=self.font(9))
        self.state_dot.pack(side="left", padx=(self.px(14), self.px(4)))
        self.state_text = tk.Label(bar, text=tr("st_empty"), bg=T.SIDEBAR, fg=T.SUB, font=self.font(9))
        self.state_text.pack(side="left")
        self.status_msg = tk.Label(bar, text="", bg=T.SIDEBAR, fg=T.MUTED, font=self.font(9))
        self.status_msg.pack(side="left", padx=self.px(14))
        tk.Label(bar, text=tr("status_hint"), bg=T.SIDEBAR,
                 fg=T.MUTED, font=self.font(9)).pack(side="right", padx=self.px(14))

        self.show_page("convert")

    def _nav_item(self, parent, key, icon, text):
        T = self.T
        row = tk.Frame(parent, bg=T.SIDEBAR, cursor="hand2")
        row.pack(fill="x", pady=1)
        bar = tk.Frame(row, bg=T.SIDEBAR, width=self.px(3))
        bar.pack(side="left", fill="y")
        ic = tk.Label(row, text=icon, bg=T.SIDEBAR, fg=T.SUB, font=self.font(11), width=2)
        ic.pack(side="left", padx=(self.px(12), self.px(4)), pady=self.px(9))
        lb = tk.Label(row, text=text, bg=T.SIDEBAR, fg=T.SUB, font=self.font(10))
        lb.pack(side="left")
        badge = tk.Label(row, text="", bg=T.SIDEBAR, fg=T.INK, font=self.font(8, "bold"))
        badge.pack(side="right", padx=self.px(12))
        for w in (row, ic, lb, badge):
            w.bind("<Button-1>", lambda e, k=key: self.show_page(k))
            w.bind("<Enter>", lambda e, k=key: self._nav_hover(k, True))
            w.bind("<Leave>", lambda e, k=key: self._nav_hover(k, False))
        self.nav_items[key] = (row, bar, ic, lb, badge)

    def _nav_paint(self, key, active, hover=False):
        T = self.T
        row, bar, ic, lb, badge = self.nav_items[key]
        bg = T.SURFACE2 if active else (T.SURFACE if hover else T.SIDEBAR)
        for w in (row, ic, lb):
            w.configure(bg=bg)
        if not badge["text"]:
            badge.configure(bg=bg)
        bar.configure(bg=T.TEAL if active else bg)
        ic.configure(fg=T.TEAL if active else T.SUB)
        lb.configure(fg=T.TEXT if active else T.SUB,
                     font=self.font(10, "bold" if active else "normal"))

    def _nav_hover(self, key, on):
        self._nav_paint(key, key == self.current_page, on)

    def show_page(self, key):
        self.current_page = key
        for k, f in self.pages.items():
            f.pack_forget()
        self.pages[key].pack(fill="both", expand=True)
        for k in self.nav_items:
            self._nav_paint(k, k == key)
        if key == "log":
            self._set_badge("log", "")

    def _set_badge(self, key, text, color=None):
        row, bar, ic, lb, badge = self.nav_items[key]
        if text:
            badge.configure(text=f" {text} ", bg=color or self.T.RED)
        else:
            badge.configure(text="", bg=row["bg"])

    # ------------------------------------------------------------------ 转换页
    def _page_convert(self, page):
        T = self.T
        # 先占住底部（操作栏、选项卡片），列表区再吃剩余空间：窗口再矮也不会把按钮挤没
        act = tk.Frame(page, bg=T.BG)
        act.pack(fill="x", side="bottom")
        c2 = self.card(page, tr("card_target"), "2", side="bottom")
        # ① 文件
        c1 = self.card(page, tr("card_files"), "1", fill="both", expand=True)
        tools = tk.Frame(c1.header, bg=T.SURFACE)
        tools.pack(side="right")
        self.btn_clear = self.button(tools, tr("btn_clear"), self.clear_files, kind="ghost", size=9, padx=10, pady=4)
        self.btn_clear.pack(side="right", padx=(self.px(6), 0))
        self.btn_remove = self.button(tools, tr("btn_remove"), self.remove_selected, kind="ghost", size=9, padx=10, pady=4)
        self.btn_remove.pack(side="right", padx=(self.px(6), 0))
        self.btn_add_dir = self.button(tools, tr("btn_add_dir"), self.pick_folder, kind="ghost", size=9, padx=10, pady=4)
        self.btn_add_dir.pack(side="right", padx=(self.px(6), 0))
        self.btn_add = self.button(tools, tr("btn_add"), self.pick_files, size=9, padx=12, pady=4)
        self.btn_add.pack(side="right")

        self.detail = tk.Label(c1, text="", bg=T.SURFACE, fg=T.SUB, font=self.font(9),
                               anchor="w", justify="left", wraplength=self.px(700))
        self.detail.pack(fill="x", side="bottom", pady=(self.px(8), 0))
        c1.bind("<Configure>", lambda e: self.detail.configure(wraplength=max(200, e.width - self.px(40))))
        self.list_host = tk.Frame(c1, bg=T.SURFACE)
        self.list_host.pack(fill="both", expand=True)

        # 空状态：可点击的投放区
        self.dropzone = tk.Canvas(self.list_host, bg=T.SURFACE, highlightthickness=0,
                                  height=self.px(120), cursor="hand2")
        self.dropzone.bind("<Configure>", self._draw_dropzone)
        self.dropzone.bind("<Button-1>", lambda e: self.pick_files())

        # 文件表
        self.tree_wrap = tk.Frame(self.list_host, bg=T.SURFACE)
        cols = ("name", "ver", "size", "status")
        self.tree = ttk.Treeview(self.tree_wrap, columns=cols, show="headings", selectmode="extended", height=5)
        for c, w, anchor, stretch in (("name", 300, "w", True), ("ver", 150, "w", False),
                                      ("size", 90, "e", False), ("status", 130, "w", False)):
            self.tree.heading(c, text=tr("col_" + c), anchor=anchor)
            self.tree.column(c, width=self.px(w), anchor=anchor, stretch=stretch)
        for tag, col in (("ready", T.TEXT), ("skip", T.MUTED), ("queued", T.SUB),
                         ("running", T.TEAL), ("done", T.GREEN), ("failure", T.RED),
                         ("warn", T.YELLOW)):
            self.tree.tag_configure(tag, foreground=col)
        sb = ttk.Scrollbar(self.tree_wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>", self._on_double)
        self.tree.bind("<Delete>", lambda e: self.remove_selected())

        # ② 目标与输出
        r1 = tk.Frame(c2, bg=T.SURFACE)
        r1.pack(fill="x")
        self.label(r1, tr("convert_to"), T.SUB, 10).pack(side="left", padx=(0, self.px(10)))
        self.var_dst = tk.StringVar(value=self.settings["target"] if self.settings["target"] in ("2022", "2023", "2024", "2025") else "2022")
        self.seg_btns = {}
        seg = tk.Frame(r1, bg=T.BORDER)
        seg.pack(side="left")
        for vid in ("2022", "2023", "2024", "2025"):
            b = tk.Label(seg, text=f"ZBrush {vid}", font=self.font(10), padx=self.px(14),
                         pady=self.px(5), cursor="hand2")
            b.pack(side="left", padx=(0 if vid == "2022" else 1, 0))
            b.bind("<Button-1>", lambda e, v=vid: self._pick_target(v))
            self.seg_btns[vid] = b
        self._pick_target(self.var_dst.get())
        self.same_note = self.label(r1, tr("note_to2025" if self.var_dst.get() == "2025" else "same_format_note"),
                                    T.MUTED, 9, anchor="w", justify="left")
        self.same_note.pack(side="left", fill="x", expand=True, padx=(self.px(12), 0))
        self.same_note.bind("<Configure>", lambda e: self.same_note.configure(
            wraplength=max(self.px(120), e.width - self.px(2))))

        r2 = tk.Frame(c2, bg=T.SURFACE)
        r2.pack(fill="x", pady=(self.px(12), 0))
        self.label(r2, tr("output_to"), T.SUB, 10).pack(side="left", padx=(0, self.px(10)))
        self.var_out_mode = tk.StringVar(value=self.settings["out_mode"])
        self.var_out_dir = tk.StringVar(value=self.settings["out_dir"])
        for val, text in (("same", tr("out_same")), ("custom", tr("out_custom"))):
            tk.Radiobutton(r2, text=text, value=val, variable=self.var_out_mode,
                           command=self._on_out_mode, bg=T.SURFACE, fg=T.TEXT,
                           selectcolor=T.SURFACE2, activebackground=T.SURFACE,
                           activeforeground=T.TEXT, font=self.font(10),
                           highlightthickness=0, bd=0).pack(side="left", padx=(0, self.px(10)))
        self.out_dir_lbl = tk.Label(r2, textvariable=self.var_out_dir, bg=T.SURFACE2, fg=T.SUB,
                                    font=self.font(9), anchor="w", padx=self.px(8), pady=self.px(3))
        self.out_dir_btn = self.button(r2, tr("btn_browse"), self.pick_out_dir, kind="ghost", size=9, padx=10, pady=3)

        r3 = tk.Frame(c2, bg=T.SURFACE)
        r3.pack(fill="x", pady=(self.px(12), 0))
        self.var_goz = tk.BooleanVar(value=bool(self.settings["goz"]))
        self.var_force = tk.BooleanVar(value=False)
        tk.Checkbutton(r3, text=tr("chk_goz"), variable=self.var_goz, bg=T.SURFACE, fg=T.TEXT,
                       selectcolor=T.SURFACE2, activebackground=T.SURFACE, activeforeground=T.TEXT,
                       font=self.font(10), highlightthickness=0, bd=0).pack(side="left")
        tk.Checkbutton(r3, text=tr("chk_force"), variable=self.var_force,
                       bg=T.SURFACE, fg=T.ORANGE, selectcolor=T.SURFACE2, activebackground=T.SURFACE,
                       activeforeground=T.ORANGE, font=self.font(10), highlightthickness=0,
                       bd=0).pack(side="left", padx=(self.px(20), 0))
        self._on_out_mode()

        # 操作栏
        self.btn_go = self.button(act, tr("btn_go"), self.start_convert, size=12, padx=28, pady=9)
        self.btn_go.pack(side="right")
        self.btn_stop = self.button(act, tr("btn_stop"), self.cancel_convert, kind="ghost", padx=16, pady=9)
        self.btn_open = self.button(act, tr("btn_open_out"), self.open_output, kind="ghost", padx=14, pady=9)
        prog = tk.Frame(act, bg=T.BG)
        prog.pack(side="left", fill="x", expand=True, padx=(0, self.px(18)))
        self.prog_text = tk.Label(prog, text=tr("prog_hint"), bg=T.BG, fg=T.SUB,
                                  font=self.font(10), anchor="w")
        self.prog_text.pack(fill="x")
        self.progress = ttk.Progressbar(prog, style="Z.Horizontal.TProgressbar", maximum=1000)
        self.progress.pack(fill="x", pady=(self.px(6), 0))
        self._refresh_list_view()

    def _draw_dropzone(self, e=None):
        T = self.T
        c = self.dropzone
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        m = self.px(4)
        c.create_rectangle(m, m, w - m, h - m, outline=T.BORDER, dash=(6, 4), width=self.px(2))
        cy = h // 2
        if self.img_logo:
            c.create_image(w // 2, cy - self.px(30), image=self.img_logo)
        c.create_text(w // 2, cy + self.px(8), text=tr("drop_main"),
                      fill=T.TEXT, font=self.font(11, "bold"))
        c.create_text(w // 2, cy + self.px(32),
                      text=tr("drop_sub"),
                      fill=T.MUTED, font=self.font(9))

    def _refresh_list_view(self):
        has = bool(self.files)
        if has:
            self.dropzone.pack_forget()
            self.tree_wrap.pack(fill="both", expand=True)
        else:
            self.tree_wrap.pack_forget()
            self.dropzone.pack(fill="both", expand=True)
            self.detail.configure(text="")
        n_ok = sum(1 for f in self.files.values() if f["info"]["convertible"])
        running = self.worker is not None
        for b in (self.btn_remove, self.btn_clear):
            b.configure(state="normal" if has and not running else "disabled")
        for b in (self.btn_add, self.btn_add_dir):
            b.configure(state="disabled" if running else "normal")
        self.btn_go.configure(state="normal" if n_ok and not running else "disabled",
                              bg=self.btn_go._base_bg if n_ok and not running else self.T.SURFACE2)
        if not running:
            if not has:
                self.prog_text.configure(text=tr("prog_hint"), fg=self.T.SUB)
            elif self.state == "empty":
                skip = len(self.files) - n_ok
                msg = tr("n_files", n=len(self.files), ok=n_ok)
                if skip:
                    msg += tr("n_skip", n=skip)
                self.prog_text.configure(text=msg, fg=self.T.SUB)

    def _pick_target(self, vid):
        T = self.T
        self.var_dst.set(vid)
        for v, b in self.seg_btns.items():
            on = v == vid
            b.configure(bg=T.TEAL if on else T.SURFACE2, fg=T.INK if on else T.SUB,
                        font=self.font(10, "bold" if on else "normal"))
        self.settings["target"] = vid
        if getattr(self, "same_note", None) is not None:
            self.same_note.configure(text=tr("note_to2025" if vid == "2025" else "same_format_note"))

    def _on_out_mode(self):
        custom = self.var_out_mode.get() == "custom"
        if custom:
            if not self.var_out_dir.get():
                self.var_out_dir.set(tr("not_chosen"))
            self.out_dir_lbl.pack(side="left", fill="x", expand=True, padx=(0, self.px(6)))
            self.out_dir_btn.pack(side="left")
        else:
            self.out_dir_lbl.pack_forget()
            self.out_dir_btn.pack_forget()

    def pick_out_dir(self):
        d = filedialog.askdirectory(title=tr("dlg_out_dir"))
        if d:
            self.var_out_dir.set(os.path.normpath(d))

    def pick_files(self):
        if self.worker:
            return
        files = filedialog.askopenfilenames(title=tr("dlg_pick_files"),
                                            filetypes=[(tr("ft_ztl"), "*.ztl *.zpr"), (tr("ft_all"), "*.*")])
        if files:
            self.add_files(files)

    def pick_folder(self):
        if self.worker:
            return
        d = filedialog.askdirectory(title=tr("dlg_pick_folder"))
        if d:
            self.add_files([d])

    def add_files(self, paths):
        if self.worker:
            self.flash(tr("busy_add"))
            return
        found = []
        for p in paths:
            p = os.path.normpath(p)
            if os.path.isdir(p):
                for dp, _, fns in os.walk(p):
                    found += [os.path.join(dp, fn) for fn in sorted(fns) if fn.lower().endswith((".ztl", ".zpr"))]
            elif os.path.isfile(p):
                found.append(p)
        known = {f["path"].lower() for f in self.files.values()}
        added = 0
        for p in found:
            if p.lower() in known:
                continue
            known.add(p.lower())
            info = inspect_file(p)
            status = "ready" if info["convertible"] else "skip"
            text, tag = ROW_STATUS[status]
            iid = self.tree.insert("", "end", values=(os.path.basename(p), info["ver_text"],
                                                      human_size(info["size"]), tr(text)), tags=(tag,))
            self.files[iid] = {"path": p, "info": info, "result": None, "status": status}
            added += 1
        if paths and not found:
            self.flash(tr("no_ztl_found"))
        elif added:
            self.log(Msg("added_n", n=added))
            if self.state not in ("empty", "in_progress"):
                self._set_state("empty")
        self._refresh_list_view()
        self.show_page("convert")

    def remove_selected(self):
        if self.worker:
            return
        for iid in self.tree.selection():
            self.tree.delete(iid)
            self.files.pop(iid, None)
        self._refresh_list_view()

    def clear_files(self):
        if self.worker:
            return
        self.tree.delete(*self.tree.get_children())
        self.files.clear()
        self.progress["value"] = 0
        self._set_state("empty")
        self._refresh_list_view()

    def _on_select(self, e=None):
        sel = self.tree.selection()
        if not sel:
            self.detail.configure(text="")
            return
        f = self.files.get(sel[0])
        if not f:
            return
        r = f["result"]
        if r:
            txt = again(r["detail"])
            if r.get("goz"):
                txt += "  " + again(r["goz"])
            fg = {"done": self.T.GREEN}.get(r["state"], self.T.ORANGE)
            if r.get("out"):
                txt += tr("dbl_click_hint")
        elif f["info"]["reason"]:
            txt, fg = tr("skip_reason", r=f["info"]["reason"]), self.T.MUTED
        else:
            txt, fg = f["path"], self.T.SUB
        self.detail.configure(text=txt, fg=fg)

    def _on_double(self, e=None):
        sel = self.tree.selection()
        if sel and sel[0] in self.files:
            f = self.files[sel[0]]
            out = (f["result"] or {}).get("out")
            reveal_in_explorer(out if out and os.path.exists(out) else f["path"])

    def _out_dir(self):
        if self.var_out_mode.get() == "custom":
            d = self.var_out_dir.get()
            if not d or not os.path.isdir(d):
                return False
            return d
        return None

    def open_output(self):
        outs = [f["result"]["out"] for f in self.files.values()
                if f["result"] and f["result"].get("out")]
        if outs:
            reveal_in_explorer(outs[-1])

    # ---- 转换执行（后台线程 + 队列回主线程） ----
    def start_convert(self):
        if self.worker:
            return
        jobs = [(iid, f["path"]) for iid, f in self.files.items() if f["info"]["convertible"]]
        if not jobs:
            self.flash(tr("no_convertible"))
            return
        out_dir = self._out_dir()
        if out_dir is False:
            messagebox.showwarning(tr("mb_out_dir_t"), tr("mb_out_dir"))
            return
        if out_dir:
            seen, dup = set(), []
            for _, p in jobs:
                k = os.path.basename(p).lower()
                if k in seen and k not in dup:
                    dup.append(k)
                seen.add(k)
            if dup and not messagebox.askyesno(
                    tr("mb_dup_t"), tr("mb_dup", names="\n".join(dup[:10]) + ("\n…" if len(dup) > 10 else "")),
                    icon="warning"):
                return
        if self.var_force.get() and not messagebox.askyesno(
                tr("mb_force_t"), tr("mb_force"),
                icon="warning"):
            return
        self._persist()
        dst = self.var_dst.get()
        opts = {"force": self.var_force.get(), "out_dir": out_dir}
        goz = self.var_goz.get()
        self.cancel_flag.clear()
        for iid, f in self.files.items():
            f["result"] = None
            st = "queued" if f["info"]["convertible"] else "skip"
            self._row_status(iid, st)
        self.progress["value"] = 0
        self._set_state("in_progress")
        self._last_summary = None
        self.log(Msg("log_start", n=len(jobs), dst=dst) + (Msg("log_with_goz") if goz else ""))
        self.worker = threading.Thread(target=self._work, args=(jobs, dst, opts, goz), daemon=True)
        self.worker.start()
        self.btn_go.pack_forget()
        self.btn_open.pack_forget()
        self.btn_stop.configure(state="normal", text=tr("btn_stop"))
        self.btn_stop.pack(side="right")
        self._refresh_list_view()

    def _work(self, jobs, dst, opts, goz):
        n = len(jobs)
        stats = {"ok": 0, "fail": 0, "incompat": 0, "cancel": 0}
        try:
            for k, (iid, path) in enumerate(jobs):
                if self.cancel_flag.is_set():
                    stats["cancel"] += 1
                    self.events.put(("row", iid, "cancelled", None))
                    continue
                self.events.put(("start", iid, k, n))
                o = dict(opts)
                o["progress"] = lambda p, k=k: self.events.put(("progress", (k + max(0.0, min(1.0, p))) / n))
                try:
                    r = convert_file(path, dst, o)
                    if r["ok"] and goz:
                        g = export_goz(r["out"], dst)
                        r["goz"] = g["detail"]
                except Exception as e:
                    r = {"src": path, "dst": dst, "ok": False, "state": "failure",
                         "detail": Msg("exception", e=str(e)), "out": None}
                if r["ok"]:
                    stats["ok"] += 1
                elif r["state"] == "major_incompatible":
                    stats["incompat"] += 1
                else:
                    stats["fail"] += 1
                self.events.put(("row", iid, r["state"] if not r["ok"] else "done", r))
                self.events.put(("progress", (k + 1) / n))
        finally:
            # 无论如何都要通知主线程结束，否则界面会一直停在"转换中"
            self.events.put(("finish", stats, n))

    def _poll_events(self):
        try:
            while True:
                ev = self.events.get_nowait()
                kind = ev[0]
                if kind == "start":
                    _, iid, k, n = ev
                    self._row_status(iid, "running")
                    self.tree.see(iid)
                    self.prog_text.configure(text=tr("converting_k", k=k + 1, n=n, name=os.path.basename(self.files[iid]['path'])),
                                             fg=self.T.TEXT)
                elif kind == "progress":
                    self.progress["value"] = int(ev[1] * 1000)
                elif kind == "row":
                    _, iid, st, r = ev
                    if iid in self.files:
                        self.files[iid]["result"] = r
                        self._row_status(iid, st)
                        if r:
                            name = os.path.basename(self.files[iid]["path"])
                            m = Msg("name_detail", name=name, d=r["detail"])
                            if r.get("goz"):
                                m = m + "  " + r["goz"]
                            self.log(m,
                                     "ok" if r["ok"] else "err")
                        if self.tree.selection() and self.tree.selection()[0] == iid:
                            self._on_select()
                elif kind == "finish":
                    self._finish(*ev[1:])
                elif kind == "drop":
                    self.add_files(ev[1])
                elif kind == "lab":
                    self._lab(ev[1], ev[2])
        except queue.Empty:
            pass
        except Exception as e:      # 单个事件出错不能让轮询停掉
            try:
                self.log(Msg("event_error", e=str(e)), "err")
            except Exception:
                pass
        finally:
            self.root.after(60, self._poll_events)

    def _finish(self, stats, n):
        self.worker = None
        ok, bad = stats["ok"], stats["fail"] + stats["incompat"]
        if stats["cancel"]:
            st = "cancelled"
        elif ok == n:
            st = "done"
        elif ok:
            st = "partial"
        else:
            st = "major_incompatible" if stats["incompat"] and not stats["fail"] else "failure"
        self._set_state(st)
        self._last_summary = (stats, n, st)
        summary, fg, _ = self._summary_text()
        self.prog_text.configure(text=summary, fg=fg)
        self.log(self._summary_msg(), "ok" if st == "done" else "err")
        if bad:
            self._set_badge("log", str(bad))
        self.btn_stop.pack_forget()
        self.btn_go.configure(text=tr("btn_reconvert") if ok == n else tr("btn_retry"))
        self.btn_go.pack(side="right")
        if ok:
            self.btn_open.pack(side="right", padx=(0, self.px(8)))
        self._refresh_list_view()
        try:
            self.root.bell() if bad else None
        except Exception:
            pass

    def _summary_text(self):
        """按当前语言生成上次转换的汇总文字 → (text, color, all_ok)。"""
        stats, n, st = self._last_summary
        ok, bad = stats["ok"], stats["fail"] + stats["incompat"]
        text = self._summary_msg() + (tr("sum_see_why") if bad else "")
        fg = self.T.GREEN if st == "done" else self.T.YELLOW if ok else self.T.RED
        return text, fg, ok == n

    def _summary_msg(self):
        stats, n, st = self._last_summary
        parts = Msg("sum_ok", n=stats["ok"])
        for key, k in (("sum_incompat", "incompat"), ("sum_fail", "fail"), ("sum_skip", "cancel")):
            if stats[k]:
                parts = parts + Msg("sum_sep") + Msg(key, n=stats[k])
        return Msg("summary", parts=parts, n=n)

    def cancel_convert(self):
        if self.worker:
            self.cancel_flag.set()
            self.btn_stop.configure(text=tr("stopping"), state="disabled")
            self.flash(tr("stop_after"))

    def _row_status(self, iid, st):
        if iid not in self.files:
            return
        self.files[iid]["status"] = st
        text, tag = ROW_STATUS.get(st, (st, "skip"))
        vals = list(self.tree.item(iid, "values"))
        vals[3] = tr(text)
        self.tree.item(iid, values=vals, tags=(tag,))

    # ------------------------------------------------------------------ 实验室
    def _page_lab(self, page):
        T = self.T
        note = tk.Frame(page, bg="#2a2440", padx=self.px(14), pady=self.px(10))
        note.pack(fill="x", pady=(0, self.px(12)))
        tk.Label(note, text=tr("lab_badge"), bg=T.VIOLET, fg=T.INK, font=self.font(9, "bold"),
                 padx=self.px(6)).pack(side="left", padx=(0, self.px(10)))
        lab_note = tk.Label(note, text=tr("lab_note"), anchor="w",
                            bg="#2a2440", fg="#cfc8ff", font=self.font(9), wraplength=self.px(640),
                            justify="left")
        lab_note.pack(side="left", fill="x", expand=True)
        lab_note.bind("<Configure>", lambda e: lab_note.configure(wraplength=max(self.px(200), e.width - self.px(2))))

        row = tk.Frame(page, bg=T.BG)
        row.pack(fill="both", expand=True)
        c1 = self.card(row, tr("card_versions"), fill="y")
        c1.master.pack_configure(side="left", fill="y", padx=(0, self.px(12)), pady=0)
        grid = tk.Frame(c1, bg=T.SURFACE)
        grid.pack()
        self.jump_vars = {}
        for i, vid in enumerate(ORDER):
            v = tk.BooleanVar(value=True)
            self.jump_vars[vid] = v
            tk.Checkbutton(grid, text=vid, variable=v, bg=T.SURFACE, fg=T.TEXT,
                           selectcolor=T.SURFACE2, activebackground=T.SURFACE,
                           activeforeground=T.TEXT, font=self.font(9), highlightthickness=0,
                           bd=0, anchor="w", width=7).grid(row=i // 2, column=i % 2, sticky="w",
                                                           pady=self.px(1))
        btns = tk.Frame(c1, bg=T.SURFACE)
        btns.pack(fill="x", pady=(self.px(10), 0))
        self.button(btns, tr("btn_all"), lambda: [v.set(True) for v in self.jump_vars.values()],
                    kind="ghost", size=9, padx=10, pady=3).pack(side="left")
        self.button(btns, tr("btn_clear"), lambda: [v.set(False) for v in self.jump_vars.values()],
                    kind="ghost", size=9, padx=10, pady=3).pack(side="left", padx=self.px(6))

        c2 = self.card(row, tr("card_jump"), fill="both", expand=True)
        c2.master.pack_configure(side="left", pady=0)
        sel = tk.Frame(c2, bg=T.SURFACE)
        sel.pack(fill="x")
        self.var_cur = tk.StringVar(value="2025")
        self.var_tgt = tk.StringVar(value="2022")
        for lbl, var in ((tr("cur_ver"), self.var_cur), (tr("tgt_ver"), self.var_tgt)):
            self.label(sel, lbl, T.SUB, 10).pack(side="left", padx=(0, self.px(6)))
            ttk.Combobox(sel, textvariable=var, values=ORDER, state="readonly",
                         width=9, font=self.font(10)).pack(side="left", padx=(0, self.px(18)))
        bb = tk.Frame(c2, bg=T.SURFACE)
        bb.pack(fill="x", pady=self.px(12))
        self.button(bb, tr("btn_direct"), lambda: self._jump("direct"), color=T.VIOLET, size=10).pack(side="left")
        self.button(bb, tr("btn_random"), lambda: self._jump("random"), color=T.VIOLET, size=10).pack(side="left", padx=self.px(8))
        self.button(bb, tr("btn_plan"), lambda: self._jump("plan"), kind="ghost", size=10).pack(side="left")
        hint = self.label(c2, tr("lab_hint"), T.MUTED, 9, anchor="w", justify="left")
        hint.pack(anchor="w", fill="x")
        c2.bind("<Configure>", lambda e: hint.configure(wraplength=max(self.px(200), e.width - self.px(40))))
        self.jump_log = self._textbox(c2, height=10)

    def _textbox(self, parent, height=10):
        T = self.T
        wrap = tk.Frame(parent, bg=T.SURFACE2)
        wrap.pack(fill="both", expand=True, pady=(self.px(8), 0))
        t = tk.Text(wrap, bg=T.SURFACE2, fg=T.TEXT, relief="flat", height=height, wrap="word",
                    font=(T.MONO, 10), padx=self.px(10), pady=self.px(8), insertbackground=T.TEXT,
                    selectbackground=T.TEAL_D, bd=0, highlightthickness=0)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=t.yview)
        t.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        t.pack(side="left", fill="both", expand=True)
        t.tag_configure("ok", foreground=T.GREEN)
        t.tag_configure("err", foreground=T.ORANGE)
        t.tag_configure("ts", foreground=T.MUTED)
        t.configure(state="disabled")
        return t

    def _append(self, t, text, tag=None):
        t.configure(state="normal")
        t.insert("end", text, tag)
        t.see("end")
        t.configure(state="disabled")

    def _jump(self, mode):
        active = [vid for vid, v in self.jump_vars.items() if v.get()]
        cur = self.var_cur.get()
        if len(active) < 2:
            messagebox.showwarning(tr("card_versions"), tr("mb_versions"))
            return
        if mode == "random":
            pool = [x for x in active if x != cur]
            tgt = random.choice(pool)
            self.var_tgt.set(tgt)
        else:
            tgt = self.var_tgt.get()
        if cur == tgt:
            self._lab(Msg("lab_same", cur=cur))
            return
        if tgt not in active or cur not in active:
            self._lab(Msg("lab_not_in", cur=cur, tgt=tgt), "err")
            return
        markers, method, verified = collect_markers(cur, tgt)
        self._lab(Msg("lab_plan", cur=cur, tgt=tgt, method=method, n=len(markers),
                      v=Msg("verified") if verified else Msg("unverified")),
                  "ok" if verified else "err")
        first = next((f["path"] for f in self.files.values()), None)
        if mode != "plan" and first:
            opts = {"force": self.var_force.get()}

            def run():   # 后台线程：不碰 tkinter，结果交给 _poll_events 显示
                r = convert_file(first, tgt, opts)
                self.events.put(("lab", Msg("lab_run", name=os.path.basename(first), tgt=tgt, d=r['detail']),
                                 "ok" if r["ok"] else "err"))
            threading.Thread(target=run, daemon=True).start()

    # ------------------------------------------------------------------ 日志页
    def _page_log(self, page):
        T = self.T
        c = self.card(page, tr("card_log"), fill="both", expand=True)
        tools = tk.Frame(c.header, bg=T.SURFACE)
        tools.pack(side="right")
        self.button(tools, tr("btn_clear"), self._clear_log, kind="ghost", size=9, padx=10, pady=4).pack(side="right", padx=(self.px(6), 0))
        self.button(tools, tr("btn_save_log"), self._save_log, kind="ghost", size=9, padx=10, pady=4).pack(side="right", padx=(self.px(6), 0))
        self.button(tools, tr("btn_copy_all"), self._copy_log, kind="ghost", size=9, padx=10, pady=4).pack(side="right")
        self.log_box = self._textbox(c, height=20)

    def log(self, msg, tag=None):
        """msg 用 Msg 时，切换语言后会按新语言重绘。"""
        ts = datetime.now().strftime("%H:%M:%S")
        self._log_entries.append((ts, msg, tag))
        if hasattr(self, "log_box"):
            self._write_log(ts, msg, tag)

    def _write_log(self, ts, msg, tag):
        self._append(self.log_box, f"{ts}  ", "ts")
        self._append(self.log_box, again(msg) + "\n", tag)

    def _lab(self, msg, tag=None):
        self._lab_entries.append((msg, tag))
        self._append(self.jump_log, again(msg), tag)

    def _copy_log(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.log_box.get("1.0", "end-1c"))
        self.flash(tr("log_copied"))

    def _save_log(self):
        p = filedialog.asksaveasfilename(title=tr("dlg_save_log"), defaultextension=".txt",
                                         initialfile=f"zbridge_{datetime.now():%Y%m%d_%H%M%S}.log.txt",
                                         filetypes=[(tr("ft_txt"), "*.txt")])
        if p:
            try:
                with open(p, "w", encoding="utf-8") as f:
                    f.write(self.log_box.get("1.0", "end-1c"))
                self.flash(tr("log_saved"))
            except OSError as e:
                messagebox.showerror(tr("dlg_save_log"), tr("save_failed", e=e.strerror or e))

    def _clear_log(self):
        self._log_entries.clear()
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

    # ------------------------------------------------------------------ 关于页
    def _page_about(self, page):
        T = self.T
        top = tk.Frame(page, bg=T.BG)
        top.pack(fill="x", pady=(0, self.px(12)))
        if getattr(self, "img_big_small", None):
            tk.Label(top, image=self.img_big_small, bg=T.BG).pack(side="left", padx=(0, self.px(18)))
        info = tk.Frame(top, bg=T.BG)
        info.pack(side="left", fill="x")
        self.label(info, "ZBridge", T.TEXT, 20, "bold").pack(anchor="w")
        self.label(info, tr("about_ver", v=APP_VERSION), T.SUB, 10).pack(anchor="w")
        self.label(info, tr("about_icon"), T.MUTED, 9, justify="left", wraplength=self.px(520)
                   ).pack(anchor="w", pady=(self.px(6), 0))

        c = self.card(page, tr("card_can"))
        can_lbls = []
        for key, col in (("can_1", T.GREEN), ("can_2", T.GREEN), ("can_3", T.GREEN), ("can_4", T.MUTED)):
            lb = self.label(c, tr(key), col, 10, anchor="w", justify="left")
            lb.pack(anchor="w", fill="x", pady=self.px(2))
            can_lbls.append(lb)
        c.bind("<Configure>", lambda e: [lb.configure(wraplength=max(self.px(200), e.width - self.px(40)))
                                         for lb in can_lbls])

        c2 = self.card(page, tr("card_cli"), fill="both", expand=True)
        txt = self._textbox(c2, height=8)
        self._append(txt, tr("cli_help", path=self.settings.path))
        self._append(txt, max_span_report() + "\n")
        self._append(txt, tr("credit"), "ts")
        txt.see("1.0")

    # ------------------------------------------------------------------ 引导
    @property
    def ONBOARD_STEPS(self):
        return tuple((tr(f"onb_t{i}"), tr(f"onb_b{i}"), None if i == 0 else "convert") for i in range(4))

    def show_onboarding(self):
        T = self.T
        if getattr(self, "_onb", None) and self._onb.winfo_exists():
            self._onb.lift()
            return
        self.show_page("convert")
        win = tk.Toplevel(self.root)
        self._onb = win
        win.title(tr("onb_title"))
        win.configure(bg=T.SURFACE)
        win.transient(self.root)
        win.resizable(False, False)
        W, H = self.px(600 if get_lang() == "zh" else 640), self.px(450)
        self.root.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - W) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - H) // 2
        win.geometry(f"{W}x{H}+{max(0, x)}+{max(0, y)}")
        try:
            win.iconbitmap(_resource(os.path.join("assets", "zbridge.ico")))
        except Exception:
            pass

        tk.Frame(win, bg=T.TEAL, height=self.px(4)).pack(fill="x")
        body = tk.Frame(win, bg=T.SURFACE, padx=self.px(36), pady=self.px(24))
        body.pack(fill="both", expand=True)
        art = tk.Label(body, bg=T.SURFACE)
        art.pack(pady=(0, self.px(10)))
        title = tk.Label(body, bg=T.SURFACE, fg=T.TEXT, font=self.font(16, "bold"))
        title.pack()
        text = tk.Label(body, bg=T.SURFACE, fg=T.SUB, font=self.font(10), justify="center",
                        wraplength=W - self.px(80))
        text.pack(pady=(self.px(12), 0))

        foot = tk.Frame(win, bg=T.SIDEBAR, padx=self.px(20), pady=self.px(12))
        foot.pack(fill="x", side="bottom")
        dots = tk.Frame(foot, bg=T.SIDEBAR)
        dots.pack(side="left")
        dot_lbls = [tk.Label(dots, text="●", bg=T.SIDEBAR, font=self.font(9)) for _ in self.ONBOARD_STEPS]
        for d in dot_lbls:
            d.pack(side="left", padx=self.px(2))
        b_next = self.button(foot, tr("btn_next"), None, size=10, padx=18, pady=5)
        b_next.pack(side="right")
        b_prev = self.button(foot, tr("btn_prev"), None, kind="ghost", size=10, padx=14, pady=5)
        b_prev.pack(side="right", padx=self.px(8))
        b_skip = self.button(foot, tr("btn_skip"), None, kind="link", color=T.MUTED, size=9, padx=6, pady=5)
        b_skip.pack(side="right")

        step = {"i": 0}
        nums = ("", "1", "2", "3")

        def render():
            i = step["i"]
            t, body_txt, _ = self.ONBOARD_STEPS[i]
            title.configure(text=t)
            text.configure(text=body_txt)
            if i == 0 and getattr(self, "img_big_small", None):
                art.configure(image=self.img_big_small, text="", width=0, height=0)
            else:
                art.configure(image="", text=nums[i], bg=T.TEAL, fg=T.INK, font=self.font(22, "bold"),
                              width=3, height=1)
            if i == 0:
                art.configure(bg=T.SURFACE)
            for k, d in enumerate(dot_lbls):
                d.configure(fg=T.TEAL if k == i else T.BORDER)
            last = i == len(self.ONBOARD_STEPS) - 1
            b_next.configure(text=tr("btn_start_use") if last else tr("btn_next"))
            b_prev.configure(state="normal" if i else "disabled")
            self._coach(i)

        def go(d):
            step["i"] = max(0, min(len(self.ONBOARD_STEPS) - 1, step["i"] + d))
            render()

        def done():
            self.settings["onboarded"] = True
            self.settings.save()
            self._coach(None)
            win.destroy()
            self.btn_add.focus_set()

        b_next.configure(command=lambda: done() if step["i"] == len(self.ONBOARD_STEPS) - 1 else go(1))
        b_prev.configure(command=lambda: go(-1))
        b_skip.configure(command=done)
        win.protocol("WM_DELETE_WINDOW", done)
        win.bind("<Right>", lambda e: go(1))
        win.bind("<Left>", lambda e: go(-1))
        win.bind("<Return>", lambda e: b_next.invoke())
        win.bind("<Escape>", lambda e: done())
        render()
        win.grab_set()
        win.focus_set()

    def _coach(self, i):
        """引导时在主窗口里高亮对应控件。"""
        T = self.T
        targets = {1: [self.btn_add, self.btn_add_dir], 2: list(self.seg_btns.values()), 3: [self.btn_go]}
        for w in getattr(self, "_coached", []):
            try:
                w.configure(highlightthickness=0)
            except tk.TclError:
                pass
        self._coached = targets.get(i, []) if i is not None else []
        for w in self._coached:
            w.configure(highlightthickness=self.px(2), highlightbackground=T.ORANGE,
                        highlightcolor=T.ORANGE)

    # ------------------------------------------------------------------ 状态
    def _set_state(self, st):
        self.state = st
        text, col = STATE_META.get(st, (st, self.T.MUTED))
        self.state_dot.configure(fg=col)
        self.state_text.configure(text=tr(text), fg=col if st != "empty" else self.T.SUB)
        self.progress.configure(style="Z.Horizontal.TProgressbar")

    def flash(self, msg, ms=3500):
        self.status_msg.configure(text=msg, fg=self.T.YELLOW)
        if getattr(self, "_flash_job", None):
            self.root.after_cancel(self._flash_job)
        self._flash_job = self.root.after(ms, lambda: self.status_msg.configure(text=""))

    def _persist(self):
        self.settings["out_mode"] = self.var_out_mode.get()
        d = self.var_out_dir.get()
        self.settings["out_dir"] = d if os.path.isdir(d) else ""
        self.settings["goz"] = bool(self.var_goz.get())
        try:
            if self.root.state() == "normal":
                self.settings["geometry"] = self.root.geometry()
        except tk.TclError:
            pass
        self.settings.save()

    # ------------------------------------------------------------------ 语言
    def _apply_font(self):
        """按当前语言挑一个系统里有的界面字体。"""
        try:
            import tkinter.font as tkfont
            have = set(tkfont.families(self.root))
        except Exception:
            have = set()
        for fam in FONTS.get(get_lang(), ()):
            if fam in have:
                self.T.FONT = fam
                return
        self.T.FONT = "Microsoft YaHei UI"

    def set_language(self, code):
        """切换界面语言：保存设置后就地重建界面，保留文件列表、转换结果和日志。"""
        if code == get_lang():
            return
        if self.worker:
            self.var_lang.set(dict(LANGS)[get_lang()])
            self.flash(tr("lang_busy"))
            return
        self._persist()
        self.settings["lang"] = code
        self.settings.save()
        snap = {
            "files": list(self.files.values()),
            "page": self.current_page,
            "state": self.state,
            "progress": self.progress["value"],
            "force": self.var_force.get(),
            "dst": self.var_dst.get(),
            "lab_sel": {k: v.get() for k, v in self.jump_vars.items()},
            "cur": self.var_cur.get(), "tgt": self.var_tgt.get(),
            "badge": self.nav_items["log"][4]["text"].strip(),
        }
        onb_open = bool(getattr(self, "_onb", None) and self._onb.winfo_exists())
        if onb_open:
            try:
                self._onb.grab_release()
                self._onb.destroy()
            except tk.TclError:
                pass
        self._coached = []
        set_lang(code)
        self._apply_font()
        for w in self.root.winfo_children():
            w.destroy()
        self.pages, self.nav_items, self.files = {}, {}, {}
        self.root.title(tr("win_title"))
        self._style()
        self._build()
        # 恢复状态
        self.var_force.set(snap["force"])
        self._pick_target(snap["dst"])
        for k, v in snap["lab_sel"].items():
            self.jump_vars[k].set(v)
        self.var_cur.set(snap["cur"]); self.var_tgt.set(snap["tgt"])
        for f in snap["files"]:
            info = inspect_file(f["path"])       # 重新识别，原因/版本文字换成新语言
            st = f.get("status") or ("ready" if info["convertible"] else "skip")
            text, tag = ROW_STATUS.get(st, (st, "skip"))
            iid = self.tree.insert("", "end", values=(os.path.basename(f["path"]), info["ver_text"],
                                                      human_size(info["size"]), tr(text)), tags=(tag,))
            self.files[iid] = {"path": f["path"], "info": info, "result": f["result"], "status": st}
        for ts, m, tag in self._log_entries:
            self._write_log(ts, m, tag)
        for m, tag in self._lab_entries:
            self._append(self.jump_log, again(m), tag)
        self.log(Msg("lang_switched_to", name=dict(LANGS)[code]))
        self._set_state(snap["state"])
        self.progress["value"] = snap["progress"]
        if self._last_summary:
            msg, fg, all_ok = self._summary_text()
            self.btn_go.configure(text=tr("btn_reconvert") if all_ok else tr("btn_retry"))
            if any(f["result"] and f["result"].get("out") for f in self.files.values()):
                self.btn_open.pack(side="right", padx=(0, self.px(8)))
        self._refresh_list_view()
        if self._last_summary:
            msg, fg, _ = self._summary_text()
            self.prog_text.configure(text=msg, fg=fg)
        if snap["badge"]:
            self._set_badge("log", snap["badge"])
        self.show_page(snap["page"])
        if onb_open:
            self.root.after(50, self.show_onboarding)

    def _on_close(self):
        if self.worker and not messagebox.askyesno(tr("mb_quit_t"), tr("mb_quit")):
            return
        self._persist()
        self.root.destroy()


def _enable_hidpi():
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:
        pass
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _selftest():
    """无界面自检：验证冻结后的 exe 引擎可用（含检测/转换/报告）。"""
    print(tr("selftest_nodes", n=len(VERSIONS)))
    data = b"HEADER ZBrush 2025 REV 1009 REC92 mesh REV 1009 end"
    open("_selftest.ztl", "wb").write(data)
    r = convert_file("_selftest.ztl", "2022", {})
    print(tr("selftest_conv", st=r["state"], n=r["replacements"], out=r["out"]))
    if r["ok"]:
        got = open(r["out"], "rb").read()
        print(tr("selftest_check", a=b"REV 1008" in got, b=b"Brush 2025" not in got))
    r2 = convert_file("_selftest.ztl", "2018", {})
    print(tr("selftest_block", st=r2["state"]))
    print(tr("selftest_report"))
    print(max_span_report())
    for f in ("_selftest.ztl", r.get("out") or ""):
        if f and os.path.isfile(f):
            os.remove(f)


def verify_all_jumps(workdir=None):
    """
    全覆盖验证：对注册表全部 N×N 有序版本对逐一跑引擎决策 + 实际改写 + 回读自检。
    返回 (matrix, report_text)。
      - 每个单元格记录：method(direct/chain/identity)、verified、无强制时是否拦截、
        强制改写后回读检测是否一致(consistent)、改写处数。
    说明：这是"每一对跳转的可能性"的完整、可复现验证；其中仅 DIRECT_MARKERS 内的
    直跳对为 ZBrush 保真度已验证，其余在未补全真实标记前被安全闸门拦截（需 --force 才放行）。
    """
    import tempfile, shutil, csv
    wd = workdir or tempfile.mkdtemp(prefix="zbridge_verify_")
    matrix = {}
    for src in ORDER:
        for dst in ORDER:
            if src == dst:
                matrix[(src, dst)] = {"method": "identity", "verified": True,
                                      "intercept": False, "consistent": True, "replacements": 0}
                continue
            markers, method, verified = collect_markers(src, dst)
            # 无强制（真实安全）行为：未验证则被安全闸门拦截
            intercept = (not verified)
            # 构造该版本的合成 ZTL（含其 header_token），强制改写后回读自检
            f = os.path.join(wd, f"{src}.ztl")
            with open(f, "wb") as fh:
                fh.write(b"ZTLHEAD " + BY_ID[src]["header_token"] + b" REVx mesh END")
            r = convert_file(f, dst, {"force": True, "no_verify": True})
            consistent = False
            repl = 0
            if r["ok"]:
                with open(r["out"], "rb") as fh:
                    data2 = fh.read()
                consistent = (detect_version(data2) == dst)
                repl = r["replacements"]
            matrix[(src, dst)] = {"method": method, "verified": verified,
                                  "intercept": intercept, "consistent": consistent,
                                  "replacements": repl}

    # ---- 汇总 ----
    n = len(ORDER)
    verified_pairs = [(s, d) for (s, d), v in matrix.items()
                      if v["verified"] and s != d]
    intercept_pairs = [(s, d) for (s, d), v in matrix.items()
                       if v["intercept"] and s != d]
    inconsistent = [(s, d) for (s, d), v in matrix.items()
                    if s != d and not v["consistent"]]
    lines = []
    lines.append(tr("va_title"))
    lines.append(tr("va_counts", n=n, nn=n * n, pairs=n * n - n))
    lines.append(tr("va_verified", k=len(verified_pairs),
                    pairs=", ".join(f"{s}->{d}" for s, d in verified_pairs) or tr("rep_none")))
    lines.append(tr("va_blocked", k=len(intercept_pairs)))
    lines.append(tr("va_bad", k=len(inconsistent),
                    tail=tr("va_check") if inconsistent else "  (all consistent [OK])"))
    lines.append("")
    # 网格图：行=源, 列=目标
    lines.append(tr("va_legend"))
    header = "src\\dst " + "".join(f"{d:>4}" for d in ORDER)
    lines.append(header)
    for s in ORDER:
        row = []
        for d in ORDER:
            if s == d:
                row.append("  . ")
            else:
                v = matrix[(s, d)]
                sym = "  V " if v["verified"] else ("  ! " if v["consistent"] else "  ? ")
                row.append(sym)
        lines.append(f"{s:>7}" + "".join(row))
    lines.append("")
    lines.append(tr("va_detail"))
    for s in ORDER:
        for d in ORDER:
            if s == d:
                continue
            v = matrix[(s, d)]
            tag = "V" if v["verified"] else ("!" if v["consistent"] else "?")
            lines.append(f"  {s:>6} -> {d:<6} [{tag}] method={v['method']:<7} "
                         f"consistent={str(v['consistent']):<5} repl={v['replacements']}")

    # 写 CSV（便于在表格软件核对）
    csv_path = os.path.join(wd, "verify_matrix.csv")
    try:
        with open(csv_path, "w", newline="", encoding="utf-8-sig") as cf:
            w = csv.writer(cf)
            w.writerow(["src", "dst", "method", "verified", "intercept_without_force",
                       "consistent_after_force", "replacements"])
            for s in ORDER:
                for d in ORDER:
                    v = matrix[(s, d)]
                    w.writerow([s, d, v["method"], v["verified"], v["intercept"],
                               v["consistent"], v["replacements"]])
    except Exception:
        csv_path = None
    if workdir is None:
        shutil.rmtree(wd, ignore_errors=True)
    return matrix, "\n".join(lines), csv_path


def _cli_convert(args):
    """ZBridge.exe --convert 文件1 [文件2 ...] [--to 2022] [--force] [--out 输出文件夹]
    文件可以是 .ztl 或 .zpr（ZPR 只转保存时正在用的工具，输出 <项目名>_to2022.ztl）。
    无控制台（窗口版 exe）时，结果写入当前目录的 zbridge_cli.log。返回码：0 全部成功，1 有失败。"""
    dst = "2022"; force = False; files = []; out_dir = None
    it = iter(args)
    for a in it:
        if a == "--to":
            dst = next(it, dst)
        elif a == "--out":
            out_dir = next(it, None)
        elif a == "--force":
            force = True
        else:
            files.append(a)
    if out_dir:
        try:
            os.makedirs(out_dir, exist_ok=True)     # --out 指定的文件夹不存在时自动建
        except OSError:
            pass
    lines = []
    ok = 0
    for fp in files:
        r = convert_file(fp, dst, {"force": force, "out_dir": out_dir})
        ok += 1 if r["ok"] else 0
        lines.append(f"[{r['state']}] {fp} -> {r.get('out') or '-'} | {r['detail']}")
    lines.append(tr("cli_done", ok=ok, n=len(files)))
    text = "\n".join(lines)
    if sys.stdout is not None:
        try:
            print(text)
        except Exception:
            pass
    else:
        with open("zbridge_cli.log", "a", encoding="utf-8") as f:
            f.write(datetime.now().isoformat() + "\n" + text + "\n")
    return 0 if ok == len(files) and files else 1


def main():
    args = sys.argv[1:]
    # CLI 模式下的控制台编码防御：中文 Windows 默认 GBK，凡非 GBK 字符(如 → ✓)会崩。
    if args and args[0] in ("--report", "-r", "--selftest", "-t", "--verify-all", "-v", "--convert", "-c"):
        try:
            if sys.stdout is not None and hasattr(sys.stdout, "reconfigure"):
                sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
        try:
            set_lang(Settings()["lang"])
        except Exception:
            pass
        if args[0] in ("--report", "-r"):
            print(max_span_report())
            return
        if args[0] in ("--selftest", "-t"):
            _selftest()
            return
        if args[0] in ("--verify-all", "-v"):
            _, report, _ = verify_all_jumps()
            print(report)
            sys.exit(0)
        sys.exit(_cli_convert(args[1:]))

    # 其余参数视为要打开的文件 / 文件夹（把 .ztl 拖到 exe 或桌面快捷方式上即走这里）
    initial = [a for a in args if os.path.exists(a)]
    _enable_hidpi()
    root = tk.Tk()
    ZBridgeApp(root, initial)
    root.mainloop()


if __name__ == "__main__":
    main()
