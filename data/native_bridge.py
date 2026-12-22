"""native_bridge —— 调用原生模块（cmd_native / cmd_native.exe）的 Python 侧封装。

设计约定：
    * 原生模块是**独立进程**，通过命令行参数与 stdin/stdout 通信；
    * Python 只传明文事件与链头，**不接触任何密钥**；
    * 所有命令输出单行 JSON，失败时返回错误类别码；
    * Windows 上必须带 CREATE_NO_WINDOW，否则每加一分都会闪一个黑框。

找不到原生模块时不抛到界面：调用方用 available() 判断，
并降级为“只读 + 状态栏提示”，避免课上打不开。
"""

from __future__ import annotations

import atexit
import base64
import json
import os
import subprocess
import sys
import threading

#: 与 native 侧的 PROTOCOL 对应；不一致时只警告，不阻断
EXPECTED_PROTOCOL = 1

#: Windows: 不弹出控制台窗口
_CREATE_NO_WINDOW = 0x08000000


class NativeError(Exception):
    """调用原生模块失败。"""


class NativeMissing(NativeError):
    """找不到可执行文件，或不可执行。"""


def _root() -> str:
    # 拆层后不再数 dirname 层数：从任意层向上找仓库根。
    from namepicker.paths import repo_root
    return repo_root()


def _exe_name(role: str) -> str:
    """role: "sign" | "verify"。"""
    if sys.platform == "win32":
        return f"cmd_{role}.exe"
    return f"cmd_{role}"


def native_path(role: str = "sign") -> str:
    """定位某个原生模块（sign/verify）；找不到抛 NativeMissing。"""
    name = _exe_name(role)
    candidates = []
    meipass = getattr(sys, "_MEIPASS", "")
    if meipass:
        candidates.append(os.path.join(meipass, "native", name))
        candidates.append(os.path.join(meipass, name))
    candidates.append(os.path.join(_root(), "native", name))
    candidates.append(os.path.join(os.path.dirname(sys.executable), "native", name))
    for path in candidates:
        if path and os.path.isfile(path):
            if sys.platform != "win32" and not os.access(path, os.X_OK):
                raise NativeMissing(f"not executable: {path}")
            return path
    raise NativeMissing(f"{name} not found; looked in: " + ", ".join(candidates))


def available() -> bool:
    """两个原生模块是否都可用（不抛异常）。"""
    try:
        native_path("sign")
        native_path("verify")
        return True
    except NativeMissing:
        return False


def _peer_args(role: str) -> list[str]:
    """显式告诉原生程序“另一个程序在哪”。

    C++ 侧虽然能从 argv[0] 推断，但 Windows 上要补 .exe、打包后路径也可能
    不同；由 Python 传绝对路径最稳。
    """
    other = "verify" if role == "sign" else "sign"
    try:
        return ["--peer", native_path(other)]
    except NativeMissing:
        return []


def _parse_response(out: str) -> dict:
    """解析 native 输出的一行 JSON（命令行与常驻模式共用）。"""
    out = (out or "").strip()
    try:
        data = json.loads(out.splitlines()[-1]) if out else {}
    except (ValueError, IndexError) as exc:
        raise NativeError(f"bad json: {out[:200]!r}") from exc
    if not isinstance(data, dict):
        raise NativeError("bad json shape")
    if data.get("ok") is True:
        proto = data.get("protocol")
        if proto is not None and int(proto) != EXPECTED_PROTOCOL:
            raise NativeError(f"protocol mismatch: native={proto} app={EXPECTED_PROTOCOL}")
        return data
    code = data.get("error", "UNKNOWN")
    if code in ("BAD_FP", "BAD_USAGE"):
        raise NativeError(f"native rejected arguments: {code}")
    return data


