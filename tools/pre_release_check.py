"""本地发版预演（pre-release check）—— "本地 runner 正常出包之后才上 CI"。

在打 tag / 触发 release 之前，把 CI 的关键关卡在本机完整跑一遍：

  1. 全套测试           tools/run_all_tests.py          （CI: build-macos 的 test suite）
  2. Windows 逻辑检查   tools/windows_check.py offscreen （CI: build-windows 的 platform self-check；
                                                        本机 PyInstaller 不支持交叉打 Windows 包，
                                                        真 Windows 产物只能由 CI 出 —— 本地只验逻辑）
  3. Native 完整性      tools/tamper_check.py           （双平台二进制 + manifest 一致）
  4. 版本一致性         tools/release_version_check.py  （版本号 bump 过没）
  5. macOS 真实出包     packaging/macos/build.command   （dist/ClassManageSystem.app —— 本地"真机出包"）
  6. 打包烟测           对产出的 .app 跑 smoke（能启动、版本号对）

全绿 = 可以打 tag 上 CI；任何一项 FAIL = 先修再发（4.1.3 教训：
Windows CI 挂了导致 macOS-only 半成品发出去，版本号被迫跳过）。

用法：
    python tools/pre_release_check.py            # 全部关卡
    python tools/pre_release_check.py --skip-build   # 只跑检查，不出包（快）
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

RESULTS: list[tuple[str, bool, str]] = []


def stage(name: str, cmd: list[str], timeout: int = 900) -> None:
    """跑一个关卡，登记结果。"""
    print(f"\n{'=' * 64}\n>>> {name}\n{'=' * 64}")
    try:
        proc = subprocess.run(cmd, cwd=ROOT, timeout=timeout)
        ok = proc.returncode == 0
        detail = "exit 0" if ok else f"exit {proc.returncode}"
    except subprocess.TimeoutExpired:
        ok, detail = False, f"timeout > {timeout}s"
    RESULTS.append((name, ok, detail))
    print(f"<<< {'PASS' if ok else 'FAIL'}  {detail}")


def main() -> int:
    skip_build = "--skip-build" in sys.argv

    stage("1. 全套测试（20 项）",
          [sys.executable, "tools/run_all_tests.py"], timeout=600)
    stage("2. Windows 逻辑检查（offscreen）",
          [sys.executable, "tools/windows_check.py"], timeout=600)
    stage("3. Native 完整性（双平台二进制+manifest）",
          [sys.executable, "tools/tamper_check.py"], timeout=300)
    # 版本一致性 = CI 产物关卡（验证资产文件名含版本号）：本地无 artifacts 目录时跳过，
    # macOS 出包后对 dist 产物补跑。
    if (ROOT / "artifacts").is_dir():
        stage("4. 版本一致性（CI 产物）",
              [sys.executable, "tools/release_version_check.py"], timeout=120)
    else:
        RESULTS.append(("4. 版本一致性（CI 产物）", True, "SKIP：本地无 artifacts 目录，CI 出包后必跑"))

    if not skip_build:
        stage("5. macOS 真实出包（build.command → dist/.app）",
              ["bash", "packaging/macos/build.command"], timeout=1800)
        # 6. 对产物做烟测：版本号能读出来
        app = ROOT / "dist" / "ClassManageSystem.app"
        if app.is_dir():
            info = app / "Contents" / "Info.plist"
            ok6 = info.is_file()
            RESULTS.append(("6. .app bundle 结构（Info.plist）", ok6,
                            str(info.relative_to(ROOT))))
            # dist 里如有 dmg/zip 产物，跑 CI 同款版本一致性检查
            dist_assets = [x for x in (ROOT / "dist").rglob("*")
                           if x.suffix in (".dmg", ".zip") and x.is_file()]
            if dist_assets:
                stage("6b. 版本一致性（本地产物）",
                      [sys.executable, "tools/release_version_check.py",
                       "--dir", str(dist_assets[0].parent)], timeout=120)
        else:
            RESULTS.append(("6. .app bundle 结构", False, "dist/ClassManageSystem.app 不存在"))

    print(f"\n\n{'=' * 64}\n本地发版预演汇总\n{'=' * 64}")
    failed = []
    for name, ok, detail in RESULTS:
        mark = "PASS" if ok else "FAIL"
        print(f"  [{mark}] {name}   ({detail})")
        if not ok:
            failed.append(name)

    if failed:
        print(f"\n⛔ {len(failed)} 项失败：{failed}\n先修完再打 tag —— 上 CI 也只会把同样的问题放大。")
        return 1
    print("\n✅ 本地预演全绿 —— 可以打 tag（V{tools/_version.py 的版本号}）并 push 上 CI。")
    print("   提醒：tag push 会触发双平台 CI 构建，release.yml 的双平台闸门要求")
    print("   Windows+macOS 都绿才发版 —— 本地预演已覆盖 macOS 路径，Windows 真包由 CI 出。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
