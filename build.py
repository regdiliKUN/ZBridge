# -*- coding: utf-8 -*-
"""
一键构建 ZBridge 绿色目录包。

产物 dist/ZBridge/：
    ZBridge.exe      真正的可执行入口（内嵌多尺寸图标 + 版本信息）
    _internal/       Python 运行时、Tkinter/Tcl-Tk、全部依赖、图标资源
    zbridge.ico      图标副本（文件夹图标 / 手动建快捷方式时可用）
    desktop.ini      让文件夹本身也显示 ZBridge 图标

使用 --onedir 而非 --onefile：onefile 运行时会把依赖解压到临时目录，
快捷方式实际指向的就不是包内那个 exe；onedir 才是真正的绿色目录包。

用法:
    pip install pyinstaller pillow
    python build.py            # 重新生成图标并构建
    python build.py --zip      # 另外打包 ZBridge_Portable_v<版本>_win64.zip
"""
import os
import re
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = os.path.join(ROOT, "src")
SRC = os.path.join(SRC_DIR, "zbridge.py")
ASSETS = os.path.join(SRC_DIR, "assets")
ICON = os.path.join(ASSETS, "zbridge.ico")
DIST = os.path.join(ROOT, "dist")
BUILD = os.path.join(ROOT, "build")


def app_version():
    m = re.search(r'^APP_VERSION = "([\d.]+)"', open(SRC, encoding="utf-8").read(), re.M)
    return m.group(1) if m else "0.0.0"


def write_version_file(ver):
    nums = (ver.split(".") + ["0"] * 4)[:4]
    tup = ", ".join(nums)
    path = os.path.join(BUILD, "version_info.txt")
    os.makedirs(BUILD, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers=({tup}), prodvers=({tup}), mask=0x3f, flags=0x0,
                    OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('080404b0', [
      StringStruct('CompanyName', 'ZBridge'),
      StringStruct('FileDescription', 'ZBridge - ZBrush 跨版本 ZTL 转换'),
      StringStruct('FileVersion', '{ver}'),
      StringStruct('InternalName', 'ZBridge'),
      StringStruct('OriginalFilename', 'ZBridge.exe'),
      StringStruct('ProductName', 'ZBridge'),
      StringStruct('ProductVersion', '{ver}')])]),
    VarFileInfo([VarStruct('Translation', [0x0804, 1200])])
  ]
)
""")
    return path


def main():
    if not os.path.isfile(SRC):
        print("ERROR: 找不到源码:", SRC)
        sys.exit(1)

    # 1) 图标：每次构建都从 tools/make_icon.py 重新生成（需要 Pillow）；失败则沿用现有图标
    try:
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make_icon.py")], check=True)
    except Exception as e:
        if not os.path.isfile(ICON):
            print("ERROR: 生成图标失败且没有现成图标:", e)
            sys.exit(1)
        print("WARN: 生成图标失败，沿用现有图标:", e)

    ver = app_version()
    vfile = write_version_file(ver)
    sep = os.pathsep
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onedir",            # 目录包（不是单文件）
        "--windowed",          # 无控制台窗口
        "--name", "ZBridge",
        "--icon", ICON,        # exe 内嵌图标：资源管理器、桌面、任务栏、下载后的文件都显示它
        "--version-file", vfile,
        "--clean", "--noconfirm",
        "--distpath", DIST,
        "--workpath", BUILD,
        "--specpath", BUILD,
        "--paths", SRC_DIR,
        "--hidden-import", "ztl2022",
        "--hidden-import", "zpr2022",
        "--hidden-import", "zb_i18n",
        "--add-data", os.path.join(SRC_DIR, "template2022.bin") + sep + ".",
        "--add-data", os.path.join(SRC_DIR, "template2025.bin") + sep + ".",
        "--add-data", os.path.join(ASSETS, "zbridge.ico") + sep + "assets",
        "--add-data", os.path.join(ASSETS, "zbridge.png") + sep + "assets",
        "--add-data", os.path.join(ASSETS, "zbridge_64.png") + sep + "assets",
        SRC,
    ]
    print("执行命令:\n  " + " ".join(cmd) + "\n")
    r = subprocess.run(cmd, cwd=ROOT)
    if r.returncode != 0:
        print("构建失败，退出码:", r.returncode)
        sys.exit(r.returncode)

    pkg = os.path.join(DIST, "ZBridge")
    exe = os.path.join(pkg, "ZBridge.exe")
    if not os.path.isfile(exe):
        print("构建结束但未找到 exe:", exe)
        sys.exit(1)

    # 2) 包体附带图标、desktop.ini（文件夹图标）与说明
    shutil.copy2(ICON, os.path.join(pkg, "zbridge.ico"))
    with open(os.path.join(pkg, "desktop.ini"), "w", encoding="utf-16") as f:
        f.write("[.ShellClassInfo]\nIconResource=ZBridge.exe,0\n"
                "InfoTip=ZBridge - ZBrush 跨版本 ZTL 转换\n")
    readme = os.path.join(ROOT, "docs", "便携版说明.md")
    if os.path.isfile(readme):
        shutil.copy2(readme, os.path.join(pkg, "说明.md"))
    for lic in ("LICENSE", "NOTICE"):       # AGPL-3.0：发布包附带许可证与署名
        if os.path.isfile(os.path.join(ROOT, lic)):
            shutil.copy2(os.path.join(ROOT, lic), os.path.join(pkg, lic + ".txt"))

    print("\n构建成功  v" + ver)
    print("  包体目录:", pkg)
    print("  主程序  :", exe)

    if "--zip" in sys.argv:
        z = os.path.join(DIST, f"ZBridge_Portable_v{ver}_win64.zip")
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
            for dp, _, fns in os.walk(pkg):
                for fn in fns:
                    full = os.path.join(dp, fn)
                    zf.write(full, os.path.join("ZBridge_Portable", os.path.relpath(full, pkg)))
        print("  发布压缩包:", z)


if __name__ == "__main__":
    main()
