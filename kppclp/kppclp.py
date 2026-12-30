#!/usr/bin/env python3
VERSION = "1.0.0"

import re
import shutil
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / "translate_contrib"
PLASMA_ROOT = Path.home() / ".local/share/plasma"

I18N_RE = re.compile(r'i18n(?:p|c|cp)?\s*\(\s*"((?:[^"\\]|\\.)*)"')

TYPE_DIRS = (
    ("plasmoids", "plasmoids"),
    ("wallpapers", "wallpapers"),
    ("kwin/effects", "kwin_effects"),
    ("kwin/scripts", "kwin_scripts"),
)

PREFIX_MAP = {
    "plasmoids": "plasma_applet_",
    "wallpapers": "plasma_wallpaper_",
    "kwin_effects": "kwin_effect_",
    "kwin_scripts": "kwin_script_",
}


def extract_strings(paths):
    strings = []
    for p in paths:
        if p.is_dir():
            files = [f for f in p.rglob("*") if f.suffix in (".qml", ".cpp", ".h") and "locale" not in f.parts]
        else:
            files = [p]
        for f in files:
            try:
                text = f.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for m in I18N_RE.finditer(text):
                s = m.group(1).replace('\\"', '"').replace("\\n", "\n")
                if s and s not in strings:
                    strings.append(s)
    return strings


def detect_type(path: Path):
    s = str(path.resolve())
    for rel, folder in TYPE_DIRS:
        if f"/plasma/{rel}/" in s:
            return folder
    return None


def po_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def write_po(path: Path, plugin_id: str, strings):
    lines = [
        'msgid ""',
        'msgstr ""',
        f'"Project-Id-Version: {plugin_id}\\n"',
        '"Language: zh_CN\\n"',
        '"MIME-Version: 1.0\\n"',
        '"Content-Type: text/plain; charset=UTF-8\\n"',
        '"Content-Transfer-Encoding: 8bit\\n"',
        '"Plural-Forms: nplurals=1; plural=0;\\n"',
        "",
    ]
    for s in strings:
        lines.append(f'msgid "{po_escape(s)}"')
        lines.append('msgstr ""')
        lines.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def scan_plasma_root():
    results = []
    if not PLASMA_ROOT.exists():
        return results
    for rel, folder in TYPE_DIRS:
        base = PLASMA_ROOT / rel
        if not base.exists():
            continue
        for d in sorted(base.iterdir()):
            if not d.is_dir():
                continue
            strings = extract_strings([d])
            if not strings:
                continue
            if list(d.rglob("*.mo")):
                continue
            results.append((d.name, d, strings, folder))
    return results


def scan_custom(target: Path):
    if not target.exists():
        print(f"路径不存在：{target}")
        return []
    if target.is_file():
        strings = extract_strings([target])
        if not strings:
            return []
        return [(target.stem, target, strings, detect_type(target))]
    if target.is_dir():
        strings = extract_strings([target])
        if strings:
            return [(target.name, target, strings, detect_type(target))]
        results = []
        for d in sorted(target.iterdir()):
            if not d.is_dir():
                continue
            strings = extract_strings([d])
            if strings:
                results.append((d.name, d, strings, detect_type(d)))
        return results
    return []


def do_extract():
    mode = input("1. 自动扫描\n2. 指定路径\n选择：").strip()
    if mode == "1":
        candidates = scan_plasma_root()
    elif mode == "2":
        raw = input("输入路径：").strip()
        candidates = scan_custom(Path(raw).expanduser())
    else:
        print("无效选择")
        return

    if not candidates:
        print("未找到可提取的插件")
        return

    for i, (pid, _, strings, _) in enumerate(candidates, 1):
        print(f"{i}. {pid}（{len(strings)} 条）")

    sel = input("输入序号或 all（q 退出）：").strip().lower()
    if sel == "q" or not sel:
        return

    if sel == "all":
        targets = candidates
    else:
        try:
            targets = [candidates[int(sel) - 1]]
        except (ValueError, IndexError):
            print("无效序号")
            return

    if input(f"\n保存 {len(targets)} 个插件为 zh_CN.po？（y/n）：").strip().lower() != "y":
        return

    for pid, _, strings, folder in targets:
        out_dir = OUT_DIR / folder / pid if folder else OUT_DIR / pid
        write_po(out_dir / "zh_CN.po", pid, strings)
        print(f"已保存：{out_dir}")


def do_compile():
    if not OUT_DIR.exists() or not list(OUT_DIR.iterdir()):
        print(f"目录为空：{OUT_DIR}")
        return
    if not shutil.which("msgfmt"):
        print("缺少 msgfmt，请先安装：")
        print("  sudo apt install gettext")
        return
    for po in sorted(OUT_DIR.rglob("zh_CN.po")):
        d = po.parent
        pid = d.name
        folder = d.parent.name
        prefix = PREFIX_MAP.get(folder, "")
        out = d / f"{prefix}{pid}.mo"
        r = subprocess.run(["msgfmt", "-o", str(out), str(po)])
        if r.returncode == 0:
            print(f"编译成功：{out}")
        else:
            print(f"编译失败：{po}")


def main():
    print(f"KDE Plasma 插件汉化工具 v{VERSION} By: Xiaomo305Mua")
    print("1. 扫描并提取文本")
    print("2. 转换为 mo")
    choice = input("选择：").strip()
    if choice == "1":
        do_extract()
    elif choice == "2":
        do_compile()
    else:
        print("无效选择")


if __name__ == "__main__":
    main()
