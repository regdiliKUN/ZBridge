# -*- coding: utf-8 -*-
"""ZBridge 界面语言表（简体中文 / English / 日本語）。

用法：
    from zb_i18n import tr, set_lang, get_lang, LANGS
    tr("key", name=...)      # 按当前语言取文本并 format
语言代码："zh" / "en" / "ja"；"" 或 "auto" 表示跟随系统。
缺某语言的条目时回退到英文，再回退到中文。
"""
import sys

LANGS = (("zh", "简体中文"), ("en", "English"), ("ja", "日本語"))
_CODES = [c for c, _ in LANGS]
_cur = "zh"


def system_lang():
    """系统界面语言 → zh / ja / en。"""
    try:
        if sys.platform == "win32":
            import ctypes
            lid = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
            return {0x04: "zh", 0x11: "ja"}.get(lid, "en")
        import locale
        loc = (locale.getlocale()[0] or "").lower()
        return "zh" if loc.startswith("zh") else "ja" if loc.startswith("ja") else "en"
    except Exception:
        return "en"


def resolve(code):
    return code if code in _CODES else system_lang()


def set_lang(code):
    global _cur
    _cur = resolve(code)
    return _cur


def get_lang():
    return _cur


def tr(key, **kw):
    e = S.get(key)
    if e is None:
        s = key
    else:
        s = e.get(_cur) or e.get("en") or e.get("zh") or key
    if kw:
        try:
            s = s.format(**kw)
        except (KeyError, IndexError, ValueError):
            pass
    return s


class Msg(str):
    """可重绘的多语言消息：本身就是当前语言渲染好的字符串（与旧代码完全兼容），
    同时记住 key 和参数，切换语言后用 .again() 按新语言重新生成。
    参数值也可以是 Msg（嵌套消息会一起重绘）。用 + 拼接仍得到 Msg。"""

    def __new__(cls, key=None, _parts=None, **kw):
        parts = list(_parts) if _parts is not None else [(key, kw)]
        obj = str.__new__(cls, _render(parts))
        obj.parts = parts
        return obj

    @classmethod
    def raw(cls, text):
        return cls(_parts=[(None, {"s": str(text)})])

    def again(self):
        return Msg(_parts=self.parts)

    def __add__(self, other):
        if not isinstance(other, str):
            return NotImplemented
        return Msg(_parts=self.parts + _as_parts(other))

    def __radd__(self, other):
        if not isinstance(other, str):
            return NotImplemented
        return Msg(_parts=_as_parts(other) + self.parts)


def _as_parts(x):
    return list(x.parts) if isinstance(x, Msg) else [(None, {"s": str(x)})]


def _render(parts):
    out = []
    for key, kw in parts:
        if key is None:
            out.append(kw["s"])
        else:
            out.append(tr(key, **{k: (v.again() if isinstance(v, Msg) else v) for k, v in kw.items()}))
    return "".join(out)


def again(x):
    """Msg 按当前语言重绘；普通字符串原样返回。"""
    return x.again() if isinstance(x, Msg) else x


# ztl2022.py（转换引擎，不改动）抛出的中文报错 → 多语言。正则按原文写，未命中的原样显示。
import re as _re  # noqa: E402
ENGINE_ERRORS = [
    (r"template is not a 2022-format file", "err_template"),
    (r"不是 ZBrush 2025 及以后版本保存的 ZTL（格式号不是 1009）", "err_not_2025"),
    (r"文件顶层结构异常：(?P<d>.*)", "err_top"),
    (r"网格块 @(?P<at>[0-9a-f]+) 缺少结束标记", "err_mesh_noend"),
    (r"网格块 @(?P<at>[0-9a-f]+) 的 0x16C 字段不符合预期：(?P<hex>.*)", "err_mesh_16c"),
    (r"网格块 @(?P<at>[0-9a-f]+) 找不到附属数据块", "err_mesh_noaux"),
    (r"网格块 @(?P<at>[0-9a-f]+) 含无法识别的嵌套结构", "err_mesh_nested"),
    (r"网格块 @(?P<at>[0-9a-f]+) 附属数据前缺少标志字节", "err_mesh_noflag"),
    (r"网格块 @(?P<at>[0-9a-f]+) 尾部字段非零", "err_mesh_tail"),
    (r"网格块 @(?P<at>[0-9a-f]+) 标志区非零", "err_mesh_flags"),
    (r"没有找到网格数据块", "err_no_mesh"),
    (r"网格块 @(?P<at>[0-9a-f]+) 的附属数据排布无法识别", "err_mesh_layout"),
    (r"网格块 @(?P<at>[0-9a-f]+) 在 2022 没有的槽位上有数据", "err_mesh_newslot"),
    (r"不是 ZBrush 2025 及以后版本保存的 ZPR（格式号不是 1009）", "err_zpr_not_2025"),
    (r"不是 ZPR 项目文件", "err_zpr_not_zpr"),
    (r"不是 ZBrush 2026 保存的 ZPR（没有 2026 格式的网格块）", "err_zpr_not_2026"),
    (r"不是 ZBrush 2026 保存的 ZTL（格式号不是 1009）", "err_not_2026"),
    (r"没有 2026 格式的网格块（2025 应能直接打开）", "err_no_2026_mesh"),
    (r"校验失败：仍有 2026 格式网格块", "err_chk_left26"),
    (r"项目文件结构异常：(?P<d>.*)", "err_zpr_struct"),
    (r"项目里没有可转换的工具", "err_zpr_no_tools"),
    (r"输出文件不能覆盖源文件", "err_overwrite_src"),
    (r"工具面板块 @(?P<at>[0-9a-f]+) 缺少结束标记", "err_pal_noend"),
    (r"改写区域重叠 @(?P<a>[0-9a-f]+)/@(?P<b>[0-9a-f]+)", "err_overlap"),
    (r"无法写入输出文件 (?P<name>.+?)（可能正被 ZBrush 或其他程序占用，或为只读）：(?P<e>.*)", "err_write"),
    (r"校验失败：文件头", "err_chk_head"),
    (r"校验失败：顶层块未对齐到文件末尾", "err_chk_align"),
    (r"校验失败：仍有 2025 格式网格块", "err_chk_left"),
    (r"校验失败：数据块数量 (?P<a>\d+) -> (?P<b>\d+)，面板块 (?P<c>\d+) -> (?P<d>\d+)", "err_chk_count"),
    (r"文件含尚未在 ZBrush 2022 中验证过的网格结构 (?P<kinds>.*)（共 (?P<n>\d+) 处），为避免写出 ZBrush 无法打开的文件，已停止。",
     "unverified_struct"),
]


def engine_error(text):
    text = str(text)
    for pat, key in ENGINE_ERRORS:
        m = _re.fullmatch(pat, text, _re.S)
        if m:
            return Msg(key, **m.groupdict())
    return Msg.raw(text)


# 每种语言推荐的界面字体（按顺序取第一个系统里有的）
FONTS = {
    "zh": ("Microsoft YaHei UI", "Microsoft YaHei", "SimHei"),
    "en": ("Segoe UI", "Microsoft YaHei UI", "Arial"),
    "ja": ("Yu Gothic UI", "Meiryo UI", "Meiryo", "MS UI Gothic", "Microsoft YaHei UI"),
}


