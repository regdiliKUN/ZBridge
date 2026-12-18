[简体中文](README.md) | **English** | [日本語](README.ja.md)

# ZBridge — ZBrush Cross-Version File Bridge (standalone executable)

A desktop tool that converts ZBrush `.ztl` project files between ZBrush versions and exports to GoZ in one click.
It ships with 20 version nodes and supports **non-linear version jumps** (any version can go directly to any other version in the set).

> **v1.5.0 (2026-12-18)**: **ZPR project files** are supported: a `.zpr` saved by ZBrush 2024/2025/2026 becomes **one** 2022-format ZTL, `projectname_to2022.ztl`: the tool that was in use when the project was saved (extra tools such as the default sphere are skipped; scene settings such as materials, lights and the canvas are not converted).
> Mesh attachments are now mapped by absolute slot (42 slots per mesh in 2025, 38 in 2022), so meshes that were refused because their `(7)` / `(13,4)` layout was not in the rule table now convert:
> in a regression over 261 tools from local 2025 files, the 196 that already converted give byte-identical output to v1.4.1, 57 more now convert, and none regressed.
> Tested in ZBrush 2022.0.5: 9 tools / 67 SubTools from ZPR and ZTL files load with the same SubTool names and subdivision levels, and their OBJ exports match 2025 vertex for vertex (error 0).
> Files with a **mesh nested in the layer list** now convert too (2021/2022 files carry the same structure); tested in ZBrush 2022 with 2 tools / 14 SubTools, error 0.
> **ZBrush 2026** is supported: its mesh chunks are type 93, laid out exactly like the 2025 type 92, so the same rules apply; tested in ZBrush 2022 with 2 tools / 11 SubTools, OBJ exports match 2026 with error 0.
> New **2026 → 2025**: pick "ZBrush 2025" as the target and a ZTL / ZPR saved by 2026 becomes `name_to2025.ztl`, which 2025 opens (opening the 2026 file directly gives VERSION NUMBER ERROR). Everything except the mesh type is kept as is, so slot 33/41 data that 2022 cannot take converts too; tested in ZBrush 2025 with 2 tools / 11 SubTools, OBJ exports match 2026 with error 0.
> **ZTL / ZPR files saved by ZBrush 2024** are supported too: like 2022 they use format 1008, so they used to be skipped as "already old", but their mesh chunks are type 91 (the 2025 type 92 without the GUID), which 2022 cannot open; they are now converted with the same slot rules.
>
> **v1.4.1 (2026-12-10)**: conversion error reasons, the log and the `--report` / `--selftest` / `--verify-all` reports are now trilingual too; after switching language, existing log entries and results are shown again in the new language;
> Japanese wording polished after review. Tested in a Windows VM with English UI + Japanese region (code page 932).
>
> **v1.4.0 (2026-12-10)**: the interface is now available in Simplified Chinese / English / Japanese. It follows the system language by default and can be switched any time from the 🌐 drop-down at the top right (the choice is remembered);
> the file list, conversion results and log are kept when switching.
>
> **v1.3.0 (2026-12-10)**: brand-new interface (file list with automatic version detection, usage guide, remembered settings).
> Fixes the crash when dragging a .ztl into the window, plus several stability problems such as locked output files and conversions hanging on errors.
>
> **v1.2 (2026-11-23)**: real binary ZTL conversion, ZBrush 2025/2026 → 2022 format (opens in 2022/2023/2024).
> SubTools, subdivision levels and Stager stages are kept; tested in ZBrush 2022.0.5. v1.2 fixes the texture-mesh and `(7)`-type mesh rules of v1.1
> and handles the extra data added in 2025 (after removal, geometry is identical vertex by vertex). 166 of 198 local 2025 files convert.
> The "marker rewrite" of v1.0.0 only worked on synthetic test files, not on real ZTLs. See [docs/真实ZTL转换.md](docs/真实ZTL转换.md) (Chinese).

> If you find it useful, please give it a ⭐ Star!

---

## Authorship

| Item | Notes |
|---|---|
| **Original ZBrush plugin ZBridge 0.4.0** | **Author: Aniraiden.** Distributed as compiled `.zsc` + `ZBridgeData/*.dll`, not open source. **This repository contains none of its binaries and is not an official fork.** |
| This repository (standalone executable) | An engine and GUI re-implemented from the plugin's idea, extended to many versions and packaged as a standalone desktop program. |
| Version-marker calibration idea | Based on the community tool `ZTL2to22` (25 → 22 only). This implementation moves version markers into a **version registry**, removing the single-version limit and allowing multi-version, non-linear jumps. |

> If you are Aniraiden or hold rights to that plugin, please open an issue to discuss credit and licensing.

---

## Features