#: 常驻 native 进程（serve 模式）：省掉每次操作的 fork/exec（~2.2ms）。
#: CM_NATIVE_SERVE=0 可强制退回一次性调用（排障用）。
_SERVE_ENABLED = os.environ.get("CM_NATIVE_SERVE", "1") != "0"


class _Server:
    """一个常驻 native 进程：stdin/stdout 长连接，请求串行。

    协议（native/src/main.cpp serve_loop）：
      请求：argv 用 0x1F 连接 + 换行；数据行数 N；N 行 stdin 数据
      响应：一行 JSON
    """

    def __init__(self, role: str):
        exe = native_path(role)
        kwargs = {}
        if sys.platform == "win32":
            kwargs["creationflags"] = _CREATE_NO_WINDOW
        # bytes 管道（不用 text=True）：Windows 文本模式会把 \n 写成 \r\n，
        # 协议行尾多出 \r → argv/参数带 \r → serve 请求错乱。
        # bytes 管道 + 缓冲（bufsize=-1）：binary 下 bufsize=0 的 FileIO.readline
        # 会逐字节 read syscall（实测 0.5ms/次），换 buffered 后 ~0.05ms。
        self.proc = subprocess.Popen(
            [exe, "serve"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, bufsize=-1,
            **kwargs)
        self.lock = threading.Lock()

    def call(self, args: list[str], stdin_text: str, timeout: float = 20.0) -> dict:
        lines = stdin_text.splitlines() if stdin_text else []
        req = "\x1f".join(args) + "\n" + str(len(lines)) + "\n"
        if lines:
            req += "\n".join(lines) + "\n"
        payload = req.encode("utf-8")
        with self.lock:
            if self.proc.poll() is not None:
                raise NativeError("server exited")
            # 看门狗：serve 协议错位时 native 可能不再回任何行，readline 会
            # 无限阻塞 —— 加分在 GUI 线程里调用，那就是"假死"。超时杀掉进程，
            # readline 返回 EOF → 抛错 → _run 丢弃本 server 并回退一次性调用。
            # （一次性调用本身有自己的 timeout，行为与旧路径一致。）
            watchdog = threading.Timer(timeout, self.proc.kill)
            watchdog.daemon = True
            try:
                self.proc.stdin.write(payload)
                self.proc.stdin.flush()
                watchdog.start()
                out = self.proc.stdout.readline()
            finally:
                watchdog.cancel()
        if not out:
            raise NativeError("server closed")
        return _parse_response(out.decode("utf-8", "replace"))

    def close(self) -> None:
        try:
            self.proc.stdin.write(b"__QUIT__\n")
            self.proc.stdin.flush()
        except (OSError, ValueError):
            pass                                   # server 已死：直接杀，别让它喷 pipe 噪音
        try:
            self.proc.stdin.close()
            self.proc.stdout.close()
        except (OSError, ValueError):
            pass
        try:
            self.proc.wait(timeout=1)
        except Exception:                          # noqa: BLE001
            try:
                self.proc.kill()
            except Exception:                      # noqa: BLE001
                pass


_servers: dict[str, _Server] = {}
_servers_lock = threading.Lock()


def _get_server(role: str) -> _Server:
    with _servers_lock:
        srv = _servers.get(role)
        if srv is None:
            srv = _Server(role)
            _servers[role] = srv
        return srv


def _drop_server(role: str) -> None:
    with _servers_lock:
        srv = _servers.pop(role, None)
    if srv is not None:
        try:
            srv.close()
        except Exception:                          # noqa: BLE001
            pass


def _shutdown_servers() -> None:
    for r in list(_servers):
        _drop_server(r)


atexit.register(_shutdown_servers)


def _run_once(args: list[str], stdin_text: str | None, timeout: float,
              role: str) -> dict:
    exe = native_path(role)
    kwargs = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = _CREATE_NO_WINDOW
    try:
        proc = subprocess.run(
            [exe] + args,
            input=stdin_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=timeout,
            **kwargs,
        )
    except subprocess.TimeoutExpired as exc:
        raise NativeError(f"timeout after {timeout}s") from exc
    except OSError as exc:
        raise NativeError(str(exc)) from exc
    return _parse_response(proc.stdout or "")


def _run(args: list[str], stdin_text: str | None = None, timeout: float = 20.0,
         role: str = "sign") -> dict:
    # 常驻优先；进程死了/协议错 → 丢弃重建并回退一次性（安全兜底）
    if _SERVE_ENABLED:
        try:
            return _get_server(role).call(args, stdin_text or "", timeout=timeout)
        except Exception:                          # noqa: BLE001
            _drop_server(role)
    return _run_once(args, stdin_text, timeout, role)


_fp_cache: str | None = None


def fingerprint(refresh: bool = False) -> str:
    """取环境指纹（hex）。带缓存，避免每次加分都起进程。"""
    global _fp_cache
    if _fp_cache is not None and not refresh:
        return _fp_cache
    data = _run(["fingerprint"], timeout=5)
    fp = data.get("fp")
    if not fp:
        raise NativeError("missing fp")
    _fp_cache = str(fp)
    return _fp_cache


def reset_cache() -> None:
    global _fp_cache
    _fp_cache = None


def identity() -> bytes:
    """原生模块的 Ed25519 公钥（32 字节）。首启时钉进锚点。"""
    data = _run(["identity", "--fp", fingerprint()] + _peer_args("sign"), timeout=5)
    pub = base64.b64decode(data.get("pubkey", ""))
    if len(pub) != 32:
        raise NativeError("bad pubkey length")
    return pub


def state(records: list[bytes], plains: list[bytes]) -> dict:
    """让【验证器】用公钥验签并重放（不解密）。"""
    pairs = "\n".join(
        base64.b64encode(r).decode("ascii") + "," + base64.b64encode(p).decode("ascii")
        for r, p in zip(records, plains))
    pub = base64.b64encode(identity()).decode("ascii")
    return _run(["state", "--pubkey", pub] + _peer_args("verify"),
                stdin_text=pairs, timeout=30, role="verify")


def apply(records: list[bytes], op: str, ck: str | None = None,
          ck_out: str | None = None, chain_out: str | None = None,
          shadow_out: str | None = None, anchor_out: str | None = None,
          anchor_out2: str | None = None, anchor_digest: str | None = None,
          anchor_pubkey: str | None = None, anchor_repaired: int | None = None,
          **kwargs) -> dict:
    """让【签名器】执行操作；返回 record/plain/state。

    签名器只负责产生签名数据；是否采纳由验证器复核（见 ledger）。

    ck：可选的 checkpoint 输入。给了它，签名器从该状态 + MMR peaks 继续，
        **跳过全链重放**（O(1) 写）；records 也就没必要传（stdin 留空）。
    ck_out：写新 checkpoint（加密，含 State + MMR peaks + seq/head/ts）。
        格式只有 native 一份实现，Python 不解析二进制。
    """
    args = ["apply", "--fp", fingerprint(), "--op", op] + _peer_args("sign")
    if ck:
        args += ["--ck", ck]
    if ck_out:
        args += ["--ck-out", ck_out]
    if chain_out:
        args += ["--chain-out", chain_out]
    if shadow_out:
        args += ["--shadow-out", shadow_out]
    if anchor_out:
        args += ["--anchor-out", anchor_out]
        if anchor_digest is not None:
            args += ["--anchor-digest", str(anchor_digest)]
        if anchor_pubkey is not None:
            args += ["--anchor-pubkey", str(anchor_pubkey)]
        args += ["--anchor-repaired", str(int(anchor_repaired or 0))]
    if anchor_out2:
        args += ["--anchor-out2", anchor_out2]
    for key, value in kwargs.items():
        args += ["--" + key.replace("_", "-"), str(value)]
    lines = "" if ck else "\n".join(
        base64.b64encode(r).decode("ascii") for r in records)
    data = _run(args, stdin_text=lines, timeout=30, role="sign")
    if data.get("ok") is not True:
        raise NativeError(str(data.get("error", "APPLY_FAILED")))
    return data


def ck_build(records: list[bytes], ck_out: str) -> dict:
    """由全链构建 checkpoint（native 重放 + 写加密文件）。

    启动 verify 通过后调用：之后第一次 apply 就能走 checkpoint 快路径。
    """
    args = ["ck-build", "--fp", fingerprint(), "--ck-out", ck_out] + _peer_args("sign")
    lines = "\n".join(base64.b64encode(r).decode("ascii") for r in records)
    data = _run(args, stdin_text=lines, timeout=30, role="sign")
    if data.get("ok") is not True:
        raise NativeError(str(data.get("error", "CKP_BUILD")))
    return data


def ck_state(ck_path: str) -> dict:
    """从加密 checkpoint 直接读状态（O(log n) + State，不重放全链）。

    只能由签名器提供（它持有 master 解密 checkpoint）。可信性由调用方
    （ledger）通过「链文件大小 == meta 记录」保证。
    """
    args = ["ck-state", "--fp", fingerprint(), "--ck", ck_path] + _peer_args("sign")
    data = _run(args, timeout=10, role="sign")
    if data.get("ok") is not True:
        raise NativeError(str(data.get("error", "BAD_CHECKPOINT")))
    return data


def dump(records: list[bytes]) -> dict:
    """让签名器解密整条链，返回 plains/state/ts/head（供验证器使用）。"""
    lines = "\n".join(base64.b64encode(r).decode("ascii") for r in records)
    data = _run(["dump", "--fp", fingerprint()] + _peer_args("sign"),
                stdin_text=lines, timeout=30, role="sign")
    if data.get("ok") is not True:
        raise NativeError(str(data.get("error", "DUMP_FAILED")))
    return data


def migrate(records: list[bytes]) -> dict:
    """把 v1 链重签成 v2（迁移方案 A）。"""
    lines = "\n".join(base64.b64encode(r).decode("ascii") for r in records)
    data = _run(["migrate", "--fp", fingerprint()] + _peer_args("sign"),
                stdin_text=lines, timeout=60, role="sign")
    if data.get("ok") is not True:
        raise NativeError(str(data.get("error", "MIGRATE_FAILED")))
    return data


def repair(records: list[bytes]) -> dict:
    """把已有链重新签名（保留 seq/gen/ts）。

    用于修复早期版本对 gen>0 记录用错签名密钥留下的链。
    """
    lines = "\n".join(base64.b64encode(r).decode("ascii") for r in records)
    data = _run(["repair", "--fp", fingerprint()] + _peer_args("sign"),
                stdin_text=lines, timeout=120, role="sign")
    if data.get("ok") is not True:
        raise NativeError(str(data.get("error", "REPAIR_FAILED")))
    return data


def verify(records: list[bytes], plains: list[bytes],
           expect_seq: int | None = None) -> tuple[bool, bytes, str]:
    """只验签不重放；用于测试与快速检查。"""
    if not records:
        return False, b"", "EMPTY"
    pairs = "\n".join(
        base64.b64encode(r).decode("ascii") + "," + base64.b64encode(p).decode("ascii")
        for r, p in zip(records, plains))
    pub = base64.b64encode(identity()).decode("ascii")
    data = _run(["verify", "--pubkey", pub] + _peer_args("verify"),
                stdin_text=pairs, timeout=30, role="verify")
    if data.get("ok") is True:
        return True, base64.b64decode(data.get("head", "")), ""
    return False, b"", str(data.get("error", "UNKNOWN"))


def selftest() -> bool:
    for role in ("sign", "verify"):
        data = _run(["selftest"], timeout=10, role=role)
        if data.get("ok") is not True:
            return False
    return True
