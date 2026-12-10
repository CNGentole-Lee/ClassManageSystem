"""发布闸门：确保即将发布的产物真的是当前版本、当前提交的构建。

为什么需要：
    V4.1.0 曾把 V4.0.0 的包改名后当新版发布（改名洗白 + 哈希背书），
    因为整条链路没有任何一步校验"产物是不是这次构建的"。本脚本在
    `make_version_json.py` 之后、上传之前运行，任何一项不符就 exit 1。

校验四项：
    1. 资产文件名包含当前 VERSION（Setup.exe / portable.zip / dmg）；
    2. portable.zip 内 build-info.txt 的 version == VERSION；
    3. 其中 commit（若有）== 期望的 head_sha（--commit 传入）；
    4. version.json 的 version / assets / sha256 与磁盘上的文件一致。

用法：
    python tools/release_version_check.py --dir artifacts \
        --commit "$SHA" [--version 4.1.0]

    --version 默认从 about_dialog.py 读；--commit 来自 release 的 head_sha。
    缺少 --commit 时跳过 commit 比对（本地手动检查用），但会打印提醒。
"""

import argparse
import hashlib
import json
import os
import re
import sys
import zipfile

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
sys.path.insert(0, _HERE)
sys.path.insert(0, _ROOT)

from _encoding import utf8_output  # noqa: E402

utf8_output()

from _version import app_version  # noqa: E402


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def find_files(root: str, patterns: tuple[str, ...]) -> list[str]:
    out = []
    for base, _dirs, files in os.walk(root):
        for name in files:
            lower = name.lower()
            if any(lower.endswith(p) for p in patterns):
                out.append(os.path.join(base, name))
    return sorted(out)


def build_info_from_zip(path: str) -> dict | None:
    """从 portable.zip 里找 build-info.txt（可能在根、_internal/ 下）。"""
    try:
        with zipfile.ZipFile(path) as zf:
            for info in zf.infolist():
                if info.filename.lower().endswith("build-info.txt"):
                    with zf.open(info) as fh:
                        return json.loads(fh.read().decode("utf-8", "replace"))
    except (OSError, zipfile.BadZipFile, ValueError):
        return None
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="artifacts", help="产物根目录")
    ap.add_argument("--commit", default="", help="期望的构建提交 SHA")
    ap.add_argument("--version", default="", help="期望版本（默认读源码）")
    ap.add_argument("--allow-missing-build-info", action="store_true",
                    help="允许 portable 缺少 build-info（仅调试用，CI 不要加）")
    args = ap.parse_args()

    version = args.version or app_version()
    commit = args.commit.strip()
    root = os.path.abspath(args.dir)
    if not os.path.isdir(root):
        print(f"[FAIL] artifact dir not found: {root}")
        return 1

    errors: list[str] = []
    notes: list[str] = []

    # ---- 1. 资产文件名必须含当前版本 ----
    assets = find_files(root, ("setup.exe", "portable.zip", ".dmg", "macos.zip"))
    if not assets:
        print("[FAIL] no installer assets found")
        return 1
    for path in assets:
        name = os.path.basename(path)
        if version not in name:
            errors.append(f"asset name lacks version {version}: {name}")
        else:
            print(f"[OK  ] name: {name}")

    # ---- 2/3. portable.zip 内 build-info 的 version / commit ----
    portables = [p for p in assets if p.lower().endswith("portable.zip")]
    for zp in portables:
        info = build_info_from_zip(zp)
        if info is None:
            if args.allow_missing_build_info:
                notes.append(f"build-info.txt missing in {os.path.basename(zp)} (allowed)")
            else:
                errors.append(f"build-info.txt missing in {os.path.basename(zp)}")
            continue
        got_ver = str(info.get("version", "")).strip()
        if got_ver != version:
            errors.append(f"{os.path.basename(zp)}: build-info version {got_ver!r} != {version!r}")
        else:
            print(f"[OK  ] build-info version: {got_ver}")
        got_commit = str(info.get("commit", "")).strip()
        if commit:
            if not got_commit:
                errors.append(f"{os.path.basename(zp)}: build-info has no commit (expected {commit})")
            elif not got_commit.startswith(commit) and not commit.startswith(got_commit):
                errors.append(f"{os.path.basename(zp)}: build-info commit {got_commit[:8]} != {commit[:8]}")
            else:
                print(f"[OK  ] build-info commit: {got_commit[:8]}")
        elif got_commit:
            notes.append(f"build-info commit {got_commit[:8]} not checked (no --commit)")
    if not portables:
        notes.append("no portable.zip found; build-info check skipped")

    # ---- 4. version.json 与磁盘一致 ----
    vj = os.path.join(root, "version.json")
    if os.path.isfile(vj):
        try:
            data = json.loads(open(vj, encoding="utf-8").read())
        except (OSError, ValueError) as exc:
            errors.append(f"version.json unreadable: {exc}")
            data = None
        if data is not None:
            if str(data.get("version", "")) != version:
                errors.append(f"version.json version {data.get('version')!r} != {version!r}")
            else:
                print(f"[OK  ] version.json version: {version}")
            by_name = {os.path.basename(p): p for p in assets}
            for key, name in (data.get("assets") or {}).items():
                disk = by_name.get(name)
                if not disk:
                    errors.append(f"version.json asset {name} not found on disk")
                    continue
                want = (data.get("sha256") or {}).get(key, "")
                got = sha256(disk)
                if want != got:
                    errors.append(f"version.json sha256 mismatch for {name}: {want[:12]} != {got[:12]}")
                else:
                    print(f"[OK  ] sha256: {name} {got[:12]}")
    else:
        notes.append("version.json not found; manifest check skipped")

    if notes:
        print("\nNotes:")
        for n in notes:
            print(f"  - {n}")
    if errors:
        print("\n[FAIL] release version check failed:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("\n[OK  ] release version check passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