S = {
    # ---------------- 引擎结果文字（转换逻辑不变，只是提示语多语言） ----------------
    "real_src_unsupported": {
        "zh": "源文件为 {ver}（格式 {fmt}）。真实文件转换目前只支持 ZBrush 2025/2026 保存的 ZTL → 2022 格式（可在 2022/2023/2024 中打开）。",
        "en": "Source is {ver} (format {fmt}). Real-file conversion currently only supports ZTLs saved by ZBrush 2025/2026 → 2022 format (opens in 2022/2023/2024).",
        "ja": "ソースは {ver}（フォーマット {fmt}）です。実ファイルの変換は現在、ZBrush 2025/2026 で保存した ZTL → 2022 形式（2022/2023/2024 で開けます）のみ対応しています。",
    },
    "real_dst_unsupported": {
        "zh": "目标 {dst} 不受支持：2025 文件只能转为 2022 格式（在 2022/2023/2024 中打开）。更早的版本使用不同的网格格式，尚未实现。",
        "en": "Target {dst} is not supported: 2025 files can only be converted to 2022 format (opens in 2022/2023/2024). Older versions use a different mesh format and are not implemented yet.",
        "ja": "ターゲット {dst} は未対応です：2025 のファイルは 2022 形式（2022/2023/2024 で開けます）にのみ変換できます。それ以前のバージョンはメッシュ形式が異なり、未実装です。",
    },
    "unverified_hint": {
        "zh": "{e}  如需尝试，可勾选“强制”（输出可能无法在 ZBrush 中打开）。",
        "en": "{e}  To try anyway, tick \"Force\" (the output may not open in ZBrush).",
        "ja": "{e}  試す場合は「強制」にチェックを入れてください（出力が ZBrush で開けない可能性があります）。",
    },
    "unverified_struct": {
        "zh": "文件含尚未在 ZBrush 2022 中验证过的网格结构 {kinds}（共 {n} 处），为避免写出 ZBrush 无法打开的文件，已停止。",
        "en": "The file contains mesh structures not yet verified in ZBrush 2022: {kinds} ({n} in total). Stopped to avoid writing a file ZBrush can't open.",
        "ja": "ZBrush 2022 で未検証のメッシュ構造 {kinds}（計 {n} 箇所）が含まれています。ZBrush で開けないファイルを書き出さないよう中止しました。",
    },
    "convert_failed": {"zh": "转换失败：{e}", "en": "Conversion failed: {e}", "ja": "変換に失敗しました：{e}"},
    "note_forced": {
        "zh": "［强制模式：含未验证结构，请在 ZBrush 中打开检查］",
        "en": "[Forced: contains unverified structures, please check in ZBrush]",
        "ja": "［強制モード：未検証の構造を含みます。ZBrush で開いて確認してください］",
    },
    "note_dropped": {
        "zh": "［{n} 个网格带有 2025 新增的附属数据（2022 没有对应功能），已移除，几何体不受影响］",
        "en": "[{n} mesh(es) had data added in 2025 (no 2022 equivalent); removed, geometry unaffected]",
        "ja": "［{n} 個のメッシュに 2025 で追加された付属データ（2022 に対応機能なし）があったため削除しました。ジオメトリには影響ありません］",
    },
    "note_src": {
        "zh": "［源为 {ver}，按 2025 规则转换］",
        "en": "[Source is {ver}, converted with 2025 rules]",
        "ja": "［ソースは {ver}、2025 のルールで変換］",
    },
    "real_done": {
        "zh": "已转换 {meshes} 个网格块、{palettes} 个工具面板参数块，Stager 阶段随网格数据一起保留。输出：{name}",
        "en": "Converted {meshes} mesh block(s) and {palettes} tool palette block(s); Stager stages are kept with the mesh data. Output: {name}",
        "ja": "メッシュブロック {meshes} 個、ツールパレットブロック {palettes} 個を変換しました。Stager のステージはメッシュデータと一緒に保持されます。出力：{name}",
    },
    "src_missing": {"zh": "源文件不存在", "en": "Source file does not exist", "ja": "ソースファイルが存在しません"},
    "unknown_version": {
        "zh": "无法识别源文件版本（非 ZTL 或未知头）",
        "en": "Can't identify the source version (not a ZTL or unknown header)",
        "ja": "ソースのバージョンを識別できません（ZTL ではないか、未知のヘッダー形式）",
    },
    "same_version": {
        "zh": "源与目标版本相同，无需转换",
        "en": "Source and target versions are the same; nothing to convert",
        "ja": "ソースとターゲットのバージョンが同じため、変換不要です",
    },
    "no_markers": {
        "zh": "未注册 {src}->{dst} 的标记，跨代链路缺失",
        "en": "No markers registered for {src}->{dst}; the cross-version path is missing",
        "ja": "{src}->{dst} のマーカーが未登録です（世代間パスが欠落）",
    },
    "unverified_path": {
        "zh": "路径 {src}->{dst} 含未验证跨代标记，强制写出可能损坏文件。勾选'强制'或补全注册表标记后重试。",
        "en": "Path {src}->{dst} contains unverified markers; forcing it may corrupt the file. Check 'Force' or add the missing markers to the version registry and retry.",
        "ja": "パス {src}->{dst} には未検証のマーカーが含まれ、強制するとファイルが破損する可能性があります。「強制」にチェックするか、マーカー登録を補ってから再試行してください。",
    },
    "no_match": {
        "zh": "未在任何位置匹配到版本标记，文件可能已损坏或版本识别有误",
        "en": "No version markers matched anywhere; the file may be damaged or the version misidentified",
        "ja": "バージョンマーカーがどこにも一致しませんでした。ファイルの破損かバージョンの誤認識の可能性があります",
    },
    "rewrote": {
        "zh": "已改写 {n} 处标记（{method}），非破坏式输出：{name}",
        "en": "Rewrote {n} marker(s) ({method}), non-destructive output: {name}",
        "ja": "マーカーを {n} 箇所書き換えました（{method}）。非破壊出力：{name}",
    },
    "rewrote_unverified": {
        "zh": " ［提醒：含未验证标记，请在目标 ZBrush 中打开校验］",
        "en": " [Note: contains unverified markers — open and check it in the target ZBrush]",
        "ja": " ［注意：未検証のマーカーを含みます。ターゲットの ZBrush で開いて確認してください］",
    },
    "exception": {"zh": "异常：{e}", "en": "Error: {e}", "ja": "エラー：{e}"},
    "goz_many": {"zh": "GOZ 已导出 {n} 个", "en": "{n} GOZ file(s) exported", "ja": "GOZ を {n} 個書き出しました"},
    "goz_done": {"zh": "GOZ 已导出：{name}", "en": "GOZ exported: {name}", "ja": "GOZ を書き出しました：{name}"},
    "goz_fail": {"zh": "GOZ 导出失败：{e}", "en": "GOZ export failed: {e}", "ja": "GOZ の書き出しに失敗しました：{e}"},
    "cli_done": {"zh": "完成：{ok}/{n} 成功", "en": "Done: {ok}/{n} succeeded", "ja": "完了：{ok}/{n} 件成功"},

    # ---------------- 文件识别 ----------------
    "ver_unknown": {"zh": "未知", "en": "Unknown", "ja": "不明"},
    "already_old": {
        "zh": "已是 2022 能直接打开的格式，无需转换",
        "en": "Already in a format ZBrush 2022 opens directly; no conversion needed",
        "ja": "すでに ZBrush 2022 でそのまま開ける形式のため、変換不要です",
    },
    "fmt_unsupported": {"zh": "格式号 {fmt} 暂不支持", "en": "Format {fmt} is not supported yet", "ja": "フォーマット番号 {fmt} は未対応です"},
    "test_file": {"zh": "{sid}（测试文件）", "en": "{sid} (test file)", "ja": "{sid}（テストファイル）"},
    "not_ztl": {"zh": "不是 ZBrush ZTL / ZPR 文件", "en": "Not a ZBrush ZTL / ZPR file", "ja": "ZBrush の ZTL / ZPR ファイルではありません"},
    "cannot_read": {"zh": "无法读取：{e}", "en": "Can't read: {e}", "ja": "読み込めません：{e}"},
    "header_bad": {"zh": "文件头无法解析：{e}", "en": "Can't parse file header: {e}", "ja": "ファイルヘッダーを解析できません：{e}"},

    # ---------------- 状态 ----------------
    "st_empty": {"zh": "就绪", "en": "Ready", "ja": "準備完了"},
    "st_in_progress": {"zh": "转换中", "en": "Converting", "ja": "変換中"},
    "st_done": {"zh": "完成", "en": "Done", "ja": "完了"},
    "st_partial": {"zh": "部分完成", "en": "Partially completed", "ja": "一部完了"},
    "st_failure": {"zh": "失败", "en": "Failed", "ja": "失敗"},
    "st_major_incompatible": {"zh": "版本不兼容", "en": "Incompatible", "ja": "バージョン非互換"},
    "st_cancelled": {"zh": "已中止", "en": "Stopped", "ja": "中止"},
    "row_ready": {"zh": "可转换", "en": "Ready to convert", "ja": "変換可能"},
    "row_skip": {"zh": "不支持", "en": "Unsupported", "ja": "非対応"},
    "row_queued": {"zh": "等待中", "en": "Queued", "ja": "待機中"},
    "row_running": {"zh": "转换中…", "en": "Converting…", "ja": "変換中…"},
    "row_done": {"zh": "✓ 完成", "en": "✓ Done", "ja": "✓ 完了"},
    "row_failure": {"zh": "✕ 失败", "en": "✕ Failed", "ja": "✕ 失敗"},
    "row_major_incompatible": {"zh": "⚠ 不兼容", "en": "⚠ Incompatible", "ja": "⚠ 非互換"},
    "row_empty": {"zh": "无需转换", "en": "Not needed", "ja": "変換不要"},
    "row_cancelled": {"zh": "已跳过", "en": "Skipped", "ja": "スキップ"},

    # ---------------- 主窗口 ----------------
    "win_title": {"zh": "ZBridge — ZBrush 跨版本桥接器", "en": "ZBridge — ZBrush Cross-Version Bridge", "ja": "ZBridge — ZBrush バージョン間ブリッジ"},
    "started": {"zh": "ZBridge v{v} 已启动。", "en": "ZBridge v{v} started.", "ja": "ZBridge v{v} を起動しました。"},
    "subtitle": {"zh": "ZBrush 跨版本 ZTL 转换", "en": "ZBrush cross-version ZTL converter", "ja": "ZBrush バージョン間 ZTL 変換"},
    "btn_guide": {"zh": "？ 使用引导", "en": "? Guide", "ja": "？ ガイド"},
    "lang_label": {"zh": "语言", "en": "Language", "ja": "言語"},
    "nav_convert": {"zh": "转换 ZTL", "en": "Convert ZTL", "ja": "ZTL 変換"},
    "nav_lab": {"zh": "版本实验室", "en": "Version Lab", "ja": "バージョンラボ"},
    "nav_log": {"zh": "运行日志", "en": "Log", "ja": "ログ"},
    "nav_about": {"zh": "关于", "en": "About", "ja": "このアプリについて"},
    "side_tip": {
        "zh": "提示：可直接把 .ztl\n文件拖进本窗口",
        "en": "Tip: drag .ztl files\ninto this window",
        "ja": "ヒント：.ztl ファイルを\nこのウィンドウに\nドラッグできます",
    },
    "status_hint": {
        "zh": "源文件不会被修改 · 输出为 原名_to<版本>.ztl",
        "en": "Source files are never modified · output: name_to<version>.ztl",
        "ja": "元ファイルは変更されません · 出力：元のファイル名_to<バージョン>.ztl",
    },

    # ---------------- 转换页 ----------------
    "card_target": {"zh": "目标版本与输出", "en": "Target version & output", "ja": "ターゲットと出力先"},
    "card_files": {"zh": "选择 ZTL 文件", "en": "Choose ZTL files", "ja": "ZTL ファイルを選択"},
    "btn_clear": {"zh": "清空", "en": "Clear", "ja": "クリア"},
    "btn_remove": {"zh": "移除所选", "en": "Remove selected", "ja": "選択を削除"},
    "btn_add_dir": {"zh": "添加文件夹", "en": "Add folder", "ja": "フォルダーを追加"},
    "btn_add": {"zh": "＋ 添加文件", "en": "+ Add files", "ja": "＋ ファイルを追加"},
    "col_name": {"zh": "文件", "en": "File", "ja": "ファイル"},
    "col_ver": {"zh": "识别版本", "en": "Detected version", "ja": "検出バージョン"},
    "col_size": {"zh": "大小", "en": "Size", "ja": "サイズ"},
    "col_status": {"zh": "状态", "en": "Status", "ja": "状態"},
    "convert_to": {"zh": "转换为", "en": "Convert to", "ja": "変換先"},
    "same_format_note": {
        "zh": "三者输出同一种 2022 格式，2022 / 2023 / 2024 都能打开",
        "en": "All three write the same 2022 format; opens in 2022 / 2023 / 2024",
        "ja": "3 つとも同じ 2022 形式で出力し、2022 / 2023 / 2024 で開けます",
    },
    "output_to": {"zh": "输出到", "en": "Output to", "ja": "出力先"},
    "out_same": {"zh": "源文件所在文件夹", "en": "Source file's folder", "ja": "元ファイルと同じフォルダー"},
    "out_custom": {"zh": "指定文件夹", "en": "Choose a folder", "ja": "フォルダーを指定"},
    "not_chosen": {"zh": "（未选择）", "en": "(not chosen)", "ja": "（未選択）"},
    "btn_browse": {"zh": "浏览…", "en": "Browse…", "ja": "参照…"},
    "chk_goz": {"zh": "同时打包为 .goz", "en": "Also export as .goz", "ja": ".goz 形式でも書き出す"},
    "chk_force": {
        "zh": "强制转换未验证的结构（不推荐，输出可能打不开）",
        "en": "Force unverified structures (not recommended; output may not open)",
        "ja": "未検証の構造も強制変換（非推奨・開けない可能性あり）",
    },
    "btn_go": {"zh": "开始转换", "en": "Convert", "ja": "変換開始"},
    "btn_stop": {"zh": "中止", "en": "Stop", "ja": "中止"},
    "btn_open_out": {"zh": "打开输出文件夹", "en": "Open output folder", "ja": "出力フォルダーを開く"},
    "prog_hint": {"zh": "添加文件后点击「开始转换」", "en": "Add files, then click \"Convert\"", "ja": "ファイルを追加して「変換開始」をクリック"},
    "drop_main": {"zh": "点击添加 .ztl / .zpr 文件，或把文件拖到这里", "en": "Click to add .ztl / .zpr files, or drag them here", "ja": "クリックして .ztl / .zpr ファイルを追加するか、ここにドラッグしてください"},
    "drop_sub": {
        "zh": "也可以把文件直接拖到桌面上的 ZBridge 图标上打开",
        "en": "You can also drop files onto the ZBridge icon on your desktop",
        "ja": "デスクトップの ZBridge アイコンにファイルをドロップしても開けます",
    },
    "n_files": {"zh": "共 {n} 个文件，{ok} 个可转换", "en": "{n} file(s), {ok} convertible", "ja": "全 {n} 件、変換可 {ok} 件"},
    "n_skip": {"zh": "，{n} 个将跳过（选中查看原因）", "en": ", {n} will be skipped (select to see why)", "ja": "、{n} 件はスキップ（選択すると理由を表示）"},
    "dlg_out_dir": {"zh": "选择输出文件夹", "en": "Choose output folder", "ja": "出力フォルダーを選択"},
    "dlg_pick_files": {"zh": "选择 ZTL / ZPR 文件", "en": "Choose ZTL / ZPR files", "ja": "ZTL / ZPR ファイルを選択"},
    "ft_ztl": {"zh": "ZBrush 工具 / 项目文件", "en": "ZBrush tool / project files", "ja": "ZBrush ツール / プロジェクトファイル"},
    "ft_all": {"zh": "所有文件", "en": "All files", "ja": "すべてのファイル"},
    "dlg_pick_folder": {
        "zh": "选择包含 .ztl / .zpr 的文件夹（含子文件夹）",
        "en": "Choose a folder with .ztl / .zpr files (subfolders included)",
        "ja": ".ztl / .zpr を含むフォルダーを選択（サブフォルダーも含む）",
    },
    "busy_add": {"zh": "正在转换，请等待完成后再添加文件", "en": "Converting — please wait until it finishes before adding files", "ja": "変換中です。完了してからファイルを追加してください"},
    "no_ztl_found": {"zh": "没有找到 .ztl 文件", "en": "No .ztl files found", "ja": ".ztl ファイルが見つかりません"},
    "added_n": {"zh": "已添加 {n} 个文件", "en": "Added {n} file(s)", "ja": "{n} 件のファイルを追加しました"},
    "dbl_click_hint": {"zh": "    （双击打开所在位置）", "en": "    (double-click to show in folder)", "ja": "    （ダブルクリックでエクスプローラーに表示）"},
    "skip_reason": {"zh": "跳过原因：{r}", "en": "Skipped because: {r}", "ja": "スキップの理由：{r}"},
    "no_convertible": {"zh": "列表里没有可转换的文件", "en": "No convertible files in the list", "ja": "リストに変換できるファイルがありません"},
    "mb_out_dir_t": {"zh": "输出文件夹", "en": "Output folder", "ja": "出力フォルダー"},
    "mb_out_dir": {
        "zh": "请先选择一个存在的输出文件夹，或改为输出到源文件所在文件夹。",
        "en": "Please choose an existing output folder, or switch to the source file's folder.",
        "ja": "存在する出力フォルダーを選択するか、元ファイルと同じフォルダーに切り替えてください。",
    },
    "mb_dup_t": {"zh": "文件重名", "en": "Duplicate file names", "ja": "ファイル名の重複"},
    "mb_dup": {
        "zh": "以下文件名在列表里出现了不止一次，输出到同一个文件夹时后转换的会覆盖先转换的：\n\n{names}\n\n仍然继续？（建议改为「源文件所在文件夹」）",
        "en": "These file names appear more than once. When writing to one folder, later outputs will overwrite earlier ones:\n\n{names}\n\nContinue anyway? (Tip: use \"Source file's folder\" instead)",
        "ja": "以下のファイル名がリストに複数あります。同じフォルダーに出力すると、後から変換したものが先のものを上書きします：\n\n{names}\n\nそれでも続けますか？（「元ファイルと同じフォルダー」を推奨）",
    },
    "mb_force_t": {"zh": "强制转换", "en": "Force conversion", "ja": "強制変換"},
    "mb_force": {
        "zh": "强制模式会写出未经验证的结构，输出文件很可能无法在 ZBrush 中打开。\n\n确定继续？",
        "en": "Force mode writes unverified structures; the output will likely not open in ZBrush.\n\nContinue?",
        "ja": "強制モードは未検証の構造を書き出すため、出力ファイルは ZBrush で開けない可能性が高いです。\n\n続けますか？",
    },
    "log_start": {"zh": "开始转换 {n} 个文件 → ZBrush {dst}", "en": "Converting {n} file(s) → ZBrush {dst}", "ja": "{n} 件のファイルを変換 → ZBrush {dst}"},
    "log_with_goz": {"zh": "（含 GOZ）", "en": " (with GOZ)", "ja": "（GOZ 付き）"},
    "converting_k": {"zh": "正在转换 {k}/{n}：{name}", "en": "Converting {k}/{n}: {name}", "ja": "変換中 {k}/{n}：{name}"},
    "event_error": {"zh": "处理事件出错：{e}", "en": "Error while handling an event: {e}", "ja": "イベント処理中にエラー：{e}"},
    "sum_ok": {"zh": "成功 {n}", "en": "{n} succeeded", "ja": "成功 {n}"},
    "sum_incompat": {"zh": "不兼容 {n}", "en": "{n} incompatible", "ja": "非互換 {n}"},
    "sum_fail": {"zh": "失败 {n}", "en": "{n} failed", "ja": "失敗 {n}"},
    "sum_skip": {"zh": "已跳过 {n}", "en": "{n} skipped", "ja": "スキップ {n}"},
    "sum_sep": {"zh": "，", "en": ", ", "ja": "、"},
    "summary": {"zh": "完成：{parts}（共 {n}）", "en": "Finished: {parts} (of {n})", "ja": "完了：{parts}（全 {n} 件）"},
    "sum_see_why": {"zh": "　选中失败的行可查看原因", "en": "  — select a failed row to see why", "ja": "　失敗した行を選択すると理由を表示"},
    "btn_reconvert": {"zh": "重新转换", "en": "Convert again", "ja": "再変換"},
    "btn_retry": {"zh": "重试", "en": "Retry", "ja": "再試行"},
    "stopping": {"zh": "正在停止…", "en": "Stopping…", "ja": "停止中…"},
    "stop_after": {"zh": "当前文件完成后停止", "en": "Will stop after the current file", "ja": "現在のファイルが終わったら停止します"},

    # ---------------- 实验室 ----------------
    "lab_badge": {"zh": "实验功能", "en": "Experimental", "ja": "実験機能"},
    "lab_note": {
        "zh": "演示 20 个版本节点之间的标记改写规划，只对合成测试文件生效；真实 .ztl 请用「转换 ZTL」页。",
        "en": "Demonstrates marker-rewrite planning between 20 version nodes; works only on synthetic test files. For real .ztl files use the \"Convert ZTL\" page.",
        "ja": "20 のバージョンノード間のマーカー書き換え計画のデモです。合成テストファイルにのみ有効です。実際の .ztl は「ZTL 変換」ページを使ってください。",
    },
    "card_versions": {"zh": "版本集合", "en": "Version set", "ja": "バージョンセット"},
    "btn_all": {"zh": "全选", "en": "All", "ja": "すべて選択"},
    "card_jump": {"zh": "跳转", "en": "Jump", "ja": "ジャンプ"},
    "cur_ver": {"zh": "当前版本", "en": "Current", "ja": "現在のバージョン"},
    "tgt_ver": {"zh": "目标版本", "en": "Target", "ja": "ターゲット"},
    "btn_direct": {"zh": "直接跳转", "en": "Direct jump", "ja": "直接ジャンプ"},
    "btn_random": {"zh": "随机跳转", "en": "Random jump", "ja": "ランダムジャンプ"},
    "btn_plan": {"zh": "只看规划", "en": "Plan only", "ja": "計画のみ"},
    "lab_hint": {
        "zh": "「直接 / 随机跳转」会用转换页列表里的第一个文件实际执行；列表为空时只输出规划。",
        "en": "\"Direct / Random jump\" runs on the first file in the Convert list; with an empty list only the plan is shown.",
        "ja": "「直接／ランダムジャンプ」は変換ページのリストの先頭ファイルで実行します。リストが空なら計画のみ表示します。",
    },
    "mb_versions": {"zh": "至少勾选 2 个版本。", "en": "Select at least 2 versions.", "ja": "バージョンを 2 つ以上選択してください。"},
    "lab_same": {"zh": "当前即 {cur}，无需跳转。\n", "en": "Already at {cur}; nothing to do.\n", "ja": "すでに {cur} です。ジャンプ不要です。\n"},
    "lab_not_in": {"zh": "{cur} 或 {tgt} 不在勾选的集合内。\n", "en": "{cur} or {tgt} is not in the selected set.\n", "ja": "{cur} または {tgt} が選択したセットにありません。\n"},
    "lab_plan": {
        "zh": "[规划] {cur} → {tgt}：方式={method}，标记 {n} 处，{v}\n",
        "en": "[Plan] {cur} → {tgt}: method={method}, {n} marker(s), {v}\n",
        "ja": "[計画] {cur} → {tgt}：方式={method}、マーカー {n} 箇所、{v}\n",
    },
    "verified": {"zh": "已验证", "en": "verified", "ja": "検証済み"},
    "unverified": {"zh": "未验证", "en": "unverified", "ja": "未検証"},
    "lab_run": {"zh": "[执行] {name} → {tgt}：{d}\n", "en": "[Run] {name} → {tgt}: {d}\n", "ja": "[実行] {name} → {tgt}：{d}\n"},

    # ---------------- 日志 ----------------
    "card_log": {"zh": "运行日志", "en": "Log", "ja": "ログ"},
    "btn_save_log": {"zh": "保存为文件…", "en": "Save to file…", "ja": "ファイルに保存…"},
    "btn_copy_all": {"zh": "复制全部", "en": "Copy all", "ja": "すべてコピー"},
    "log_copied": {"zh": "日志已复制到剪贴板", "en": "Log copied to clipboard", "ja": "ログをクリップボードにコピーしました"},
    "dlg_save_log": {"zh": "保存日志", "en": "Save log", "ja": "ログを保存"},
    "ft_txt": {"zh": "文本文件", "en": "Text files", "ja": "テキストファイル"},
    "log_saved": {"zh": "日志已保存", "en": "Log saved", "ja": "ログを保存しました"},
    "save_failed": {"zh": "保存失败：{e}", "en": "Save failed: {e}", "ja": "保存に失敗しました：{e}"},

    # ---------------- 关于 ----------------
    "about_ver": {
        "zh": "版本 {v}  ·  ZBrush 跨版本 ZTL 转换工具",
        "en": "Version {v}  ·  ZBrush cross-version ZTL converter",
        "ja": "バージョン {v}  ·  ZBrush バージョン間 ZTL 変換ツール",
    },
    "about_icon": {
        "zh": "图标：Z 的下横即桥面，橙色（2025/2026）经过桥到达青色（2022）。",
        "en": "Icon: the bottom horizontal stroke of the Z forms a bridge — orange (2025/2026) crosses to teal (2022).",
        "ja": "アイコン：Z の下の横線が橋。オレンジ（2025/2026）が橋を渡って青緑（2022）へ。",
    },
    "card_can": {"zh": "能做什么", "en": "What it does", "ja": "できること"},
    "can_1": {
        "zh": "✓  ZBrush 2025 / 2026 保存的 .ztl → 2022 格式（ZBrush 2022 / 2023 / 2024 都能打开）",
        "en": "✓  .ztl saved by ZBrush 2025 / 2026 → 2022 format (opens in ZBrush 2022 / 2023 / 2024)",
        "ja": "✓  ZBrush 2025 / 2026 で保存した .ztl → 2022 形式（ZBrush 2022 / 2023 / 2024 で開けます）",
    },
    "can_2": {
        "zh": "✓  网格、细分、多子工具、名称、多边形组、贴图、图层、Stager 阶段随文件保留",
        "en": "✓  Meshes, subdivisions, SubTools, names, polygroups, textures, layers and Stager stages are kept",
        "ja": "✓  メッシュ、サブディビジョン、サブツール、名前、ポリグループ、テクスチャ、レイヤー、Stager のステージを保持",
    },
    "can_3": {
        "zh": "✓  源文件永不修改；写完做结构校验，校验失败不留下文件",
        "en": "✓  Source files are never modified; output is structure-checked and removed if the check fails",
        "ja": "✓  元ファイルは変更しません。書き出し後に構造を検証し、失敗したらファイルを残しません",
    },
    "can_4": {
        "zh": "✕  转到 2021 及更早版本；2022 → 2025 方向（2025 可直接打开 2022 文件）",
        "en": "✕  Not supported: converting to 2021 or older; 2022 → 2025 (2025 opens 2022 files directly)",
        "ja": "✕  非対応：2021 以前への変換、2022 → 2025（2025 は 2022 のファイルをそのまま開けます）",
    },
    "card_cli": {"zh": "命令行与其他", "en": "Command line & more", "ja": "コマンドラインほか"},
    "cli_help": {
        "zh": "批量转换：ZBridge.exe --convert a.ztl b.ztl --to 2022 [--force]\n"
              "          结果写入当前目录 zbridge_cli.log\n"
              "自检：    ZBridge.exe --selftest\n"
              "能力报告：ZBridge.exe --report\n"
              "设置文件：{path}\n\n",
        "en": "Batch convert: ZBridge.exe --convert a.ztl b.ztl --to 2022 [--force]\n"
              "               results are written to zbridge_cli.log in the current folder\n"
              "Self-test:     ZBridge.exe --selftest\n"
              "Report:        ZBridge.exe --report\n"
              "Settings file: {path}\n\n",
        "ja": "一括変換：ZBridge.exe --convert a.ztl b.ztl --to 2022 [--force]\n"
              "          結果はカレントフォルダーの zbridge_cli.log へ\n"
              "自己診断：ZBridge.exe --selftest\n"
              "能力レポート：ZBridge.exe --report\n"
              "設定ファイル：{path}\n\n",
    },
        "credit": {
        "zh": "\n原始 ZBrush 插件 ZBridge 0.4.0 作者：Aniraiden；本程序为独立重新实现。\n",
        "en": "\nOriginal ZBrush plugin ZBridge 0.4.0 by Aniraiden; this program is an independent re-implementation.\n",
        "ja": "\nオリジナルの ZBrush プラグイン ZBridge 0.4.0 の作者：Aniraiden。本プログラムは独自の再実装です。\n",
    },

    # ---------------- 引导 ----------------
    "onb_t0": {"zh": "欢迎使用 ZBridge", "en": "Welcome to ZBridge", "ja": "ZBridge へようこそ"},
    "onb_b0": {
        "zh": "把 ZBrush 2025 / 2026 保存的 .ztl 文件转换成 2022 格式，\n这样就能在 ZBrush 2022、2023、2024 里打开。\n\n源文件永远不会被修改，转换结果另存为新文件。",
        "en": "Converts .ztl files saved by ZBrush 2025 / 2026 to the 2022 format,\nso they open in ZBrush 2022, 2023 and 2024.\n\nYour source files are never modified; results are saved as new files.",
        "ja": "ZBrush 2025 / 2026 で保存した .ztl を 2022 形式に変換し、\nZBrush 2022・2023・2024 で開けるようにします。\n\n元ファイルは変更されず、結果は新しいファイルとして保存されます。",
    },
    "onb_t1": {"zh": "第 1 步 · 添加文件", "en": "Step 1 · Add files", "ja": "ステップ 1 · ファイルを追加"},
    "onb_b1": {
        "zh": "点击「＋ 添加文件」或「添加文件夹」（会包含子文件夹）。\n\n更快的方式：直接把 .ztl 拖进窗口，\n或拖到桌面上的 ZBridge 图标上。\n\n列表会自动识别每个文件的版本：标为「可转换」的才会处理，\n灰色的会跳过 —— 选中它可以看到原因。",
        "en": "Click \"+ Add files\" or \"Add folder\" (subfolders included).\n\nFaster: drag .ztl files into the window,\nor onto the ZBridge icon on your desktop.\n\nThe list detects each file's version: only \"Ready to convert\" ones are processed;\ngrey ones are skipped — select one to see why.",
        "ja": "「＋ ファイルを追加」または「フォルダーを追加」（サブフォルダーも含む）をクリック。\n\nもっと早く：.ztl をウィンドウにドラッグするか、\nデスクトップの ZBridge アイコンにドロップ。\n\nリストは各ファイルのバージョンを自動判定します。「変換可能」だけが処理され、\nグレーはスキップされます —— 選択すると理由が見られます。",
    },
    "onb_t2": {"zh": "第 2 步 · 选择目标版本", "en": "Step 2 · Choose the target version", "ja": "ステップ 2 · ターゲットバージョンを選択"},
    "onb_b2": {
        "zh": "选择 ZBrush 2022、2023 或 2024 —— 三者输出同一种格式。\nZBrush 2025 只用于把 2026 保存的文件转成 2025 能打开的格式。\n\n默认输出到源文件旁边，文件名为 原名_to2022.ztl；\n也可以指定一个输出文件夹，或顺带打包 .goz。\n\n「强制转换」只在你清楚风险时使用：输出可能无法打开。",
        "en": "Choose ZBrush 2022, 2023 or 2024 — all three write the same format.\nZBrush 2025 is only for turning files saved by 2026 into a format 2025 can open.\n\nBy default the output goes next to the source as name_to2022.ztl;\nyou can also pick an output folder, or also export a .goz.\n\nOnly use \"Force\" if you understand the risk: the output may not open.",
        "ja": "ZBrush 2022・2023・2024 から選択 —— どれも同じ形式で出力します。\nZBrush 2025 は、2026 で保存したファイルを 2025 で開ける形式に変換する場合のみ使います。\n\n既定では元ファイルの隣に 元の名前_to2022.ztl として出力します。\n出力フォルダーの指定や .goz 形式での書き出しも可能です。\n\n「強制変換」はリスクを理解している場合のみ：出力が開けないことがあります。",
    },
    "onb_t3": {"zh": "第 3 步 · 开始转换", "en": "Step 3 · Convert", "ja": "ステップ 3 · 変換開始"},
    "onb_b3": {
        "zh": "点击右下角「开始转换」，进度条显示整体进度。\n\n完成后：绿色 ✓ 表示成功，双击该行可在资源管理器中定位文件；\n黄 / 红色表示未转换，选中可查看原因，「运行日志」里有完整记录。\n\n随时可以点右上角「？ 使用引导」再看一遍。",
        "en": "Click \"Convert\" at the bottom right; the bar shows overall progress.\n\nAfterwards: green ✓ means success — double-click the row to show it in Explorer;\nyellow / red means not converted — select it to see why; the Log page has everything.\n\nClick \"? Guide\" at the top right any time to see this again.",
        "ja": "右下の「変換開始」をクリックすると、進捗バーに全体の進み具合が表示されます。\n\n完了後：緑の ✓ は成功。行をダブルクリックするとエクスプローラーで表示します。\n黄／赤は未変換。選択すると理由が見られ、「ログ」に全記録があります。\n\n右上の「？ ガイド」でいつでも再表示できます。",
    },
    "onb_title": {"zh": "使用引导", "en": "Guide", "ja": "ガイド"},
    "btn_next": {"zh": "下一步", "en": "Next", "ja": "次へ"},
    "btn_prev": {"zh": "上一步", "en": "Back", "ja": "戻る"},
    "btn_skip": {"zh": "跳过", "en": "Skip", "ja": "スキップ"},
    "btn_start_use": {"zh": "开始使用", "en": "Get started", "ja": "はじめる"},

    # ---------------- 其他 ----------------
    "mb_quit_t": {"zh": "退出", "en": "Quit", "ja": "終了"},
    "mb_quit": {
        "zh": "还有文件正在转换，确定退出？\n（正在转换的文件会作废，输出位置可能留下一个 .part 临时文件，可直接删除）",
        "en": "Files are still being converted. Quit anyway?\n(The file in progress will be discarded; a .part temp file may be left in the output folder and can be deleted.)",
        "ja": "まだ変換中のファイルがあります。終了しますか？\n（変換中のファイルは破棄され、出力先に .part 一時ファイルが残ることがあります。削除して構いません）",
    },
    "lang_busy": {"zh": "转换进行中，完成后再切换语言", "en": "Conversion in progress — switch language after it finishes", "ja": "変換中です。完了後に言語を切り替えてください"},
}


