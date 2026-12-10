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
        "zh": "已转换 {meshes} 个网格块、{palettes} 个工具面板参数块，Stager 阶段随网格数据一起保留。输出：{name} {note}",
        "en": "Converted {meshes} mesh block(s) and {palettes} tool palette block(s); Stager states kept with the mesh data. Output: {name} {note}",
        "ja": "メッシュブロック {meshes} 個、ツールパレットブロック {palettes} 個を変換しました。Stager の状態はメッシュデータと一緒に保持されます。出力：{name} {note}",
    },
    "src_missing": {"zh": "源文件不存在", "en": "Source file does not exist", "ja": "ソースファイルが存在しません"},
    "unknown_version": {
        "zh": "无法识别源文件版本（非 ZTL 或未知头）",
        "en": "Can't identify the source version (not a ZTL or unknown header)",
        "ja": "ソースのバージョンを識別できません（ZTL ではないか、不明なヘッダー）",
    },
    "same_version": {
        "zh": "源与目标版本相同，无需转换",
        "en": "Source and target versions are the same; nothing to convert",
        "ja": "ソースとターゲットのバージョンが同じため、変換不要です",
    },
    "no_markers": {
        "zh": "未注册 {src}->{dst} 的标记，跨代链路缺失",
        "en": "No markers registered for {src}->{dst}; the cross-version chain is missing",
        "ja": "{src}->{dst} のマーカーが未登録です（世代間チェーンが欠落）",
    },
    "unverified_path": {
        "zh": "路径 {src}->{dst} 含未验证跨代标记，强制写出可能损坏文件。勾选'强制'或补全注册表标记后重试。",
        "en": "Path {src}->{dst} contains unverified markers; forcing it may corrupt the file. Tick 'Force' or complete the registry markers and retry.",
        "ja": "パス {src}->{dst} には未検証のマーカーが含まれ、強制するとファイルが壊れる可能性があります。「強制」にチェックするか、レジストリのマーカーを補ってから再試行してください。",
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
        "en": " [Note: contains unverified markers, please open and check in the target ZBrush]",
        "ja": " ［注意：未検証のマーカーを含みます。ターゲットの ZBrush で開いて確認してください］",
    },
    "exception": {"zh": "异常：{e}", "en": "Error: {e}", "ja": "例外：{e}"},
    "goz_done": {"zh": "GOZ 已导出：{name}", "en": "GOZ exported: {name}", "ja": "GOZ を書き出しました：{name}"},
    "goz_fail": {"zh": "GOZ 导出失败：{e}", "en": "GOZ export failed: {e}", "ja": "GOZ の書き出しに失敗しました：{e}"},
    "cli_done": {"zh": "完成：{ok}/{n} 成功", "en": "Done: {ok}/{n} succeeded", "ja": "完了：{ok}/{n} 成功"},

    # ---------------- 文件识别 ----------------
    "ver_unknown": {"zh": "未知", "en": "Unknown", "ja": "不明"},
    "already_old": {
        "zh": "已是 2024 及更早格式，无需转换",
        "en": "Already in 2024-or-earlier format; no conversion needed",
        "ja": "すでに 2024 以前の形式のため、変換不要です",
    },
    "fmt_unsupported": {"zh": "格式号 {fmt} 暂不支持", "en": "Format {fmt} is not supported yet", "ja": "フォーマット番号 {fmt} は未対応です"},
    "test_file": {"zh": "{sid}（测试文件）", "en": "{sid} (test file)", "ja": "{sid}（テストファイル）"},
    "not_ztl": {"zh": "不是 ZBrush ZTL 文件", "en": "Not a ZBrush ZTL file", "ja": "ZBrush の ZTL ファイルではありません"},
    "cannot_read": {"zh": "无法读取：{e}", "en": "Can't read: {e}", "ja": "読み込めません：{e}"},
    "header_bad": {"zh": "文件头无法解析：{e}", "en": "Can't parse file header: {e}", "ja": "ファイルヘッダーを解析できません：{e}"},

    # ---------------- 状态 ----------------
    "st_empty": {"zh": "就绪", "en": "Ready", "ja": "準備完了"},
    "st_in_progress": {"zh": "转换中", "en": "Converting", "ja": "変換中"},
    "st_done": {"zh": "完成", "en": "Done", "ja": "完了"},
    "st_partial": {"zh": "部分完成", "en": "Partly done", "ja": "一部完了"},
    "st_failure": {"zh": "失败", "en": "Failed", "ja": "失敗"},
    "st_major_incompatible": {"zh": "版本不兼容", "en": "Incompatible", "ja": "バージョン非互換"},
    "st_cancelled": {"zh": "已中止", "en": "Stopped", "ja": "中止しました"},
    "row_ready": {"zh": "可转换", "en": "Convertible", "ja": "変換可"},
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
    "nav_lab": {"zh": "版本实验室", "en": "Version Lab", "ja": "バージョン実験室"},
    "nav_log": {"zh": "运行日志", "en": "Log", "ja": "ログ"},
    "nav_about": {"zh": "关于", "en": "About", "ja": "このアプリについて"},
    "side_tip": {
        "zh": "提示：可直接把 .ztl\n文件拖进本窗口",
        "en": "Tip: you can drag\n.ztl files into\nthis window",
        "ja": "ヒント：.ztl ファイルを\nこのウィンドウに\nドラッグできます",
    },
    "status_hint": {
        "zh": "源文件不会被修改 · 输出为 原名_to<版本>.ztl",
        "en": "Source files are never modified · output: name_to<version>.ztl",
        "ja": "元ファイルは変更されません · 出力：元の名前_to<版>.ztl",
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
    "chk_goz": {"zh": "同时打包为 .goz", "en": "Also pack as .goz", "ja": ".goz にもまとめる"},
    "chk_force": {
        "zh": "强制转换未验证的结构（不推荐，输出可能打不开）",
        "en": "Force unverified structures (not recommended; output may not open)",
        "ja": "未検証の構造も強制変換（非推奨・開けない可能性あり）",
    },
    "btn_go": {"zh": "开始转换", "en": "Convert", "ja": "変換開始"},
    "btn_stop": {"zh": "中止", "en": "Stop", "ja": "中止"},
    "btn_open_out": {"zh": "打开输出文件夹", "en": "Open output folder", "ja": "出力フォルダーを開く"},
    "prog_hint": {"zh": "添加文件后点击「开始转换」", "en": "Add files, then click \"Convert\"", "ja": "ファイルを追加して「変換開始」をクリック"},
    "drop_main": {"zh": "点击添加 .ztl 文件，或把文件拖到这里", "en": "Click to add .ztl files, or drag them here", "ja": "クリックして .ztl を追加、またはここへドラッグ"},
    "drop_sub": {
        "zh": "也可以把文件直接拖到桌面上的 ZBridge 图标上打开",
        "en": "You can also drop files onto the ZBridge icon on your desktop",
        "ja": "デスクトップの ZBridge アイコンにファイルをドロップしても開けます",
    },
    "n_files": {"zh": "共 {n} 个文件，{ok} 个可转换", "en": "{n} file(s), {ok} convertible", "ja": "全 {n} 件、変換可 {ok} 件"},
    "n_skip": {"zh": "，{n} 个将跳过（选中查看原因）", "en": ", {n} will be skipped (select to see why)", "ja": "、{n} 件はスキップ（選択すると理由を表示）"},
    "dlg_out_dir": {"zh": "选择输出文件夹", "en": "Choose output folder", "ja": "出力フォルダーを選択"},
    "dlg_pick_files": {"zh": "选择 ZTL 文件", "en": "Choose ZTL files", "ja": "ZTL ファイルを選択"},
    "ft_ztl": {"zh": "ZBrush 工具文件", "en": "ZBrush tool files", "ja": "ZBrush ツールファイル"},
    "ft_all": {"zh": "所有文件", "en": "All files", "ja": "すべてのファイル"},
    "dlg_pick_folder": {
        "zh": "选择包含 .ztl 的文件夹（含子文件夹）",
        "en": "Choose a folder with .ztl files (subfolders included)",
        "ja": ".ztl を含むフォルダーを選択（サブフォルダーも含む）",
    },
    "busy_add": {"zh": "正在转换，请等待完成后再添加文件", "en": "Converting — wait until it finishes to add files", "ja": "変換中です。完了してからファイルを追加してください"},
    "no_ztl_found": {"zh": "没有找到 .ztl 文件", "en": "No .ztl files found", "ja": ".ztl ファイルが見つかりません"},
    "added_n": {"zh": "已添加 {n} 个文件", "en": "Added {n} file(s)", "ja": "{n} 件のファイルを追加しました"},
    "dbl_click_hint": {"zh": "    （双击打开所在位置）", "en": "    (double-click to show in folder)", "ja": "    （ダブルクリックで場所を開く）"},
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
        "ja": "20 のバージョンノード間のマーカー書き換え計画をデモします。合成テストファイルにのみ有効です。実際の .ztl は「ZTL 変換」ページを使ってください。",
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
        "en": "Icon: the bottom stroke of the Z is a bridge — orange (2025/2026) crosses to teal (2022).",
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
        "en": "✓  Meshes, subdivisions, SubTools, names, polygroups, textures, layers and Stager states are kept",
        "ja": "✓  メッシュ、サブディビジョン、サブツール、名前、ポリグループ、テクスチャ、レイヤー、Stager を保持",
    },
    "can_3": {
        "zh": "✓  源文件永不修改；写完做结构校验，校验失败不留下文件",
        "en": "✓  Source files are never modified; output is structure-checked and removed if the check fails",
        "ja": "✓  元ファイルは変更しません。書き出し後に構造を検証し、失敗したらファイルを残しません",
    },
    "can_4": {
        "zh": "✕  转到 2021 及更早版本；2022 → 2025 方向（2025 可直接打开 2022 文件）",
        "en": "✕  Not: converting to 2021 or older; 2022 → 2025 (2025 opens 2022 files directly)",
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
              "               results go to zbridge_cli.log in the current folder\n"
              "Self-test:     ZBridge.exe --selftest\n"
              "Report:        ZBridge.exe --report\n"
              "Settings file: {path}\n\n",
        "ja": "一括変換：ZBridge.exe --convert a.ztl b.ztl --to 2022 [--force]\n"
              "          結果はカレントフォルダーの zbridge_cli.log へ\n"
              "自己診断：ZBridge.exe --selftest\n"
              "能力レポート：ZBridge.exe --report\n"
              "設定ファイル：{path}\n\n",
    },
    "report_cli_only": {
        "zh": "",
        "en": "(The capability report is in Chinese; run ZBridge.exe --report to print it.)\n",
        "ja": "（能力レポートは中国語です。ZBridge.exe --report で表示できます。）\n",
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
        "en": "Click \"+ Add files\" or \"Add folder\" (subfolders included).\n\nFaster: drag .ztl files into the window,\nor onto the ZBridge icon on your desktop.\n\nThe list detects each file's version: only \"Convertible\" ones are processed;\ngrey ones are skipped — select one to see why.",
        "ja": "「＋ ファイルを追加」または「フォルダーを追加」（サブフォルダーも含む）をクリック。\n\nもっと早く：.ztl をウィンドウにドラッグするか、\nデスクトップの ZBridge アイコンにドロップ。\n\nリストは各ファイルのバージョンを自動判定します。「変換可」だけが処理され、\nグレーはスキップされます —— 選択すると理由が見られます。",
    },
    "onb_t2": {"zh": "第 2 步 · 选择目标版本", "en": "Step 2 · Choose the target", "ja": "ステップ 2 · ターゲットを選ぶ"},
    "onb_b2": {
        "zh": "选择 ZBrush 2022、2023 或 2024 —— 三者输出同一种格式。\n\n默认输出到源文件旁边，文件名为 原名_to2022.ztl；\n也可以指定一个输出文件夹，或顺带打包 .goz。\n\n「强制转换」只在你清楚风险时使用：输出可能无法打开。",
        "en": "Choose ZBrush 2022, 2023 or 2024 — all three write the same format.\n\nBy default the output goes next to the source as name_to2022.ztl;\nyou can also pick an output folder, or pack a .goz too.\n\nOnly use \"Force\" if you understand the risk: the output may not open.",
        "ja": "ZBrush 2022・2023・2024 から選択 —— どれも同じ形式で出力します。\n\n既定では元ファイルの隣に 元の名前_to2022.ztl として出力します。\n出力フォルダーの指定や .goz へのまとめも可能です。\n\n「強制変換」はリスクを理解している場合のみ：出力が開けないことがあります。",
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
    "btn_start_use": {"zh": "开始使用", "en": "Get started", "ja": "使い始める"},

    # ---------------- 其他 ----------------
    "mb_quit_t": {"zh": "退出", "en": "Quit", "ja": "終了"},
    "mb_quit": {
        "zh": "还有文件正在转换，确定退出？\n（正在转换的文件会作废，输出位置可能留下一个 .part 临时文件，可直接删除）",
        "en": "Files are still being converted. Quit anyway?\n(The file in progress will be discarded; a .part temp file may be left in the output folder and can be deleted.)",
        "ja": "まだ変換中のファイルがあります。終了しますか？\n（変換中のファイルは破棄され、出力先に .part 一時ファイルが残ることがあります。削除して構いません）",
    },
    "lang_busy": {"zh": "转换进行中，完成后再切换语言", "en": "Converting — switch language after it finishes", "ja": "変換中です。完了後に言語を切り替えてください"},
    "lang_switched": {"zh": "界面语言：简体中文", "en": "Interface language: English", "ja": "表示言語：日本語"},
}