- **Multi-version conversion**: driven by a version registry with 20 nodes (`3.1 → 3.5 → 4.0 → 4R2 → 4R4 → 4R6 → 4R7 → 2018 → 2019 → 2020 → 2021 → 2021.5 → 2021.6 → 2022 → 2023 → 2023.1 → 2024 → 2024.1 → 2025 → 2026`)
- **Version jumps**: jump freely / randomly / in any combination within the preset set — **no need to be linear or consecutive**
- **One-click GoZ export**: the same single-button flow as ZTL conversion
- **Full state machine**: empty / in progress / failed / major-version incompatible
- **Safety gate**: unverified cross-generation paths are always blocked — **files are never silently corrupted**; only ticking "Force" lets them through
- **ZPR projects**: drop a 2024/2025/2026 `.zpr` and the tool that was in use becomes a 2022-format ZTL (`projectname_to2022.ztl`); load it in ZBrush 2022 with Tool > Load Tool
- **2026 → 2025**: pick "ZBrush 2025" as the target; only files saved by 2026 are processed, output `name_to2025.ztl`
- **Non-destructive output**: writes `originalname_to<version>.ztl` and leaves the original untouched
- **Interface language**: 简体中文 / English / 日本語. On first start it follows the system language (Chinese → Chinese, Japanese → Japanese, anything else → English); switch with the 🌐 drop-down at the top right. The choice is stored in the `lang` field of `zbridge_settings.json` (`auto` = follow system). Command-line `--convert` messages and the `--report` / `--selftest` / `--verify-all` reports use the same language

## Quick start

### Option 1: portable package (recommended, no Python needed)

Download `ZBridge_Portable_v1.5.0_win64.zip` from [Releases](../../releases/latest), unzip it and double-click **`ZBridge.exe`**.
The folder is self-contained; copy it to any machine or USB stick and run it with no external dependencies.

### Option 2: run from source

```bash
pip install -r requirements.txt     # at runtime only the standard library + Tkinter are used
python src/zbridge.py               # start the GUI
```

### Command-line mode

```bash
python src/zbridge.py --report      # print the maximum span and transfer-logic report
python src/zbridge.py --selftest    # headless self-test (detect / convert / block)
python src/zbridge.py --verify-all  # full 20x20 = 400 version-pair verification matrix
python src/zbridge.py --convert a.ztl b.zpr --out OUTDIR   # convert from the command line (ZTL / ZPR; --out is optional)
```

## Maximum span and transfer logic

- Each ZBrush version is a **node** in a lineage; the architectural maximum consecutive span = nodes − 1 = **19 generations**.
- **Edge = one generation's markers**: between two adjacent generations only that generation's byte markers (REV / REC / header string) are rewritten.
- **Multi-step jump = chain of edges**: `source → … → target`, each hop rewrites one generation's markers.
- **Direct jump within the set**: all required marker rewrites for a subset are applied at once — non-linear, non-consecutive.
- The real usable span depends on whether each generation's markers have been calibrated on real ZTLs — see "Limits" below.

## Verification status (honest notes)

| Item | Result |
|---|---|
| Version nodes | 20 (400 ordered pairs, 380 non-self) |
| **Direct jumps verified for fidelity in ZBrush** | **2 pairs**: `2025 ↔ 2022` |
| Unverified (blocked by the safety gate) | 378 pairs |
| Full-matrix logical consistency | **380 / 380 consistent, 0 logic defects** |
| Module fidelity tests | **43 / 43 passed** (13 modules, 7 documented deviations) |
| Portable package / shortcut checks | **16 / 16 passed** |

**Limits you must know**: ZTL is a proprietary ZBrush format; industrial-grade conversion needs the ZBrush C++ SDK and real format markers.
This program uses the proven "header marker rewrite" technique and keeps markers in an extensible registry. Apart from `2025 ↔ 2022`,
the other 378 pairs **are blocked rather than silently corrupting files** until real markers are filled in.

To unlock more versions, fill in the real REV / REC / header strings of the version in `BY_ID` / `DIRECT_MARKERS` in `src/zbridge.py`;
no architectural change is needed. Start with the 38 "adjacent one generation" edges.

## Repository layout

```
src/zbridge.py               main program (engine + GUI, no third-party dependencies)
src/zb_i18n.py               interface language table (Simplified Chinese / English / Japanese)
src/ztl2022.py               real ZTL conversion engine (2025/2026 → 2022)
src/zpr2022.py               ZPR projects: the tool in use, converted to a 2022 ZTL
tools/test_fidelity.py       modular fidelity test suite (43 assertions)
tools/audit_378.py           audit of each of the 378 unverified version pairs
tools/create_shortcut.py     create a desktop shortcut to the exe in the package
tools/verify_shortcut.py     check the four hard requirements of the shortcut (16 checks)
tools/parse_lnk.py           .lnk binary structure parser (MS-SHLink)
tools/render_report.py       render a structured report from test results
docs/说明.md                 full description (generations, transfer logic, packaging and verification) — Chinese
docs/测试报告.md             structured fidelity test report — Chinese
docs/全量跳转验证矩阵.txt     full verification output for all 400 version pairs
build.py                     build the portable folder package in one step
```

## Building the portable package

```bash
pip install pyinstaller
python build.py
```

Output goes to `dist/ZBridge/`: `ZBridge.exe` + `_internal/` (all dependencies). Double-click to run; no external Python needed.

## License

The code in this repository is licensed under **AGPL-3.0** (see `LICENSE`).
Note: AGPL-3.0 only covers the code and documents in this repository; **the original ZBrush plugin ZBridge 0.4.0 (by Aniraiden)
is not in this repository and remains the property of its author**.
