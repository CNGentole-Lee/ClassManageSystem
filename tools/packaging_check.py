"""Static checks for the packaging setup (no build, no network).

Usage:
    python tools/packaging_check.py

Why: a packaging config can silently drift from the app (missing native module,
missing license, installer not shipped). These checks fail fast in CI instead of
producing an installer that runs in read-only mode.

Covers:
    1. both PyInstaller specs reference the native binary and fail fast without it;
    2. both specs bundle LICENSE, NOTICE and THIRD-PARTY-NOTICES.md;
    3. the native binaries exist for macOS and Windows;
    4. the Windows installer (Inno Setup) exists, ships the license, installs
       per-user (no admin) and points at the PyInstaller onedir output;
    5. the Windows CI workflow builds the installer and uploads it;
    6. the macOS build script produces a .dmg and checks the native module.

Exit code 0 = all passed, 1 = failure.
"""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _encoding import utf8_output  # noqa: E402

utf8_output()

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)

failed = []


def check(label, ok, detail=""):
    print(f"[{'OK  ' if ok else 'FAIL'}] {label}" + (f"  {detail}" if detail else ""))
    if not ok:
        failed.append(label)


def _tracked_native_files() -> set[str]:
    """仓库里 native/ 下实际被跟踪的文件名（不含子目录）。"""
    import subprocess
    try:
        out = subprocess.run(["git", "ls-files", "native/"], cwd=_ROOT,
                             capture_output=True, text=True, timeout=20)
        return {line.split("/")[-1] for line in out.stdout.splitlines() if line.strip()}
    except Exception:                                  # noqa: BLE001
        return set()