S.update({
    # ---------------- 引擎（ztl2022.py）报错 ----------------
    "err_template": {"zh": "内置模板不是 2022 格式文件", "en": "The built-in template is not a 2022-format file", "ja": "内蔵テンプレートが 2022 形式のファイルではありません"},
    "err_not_2025": {
        "zh": "不是 ZBrush 2025 及以后版本保存的 ZTL（格式号不是 1009）",
        "en": "Not a ZTL saved by ZBrush 2025 or later (format number is not 1009)",
        "ja": "ZBrush 2025 以降で保存された ZTL ではありません（フォーマット番号が 1009 ではない）",
    },
    "err_top": {"zh": "文件顶层结构异常：{d}", "en": "Unexpected top-level file structure: {d}", "ja": "ファイルの最上位構造が異常です：{d}"},
    "err_mesh_noend": {"zh": "网格块 @{at} 缺少结束标记", "en": "Mesh block @{at} has no end marker", "ja": "メッシュブロック @{at} に終了マーカーがありません"},
    "err_mesh_16c": {
        "zh": "网格块 @{at} 的 0x16C 字段不符合预期：{hex}",
        "en": "Mesh block @{at}: unexpected value in field 0x16C: {hex}",
        "ja": "メッシュブロック @{at} の 0x16C フィールドに予期しない値があります：{hex}",
    },
    "err_mesh_noaux": {"zh": "网格块 @{at} 找不到附属数据块", "en": "Mesh block @{at}: attached data block not found", "ja": "メッシュブロック @{at} の付属データブロックが見つかりません"},
    "err_mesh_nested": {"zh": "网格块 @{at} 含无法识别的嵌套结构", "en": "Mesh block @{at} contains an unrecognized nested structure", "ja": "メッシュブロック @{at} に認識できない入れ子構造があります"},
    "err_mesh_noflag": {"zh": "网格块 @{at} 附属数据前缺少标志字节", "en": "Mesh block @{at}: flag byte missing before the attached data", "ja": "メッシュブロック @{at} の付属データの前にフラグバイトがありません"},
    "err_mesh_tail": {"zh": "网格块 @{at} 尾部字段非零", "en": "Mesh block @{at}: trailing fields are not zero", "ja": "メッシュブロック @{at} の末尾フィールドが 0 ではありません"},
    "err_mesh_flags": {"zh": "网格块 @{at} 标志区非零", "en": "Mesh block @{at}: flag area is not zero", "ja": "メッシュブロック @{at} のフラグ領域が 0 ではありません"},
    "err_mesh_layout": {"zh": "网格块 @{at} 的附属数据排布无法识别", "en": "Mesh block @{at}: attached-data layout not recognized", "ja": "メッシュブロック @{at} の付属データの配置を認識できません"},
    "err_mesh_newslot": {"zh": "网格块 @{at} 在 2022 没有的槽位上有数据", "en": "Mesh block @{at} has data in a slot ZBrush 2022 does not have", "ja": "メッシュブロック @{at} に ZBrush 2022 にないスロットのデータがあります"},
    "err_zpr_not_2025": {"zh": "不是 ZBrush 2025 及以后版本保存的 ZPR（格式号不是 1009）", "en": "Not a ZPR saved by ZBrush 2025 or later (format is not 1009)", "ja": "ZBrush 2025 以降で保存された ZPR ではありません（フォーマット番号が 1009 ではありません）"},
    "err_zpr_not_zpr": {"zh": "不是 ZPR 项目文件", "en": "Not a ZPR project file", "ja": "ZPR プロジェクトファイルではありません"},
    "err_zpr_struct": {"zh": "项目文件结构异常：{d}", "en": "Unexpected project file structure: {d}", "ja": "プロジェクトファイルの構造が想定外です：{d}"},
    "err_zpr_no_tools": {"zh": "项目里没有可转换的工具", "en": "The project has no tools to convert", "ja": "プロジェクトに変換できるツールがありません"},
    "zpr_done": {
        "zh": "ZPR 项目共 {n} 个工具，已转出 {ok} 个 ZTL（2022 格式），放在文件夹 {name}。在 ZBrush 2022 中用 Tool > Load Tool 逐个载入即可（材质、灯光、画布等场景设置不包含在内）。",
        "en": "The ZPR project has {n} tool(s); {ok} were converted to 2022-format ZTLs in the folder {name}. Load them in ZBrush 2022 with Tool > Load Tool (scene settings such as materials, lights and the canvas are not included).",
        "ja": "ZPR プロジェクトのツール {n} 個のうち {ok} 個を 2022 形式の ZTL に変換し、フォルダー {name} に保存しました。ZBrush 2022 で Tool > Load Tool から読み込んでください（マテリアル・ライト・キャンバスなどのシーン設定は含まれません）。",
    },
    "zpr_main": {
        "zh": "已转出 ZPR 里正在使用的工具「{tool}」，输出：{name}。在 ZBrush 2022 中用 Tool > Load Tool 载入（材质、灯光、画布等场景设置不包含在内）。",
        "en": "Converted the tool in use in the ZPR, \"{tool}\". Output: {name}. Load it in ZBrush 2022 with Tool > Load Tool (scene settings such as materials, lights and the canvas are not included).",
        "ja": "ZPR で使用中のツール「{tool}」を変換しました。出力：{name}。ZBrush 2022 で Tool > Load Tool から読み込んでください（マテリアル・ライト・キャンバスなどのシーン設定は含まれません）。",
    },
    "zpr_others": {"zh": "［项目里另外 {n} 个工具（如默认球体）没有在用，未导出］", "en": "[The project's other {n} tool(s), e.g. the default sphere, were not in use and were not exported]", "ja": "［プロジェクト内の他のツール {n} 個（既定の球など）は使用中ではないため書き出していません］"},
    "err_zpr_not_2026": {"zh": "不是 ZBrush 2026 保存的 ZPR（没有 2026 格式的网格块）", "en": "Not a ZPR saved by ZBrush 2026 (no 2026-format mesh blocks)", "ja": "ZBrush 2026 で保存された ZPR ではありません（2026 形式のメッシュブロックなし）"},
    "err_not_2026": {"zh": "不是 ZBrush 2026 保存的 ZTL（格式号不是 1009）", "en": "Not a ZTL saved by ZBrush 2026 (format is not 1009)", "ja": "ZBrush 2026 で保存された ZTL ではありません（フォーマット番号が 1009 ではありません）"},
    "err_no_2026_mesh": {"zh": "没有 2026 格式的网格块（2025 应能直接打开）", "en": "No 2026-format mesh blocks (ZBrush 2025 should open it directly)", "ja": "2026 形式のメッシュブロックがありません（ZBrush 2025 でそのまま開けるはずです）"},
    "err_chk_left26": {"zh": "校验失败：仍有 2026 格式网格块", "en": "Verification failed: 2026-format mesh blocks remain", "ja": "検証に失敗：2026 形式のメッシュブロックが残っています"},
    "note_to2025": {
        "zh": "只用于 ZBrush 2026 保存的文件：转成 2025 能打开的格式",
        "en": "Only for files saved by ZBrush 2026: converts them to a format 2025 can open",
        "ja": "ZBrush 2026 で保存したファイル専用：2025 で開ける形式に変換します",
    },
    "not_2026": {
        "zh": "源文件为 {ver}，不是 ZBrush 2026 保存的（没有 2026 格式的网格），ZBrush 2025 可以直接打开，无需转换。",
        "en": "The source is {ver}, not saved by ZBrush 2026 (no 2026-format meshes); ZBrush 2025 can open it directly, no conversion needed.",
        "ja": "ソースは {ver} で、ZBrush 2026 で保存されたものではありません（2026 形式のメッシュなし）。ZBrush 2025 でそのまま開けるため変換は不要です。",
    },
    "real25_done": {
        "zh": "已把 {meshes} 个 2026 网格块改为 2025 格式。输出：{name}（在 ZBrush 2025 中用 Tool > Load Tool 载入）",
        "en": "Converted {meshes} 2026 mesh block(s) to 2025 format. Output: {name} (load it in ZBrush 2025 with Tool > Load Tool)",
        "ja": "2026 のメッシュブロック {meshes} 個を 2025 形式に変換しました。出力：{name}（ZBrush 2025 で Tool > Load Tool から読み込んでください）",
    },
    "zpr_tool_used": {
        "zh": "取 ZPR 里正在使用的工具「{tool}」。",
        "en": "Took the tool in use in the ZPR, \"{tool}\".",
        "ja": "ZPR で使用中のツール「{tool}」を取り出しました。",
    },
    "zpr_none": {"zh": "ZPR 项目共 {n} 个工具，没有一个能转换。", "en": "The ZPR project has {n} tool(s); none could be converted.", "ja": "ZPR プロジェクトのツール {n} 個のうち、変換できたものはありません。"},
    "zpr_tool_fail": {"zh": "［工具 {i}「{tool}」未转换：{e}］", "en": "[Tool {i} \"{tool}\" not converted: {e}]", "ja": "［ツール {i}「{tool}」は変換されませんでした：{e}］"},
    "zpr_active": {"zh": "（画布上的当前工具）", "en": " (the active tool on the canvas)", "ja": "（キャンバス上の現在のツール）"},
    "err_no_mesh": {"zh": "没有找到网格数据块", "en": "No mesh data blocks found", "ja": "メッシュデータブロックが見つかりません"},
    "err_overwrite_src": {"zh": "输出文件不能覆盖源文件", "en": "The output file must not overwrite the source file", "ja": "出力ファイルで元ファイルを上書きすることはできません"},
    "err_pal_noend": {"zh": "工具面板块 @{at} 缺少结束标记", "en": "Tool palette block @{at} has no end marker", "ja": "ツールパレットブロック @{at} に終了マーカーがありません"},
    "err_overlap": {"zh": "改写区域重叠 @{a}/@{b}", "en": "Rewrite regions overlap @{a}/@{b}", "ja": "書き換え範囲が重なっています @{a}/@{b}"},
    "err_write": {
        "zh": "无法写入输出文件 {name}（可能正被 ZBrush 或其他程序占用，或为只读）：{e}",
        "en": "Can't write the output file {name} (it may be open in ZBrush or another program, or read-only): {e}",
        "ja": "出力ファイル {name} に書き込めません（ZBrush など他のプログラムで使用中か、読み取り専用の可能性）：{e}",
    },
    "err_chk_head": {"zh": "校验失败：文件头", "en": "Verification failed: file header", "ja": "検証に失敗：ファイルヘッダー"},
    "err_chk_align": {"zh": "校验失败：顶层块未对齐到文件末尾", "en": "Verification failed: top-level blocks don't line up with the end of the file", "ja": "検証に失敗：最上位ブロックがファイル末尾に揃っていません"},
    "err_chk_left": {"zh": "校验失败：仍有 2025 格式网格块", "en": "Verification failed: 2025-format mesh blocks remain", "ja": "検証に失敗：2025 形式のメッシュブロックが残っています"},
    "err_chk_count": {
        "zh": "校验失败：数据块数量 {a} -> {b}，面板块 {c} -> {d}",
        "en": "Verification failed: data blocks {a} -> {b}, palette blocks {c} -> {d}",
        "ja": "検証に失敗：データブロック数 {a} -> {b}、パレットブロック数 {c} -> {d}",
    },

    # ---------------- 日志 ----------------
    "name_detail": {"zh": "{name}：{d}", "en": "{name}: {d}", "ja": "{name}：{d}"},
    "lang_switched_to": {"zh": "界面语言已切换为 {name}", "en": "Interface language switched to {name}", "ja": "表示言語を {name} に切り替えました"},

    # ---------------- 能力报告（--report / 关于页） ----------------
    "rep_title": {"zh": "【ZBridge 跨代能力报告】", "en": "[ZBridge cross-version capability report]", "ja": "【ZBridge 世代間変換能力レポート】"},
    "rep_nodes": {"zh": "注册表版本节点数（代数层级）: {n}", "en": "Version nodes in the registry (generations): {n}", "ja": "レジストリのバージョンノード数（世代数）: {n}"},
    "rep_span": {"zh": "架构理论最大连续跨度（节点数-1）: {n} 代", "en": "Theoretical max consecutive span (nodes - 1): {n} generations", "ja": "設計上の最大連続スパン（ノード数-1）: {n} 世代"},
    "rep_verified": {"zh": "已验证直跳路径: {pairs}", "en": "Verified direct paths: {pairs}", "ja": "検証済みの直接パス: {pairs}"},
    "rep_none": {"zh": "无", "en": "none", "ja": "なし"},
    "rep_logic": {"zh": "层级关联方式（transfer logic）:", "en": "How generations connect (transfer logic):", "ja": "世代間の関連付け（transfer logic）:"},
    "rep_1": {"zh": "  1) 每一代 ZBrush 版本 = 谱系节点；版本注册表为单一真相源。",
              "en": "  1) Each ZBrush version = one node in the lineage; the version registry is the single source of truth.",
              "ja": "  1) ZBrush の各バージョン = 系譜上のノード。バージョンレジストリが唯一の信頼できる情報源です。"},
    "rep_2": {"zh": "  2) 相邻两代之间的'边'只改写那一代专属的字节标记（REV / REC / 头串）。",
              "en": "  2) An 'edge' between neighbouring generations rewrites only that generation's byte markers (REV / REC / header string).",
              "ja": "  2) 隣り合う世代間の「辺」は、その世代固有のバイトマーカー（REV / REC / ヘッダー文字列）だけを書き換えます。"},
    "rep_3": {"zh": "  3) 多级跨越 = 边链：source -> ... -> target，每跳仅改写一代标记，顺序流式落地。",
              "en": "  3) Multi-step jumps = a chain of edges: source -> ... -> target; each hop rewrites one generation's markers, streamed in order.",
              "ja": "  3) 複数世代のジャンプ = 辺の連鎖：source -> ... -> target。各ステップは 1 世代分のマーカーだけを順に書き換えます。"},
    "rep_4": {"zh": "  4) 集合内任意直接跳转：用户定义子集构成子图，引擎一次性应用该子集所需全部标记，",
              "en": "  4) Direct jumps within a set: a user-defined subset forms a subgraph; the engine applies all markers it needs at once,",
              "ja": "  4) セット内の直接ジャンプ：ユーザー定義のサブセットが部分グラフとなり、エンジンは必要なマーカーを一度に適用します。"},
    "rep_4b": {"zh": "     不要求线性、不要求连续，任一节点可直达同集合任意其他节点。",
               "en": "     with no need to be linear or consecutive — any node can reach any other node in the same set.",
               "ja": "     線形性・連続性は不要で、どのノードからも同じセット内の他のノードへ直接到達できます。"},
    "rep_5": {"zh": "  5) 未验证跨代链路被状态机拦截（major_incompatible），不静默写坏文件。",
              "en": "  5) Unverified cross-generation paths are blocked by the state machine (major_incompatible); files are never silently corrupted.",
              "ja": "  5) 未検証の世代間パスはステートマシンによってブロックされ（major_incompatible）、ファイルが黙って破損することはありません。"},
    "rep_lim": {"zh": "逼近上限说明：架构层面横跨全部已登记版本（最大连续 19 代）已就绪；",
                "en": "About the upper limit: the architecture already spans all registered versions (up to 19 consecutive generations);",
                "ja": "上限について：アーキテクチャ上は登録済みの全バージョン（最大 19 世代連続）に対応済みです。"},
    "rep_lim2": {"zh": "真实安全跨度随每代标记的验证逐步解锁，开发者可在 BY_ID / DIRECT_MARKERS 中直接扩充。",
                 "en": "the real safe span unlocks as each generation's markers are verified; developers can extend BY_ID / DIRECT_MARKERS directly.",
                 "ja": "安全なスパンは各世代のマーカー検証に伴って解放され、開発者は BY_ID / DIRECT_MARKERS を直接拡張できます。"},

    # ---------------- 自检（--selftest） ----------------
    "selftest_nodes": {"zh": "[self-test] 版本注册表节点数: {n}", "en": "[self-test] version registry nodes: {n}", "ja": "[self-test] バージョンレジストリのノード数: {n}"},
    "selftest_conv": {"zh": "[self-test] 2025->2022: {st} replacements= {n} out= {out}", "en": "[self-test] 2025->2022: {st} replacements= {n} out= {out}", "ja": "[self-test] 2025->2022: {st} replacements= {n} out= {out}"},
    "selftest_check": {"zh": "[self-test] 已落地 REV 1008: {a} | 无 2025 残留: {b}", "en": "[self-test] REV 1008 written: {a} | no 2025 left: {b}", "ja": "[self-test] REV 1008 書き込み済み: {a} | 2025 残留なし: {b}"},
    "selftest_block": {"zh": "[self-test] 2025->2018(未验证) 状态: {st} (应被拦截为 major_incompatible)",
                       "en": "[self-test] 2025->2018 (unverified) state: {st} (should be blocked as major_incompatible)",
                       "ja": "[self-test] 2025->2018（未検証）の状態: {st}（major_incompatible としてブロックされるはず）"},
    "selftest_report": {"zh": "[self-test] ---- 能力报告 ----", "en": "[self-test] ---- capability report ----", "ja": "[self-test] ---- 能力レポート ----"},

    # ---------------- 全量矩阵（--verify-all） ----------------
    "va_title": {"zh": "【ZBridge 全量跳转验证矩阵】", "en": "[ZBridge full jump verification matrix]", "ja": "【ZBridge 全ジャンプ検証マトリクス】"},
    "va_counts": {"zh": "版本节点数: {n}  |  有序版本对总数: {nn}  |  非自环对: {pairs}",
                  "en": "Version nodes: {n}  |  ordered pairs: {nn}  |  non-self pairs: {pairs}",
                  "ja": "バージョンノード数: {n}  |  順序付きペア総数: {nn}  |  自己ループ以外のペア: {pairs}"},
    "va_verified": {"zh": "ZBrush 保真度已验证(直跳): {k} 对 -> {pairs}", "en": "Verified in ZBrush (direct): {k} pair(s) -> {pairs}", "ja": "ZBrush で検証済み（直接）: {k} ペア -> {pairs}"},
    "va_blocked": {"zh": "未验证(安全闸门拦截, 需 --force): {k} 对", "en": "Unverified (blocked by the safety gate, needs --force): {k} pair(s)", "ja": "未検証（安全ゲートによりブロック、--force が必要）: {k} ペア"},
    "va_bad": {"zh": "强制改写后回读不一致(逻辑缺陷): {k} 对{tail}", "en": "Inconsistent read-back after forced rewrite (logic defects): {k} pair(s){tail}", "ja": "強制書き換え後の読み戻し不一致（ロジック欠陥）: {k} ペア{tail}"},
    "va_check": {"zh": "  <-- 需排查!", "en": "  <-- needs checking!", "ja": "  <-- 要確認!"},
    "va_legend": {"zh": "符号: . 自身  V 已验证直跳  ! 未验证(拦截/强制可跑)  ? 异常",
                  "en": "Legend: . self  V verified direct  ! unverified (blocked / runs with force)  ? error",
                  "ja": "記号: . 自身  V 検証済み直接  ! 未検証（ブロック／強制で実行可）  ? 異常"},
    "va_detail": {"zh": "逐对明细(method / 回读一致 / 改写处数)：", "en": "Per-pair details (method / read-back consistent / replacements):", "ja": "ペアごとの詳細（method / 読み戻し一致 / 書き換え数）："},
})