def read(rel: str) -> str:
    path = os.path.join(_ROOT, rel)
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def main() -> int:
    win_spec = read("packaging/windows/ClassManageSystem.spec")
    mac_spec = read("packaging/macos/ClassManageSystem.spec")
    iss = read("packaging/windows/installer.iss")
    workflow = read(".github/workflows/build-windows.yml")
    build_cmd = read("packaging/macos/build.command")

    # ---- 拆包回归：任何构建/CI 脚本都不得再读旧版本路径 -------------
    # 版本号是直接 sed/pathlib 读文件的（不走 import），兼容层救不了；
    # 漏改一处 CI 就会拿到空版本号，出包静默变坏。
    version_sources = [
        ("windows spec", win_spec), ("macos spec", mac_spec),
        ("macos build.command", build_cmd), ("build-windows.yml", workflow),
        ("build-macos.yml", read(".github/workflows/build-macos.yml")),
        ("release.yml", read(".github/workflows/release.yml")),
        ("bump_version.py", read("tools/bump_version.py")),
        ("_version.py", read("tools/_version.py")),
        ("make_installer.bat", read("packaging/windows/make_installer.bat")),
    ]
    stale = [label for label, text in version_sources
             if "namepicker/about_dialog.py" in text
             or 'os.path.join(_ROOT, "namepicker", "about_dialog.py")' in text
             or 'namepicker\\about_dialog.py' in text]
    check("no stale version path in build/CI scripts", not stale,
          "stale in: " + ", ".join(stale) if stale else "")

    # 拆包回归：CI 里的 manifest 路径与 macOS paths 触发器也要跟着新包走
    ci_texts = [read(".github/workflows/build-windows.yml"),
                read(".github/workflows/build-macos.yml"),
                read(".github/workflows/release.yml")]
    stale_manifest = [i for i, t in enumerate(ci_texts)
                      if "namepicker/native_manifest.py" in t]
    check("no stale native_manifest path in CI", not stale_manifest,
          "workflows: " + str(stale_manifest))
    mac_ci = read(".github/workflows/build-macos.yml")
    check("macOS builds locally on the self-hosted runner (manual dispatch only)",
          '["self-hosted", "macos-local"]' in mac_ci
          and "workflow_dispatch:" in mac_ci
          and "\n  push:" not in mac_ci
          and "\n  schedule:" not in mac_ci)
    check("macOS build self-checks the ad-hoc bundle signature",
          "codesign --verify --deep --strict" in mac_ci)
    check("macOS DMG uses the drag-to-Applications background builder",
          "build_dmg.sh" in build_cmd
          and "dmgbuild" in mac_ci
          and os.path.isfile(os.path.join(_ROOT, "packaging", "macos", "make_dmg_background.py")))

    # ---- specs ------------------------------------------------------
    for label, spec, exe in (
        ("windows", win_spec, "cmd_sign.exe"),
        ("macos", mac_spec, "cmd_sign"),
    ):
        check(f"{label} spec exists", bool(spec))
        check(f"{label} spec references {exe}", exe in spec)
        check(f"{label} spec fails fast without the native module",
              "raise SystemExit" in spec and "missing" in spec)
        check(f"{label} spec bundles LICENSE", '"LICENSE"' in spec)
        check(f"{label} spec bundles NOTICE", '"NOTICE"' in spec)
        check(f"{label} spec bundles third-party notices",
              "THIRD-PARTY-NOTICES.md" in spec)
        check(f"{label} spec bundles the native module license",
              '"native"' in spec and "LICENSE" in spec)
        # 拆包回归：spec 用 os.path.join(ROOT, <层>, "about_dialog.py") 直接读文件
        # 拿版本号（不走 import，兼容层救不了）。层目录写错会得到 0.0.0。
        import re as _re_ver
        _m = _re_ver.search(r'os\.path\.join\(ROOT,\s*"(\w+)",\s*"about_dialog\.py"\)', spec)
        check(f"{label} spec version source exists",
              bool(_m) and os.path.isfile(os.path.join(_ROOT, _m.group(1),
                                                       "about_dialog.py")),
              str(_m.group(1) if _m else "no version source"))

    # ---- native integrity manifest ---------------------------------
    manifest = read("data/native_manifest.py")
    check("native manifest exists", bool(manifest))
    import hashlib as _hashlib
    for rel in ("native/cmd_sign", "native/cmd_verify",
                "native/cmd_sign.exe", "native/cmd_verify.exe"):
        path = os.path.join(_ROOT, rel)
        if not os.path.isfile(path):
            continue
        digest = _hashlib.sha256(open(path, "rb").read()).hexdigest()
        check(f"manifest hash matches {rel}", digest in manifest, digest[:16])
        check(f"restore backup exists for {os.path.basename(path)}",
              os.path.isfile(os.path.join(_ROOT, "namepicker", "native_backup",
                                          os.path.basename(path) + ".gz")))

    # ---- native binaries -------------------------------------------
    for rel in ("native/cmd_sign", "native/cmd_verify",
                "native/cmd_sign.exe", "native/cmd_verify.exe"):
        check(f"{rel} exists", os.path.isfile(os.path.join(_ROOT, rel)))
    # 闭源要求：仓库里只能有二进制与 native/LICENSE，不能有构建脚本或源码
    tracked = _tracked_native_files()
    # 法务：native/LICENSE 必须带 libsodium 的 ISC 声明与全文
    native_license = read("native/LICENSE")
    check("native license carries the libsodium attribution",
          "libsodium" in native_license and "ISC" in native_license)
    check("native license includes the ISC text",
          "Permission to use, copy, modify" in native_license)
    check("native license names the current binaries",
          "cmd_sign" in native_license and "cmd_verify" in native_license
          and "cmd_native" not in native_license.replace("cmd_native、cmd_native.exe", ""))
    # 主 LICENSE 的 SCOPE 段必须在 Apache 全文之前
    main_license = read("LICENSE")
    check("main license states the scope before the Apache text",
          main_license.find("SCOPE OF THIS LICENSE") != -1
          and main_license.find("SCOPE OF THIS LICENSE") < main_license.find("Apache License"))
    _scope = main_license.split("TERMS AND CONDITIONS")[0]
    check("scope excludes native/", "native/" in _scope)

    check("native/ only ships binaries and the license",
          tracked <= {"LICENSE", "cmd_sign", "cmd_verify",
                      "cmd_sign.exe", "cmd_verify.exe"} and "LICENSE" in tracked,
          str(sorted(tracked)))
    check("native build scripts are not tracked",
          not any(t.endswith(".sh") or t.endswith(".txt") for t in tracked), str(sorted(tracked)))
    gi = read(".gitignore")
    check("new native binaries are not ignored",
          "native/cmd_sign" not in gi and "native/cmd_verify" not in gi)

    # ---- Windows installer -----------------------------------------
    check("installer script exists", bool(iss))
    check("installer ships LICENSE", "LicenseFile=" in iss and "LICENSE" in iss)
    check("installer installs per-user (no admin)",
          "PrivilegesRequired=lowest" in iss and "localappdata" in iss)
    check("installer packages the onedir output",
          r"dist\ClassManageSystem\*" in iss)
    check("installer creates start-menu and desktop shortcuts",
          "[Icons]" in iss and "autodesktop" in iss)
    check("installer has an uninstaller",
          "{uninstallexe}" in iss)
    check("installer version is injected at build time",
          "#ifndef MyAppVersion" in iss and "MyAppVersion" in iss)

    # ---- release workflow -------------------------------------------
    release = read(".github/workflows/release.yml")
    check("release workflow exists", bool(release))
    check("release workflow triggers after the build",
          "workflow_run" in release and "build-windows-installer" in release)
    check("release workflow can also be started manually",
          "workflow_dispatch" in release)
    check("release derives the tag from the version",
          'TAG="V${VER}"' in release)
    check("release retries uploads one by one",
          "for attempt in 1 2 3" in release and "failed to upload" in release)
    check("release downloads the build artifact by name",
          "ClassManageSystem-windows-x64" in release)
    check("release extracts the portable zip and checks contents",
          "unzip" in release and "cmd_sign.exe" in release
          and "cmd_verify.exe" in release)
    check("release has permission to write releases",
          "contents: write" in release)
    check("release uploads installer and portable zip",
          "*.exe" in release and "*.zip" in release)

    # ---- CI ---------------------------------------------------------
    check("windows spec builds a directory (ONEFILE = False)",
          "ONEFILE = False" in win_spec, "installer requires the onedir layout")
    check("workflow verifies the onedir package before running ISCC",
          "Verify PyInstaller produced a directory package" in workflow
          and "cmd_sign.exe" in workflow and "_internal\\native" in workflow)
    check("workflow builds the Inno Setup installer",
          "innosetup" in workflow and "ISCC" in workflow)
    # ISCC 的 /D 定义必须在脚本路径之前，否则会被当成第二个脚本文件
    iscc_line = next((l for l in workflow.splitlines() if "& $iscc" in l), "")
    check("ISCC receives /D before the script path",
          iscc_line.find('"/DMyAppVersion=') < iscc_line.find('installer.iss')
          and iscc_line.find('"/DMyAppVersion=') != -1, iscc_line.strip()[:80])
    check("workflow fails fast when ISCC fails", "LASTEXITCODE" in workflow)
    check("installer requires an absolute repo root",
          "#ifndef RepoRoot" in iss and "#error" in iss)
    check("installer does not rely on unnormalised dot-dot wildcards",
          "..\\..\\dist" not in iss and "..\\..\\LICENSE" not in iss)
    check("workflow passes an absolute RepoRoot to ISCC",
          "/DRepoRoot=$root" in workflow and "GITHUB_WORKSPACE" in workflow)
    check("local installer script exists",
          os.path.isfile(os.path.join(_ROOT, "packaging", "windows", "make_installer.bat")))

    build_bat = read("packaging/windows/build.bat")
    check("build.bat checks the directory package (not the old single exe)",
          "dist\\ClassManageSystem\\ClassManageSystem.exe" in build_bat)
    check("build.bat refuses to ship without both native modules",
          "_internal\\native\\cmd_sign.exe" in build_bat
          and "_internal\\native\\cmd_verify.exe" in build_bat)
    check("build.bat runs the chain tests", "ledger_check" in build_bat)
    check("build.bat builds the installer as the last step",
          "make_installer.bat" in build_bat)
    check("workflow uploads the installer",
          "Setup.exe" in workflow and "upload-artifact" in workflow)
    check("workflow builds a portable zip", "portable.zip" in workflow)
    check("workflow verifies both native modules before packaging",
          "cmd_sign.exe" in workflow and "cmd_verify.exe" in workflow
          and "selftest" in workflow)
    check("workflow runs tests headless", "QT_QPA_PLATFORM: offscreen" in workflow)

    # ---- macOS build script ----------------------------------------
    check("macOS build produces a dmg", "hdiutil create" in build_cmd and ".dmg" in build_cmd)
    check("macOS build checks both native modules",
          "cmd_sign" in build_cmd and "cmd_verify" in build_cmd)
    check("macOS build no longer depends on PyQt5", "PyQt5" not in build_cmd)

    # ---- release version gate (V4.1.0 incident regression) --------------
    check("make_version_json refuses to rename Setup.exe (no re-labelling)",
          "installer name mismatch" in read("tools/make_version_json.py"))
    check("release version gate script exists",
          os.path.isfile(os.path.join(_ROOT, "tools", "release_version_check.py")))
    check("release runs the version gate before publishing",
          "release_version_check.py" in release and "Verify artifacts match" in release)
    check("release checks build job conclusion, not just run conclusion",
          "build_job_conclusion" in release and 'select(.name == "build")' in release)
    check("skipped build skips release gracefully (no failure noise)",
          "should_publish" in release and "needs: gate" in release
          and "guard deferred" in release)
    check("release fails hard when artifact download fails",
          "artifact download failed" in release and "exit 1" in release)
    check("build-info records the commit SHA",
          "commit" in read("tools/make_build_info.py") and "GITHUB_SHA" in read("tools/make_build_info.py"))
    check("installer declares explicit version info",
          "VersionInfoVersion" in iss and "VersionInfoProductVersion" in iss)
    check("installer deletes the main exe on upgrade",
          "InstallDelete" in iss and "MyAppExeName" in iss.split("[InstallDelete]")[1])

    # ---- runtime data bundled (V4.1.1 follow-up: ja reading tables) --------
    for spec_label, spec_text in (("Windows", win_spec), ("macOS", mac_spec)):
        check(f"{spec_label} spec bundles ja reading data directory",
              '"resources/data")' in spec_text)
        check(f"{spec_label} spec bundles CJK font directory",
              '"resources/fonts")' in spec_text)

    # ---- no release noise from already-released versions (scheduled builds) ---
    check("release gate skips when tag already points elsewhere",
          "already points to" in release and "version already released" in release)
    check("release accepts Windows push and local macOS dispatch runs",
          "workflow_run.event == 'workflow_dispatch'" in release)
    check("release dereferences annotated tags before comparing commit SHA",
          'if [ "$tag_type" = "tag" ]' in release
          and 'git/tags/$tag_sha' in release)
    check("release downloads artifacts from the exact build run IDs",
          'win_id="${w_id:-}"' in release and 'mac_id="${m_id:-}"' in release
          and 'gh run download "${{ steps.runs.outputs.windows_run }}"' in release)
    check("Windows guard skips scheduled build for an already-released version",
          "already released; scheduled build skipped" in workflow
          and "refs/tags/V${ver}" in workflow)

    print("\n" + "=" * 60)
    if failed:
        print(f"{len(failed)} FAILED: {failed}")
        return 1
    print("ALL PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
