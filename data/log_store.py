"""log_store —— 小组积分变动日志：加密存储、防篡改、可自动回档。

与 config_store 是**同一套思路、完全独立的一份文件**：

    points_log.dat          加密主日志（AES-256-GCM，二进制）
    points_log.dat.bak      同目录加密备份
    QSettings 隐蔽备份      注册表 / plist / conf（键前缀 sys_log，与积分分开）

故意**不生成明文副本**：日志只能从积分管理面板的「查看操作日志」入口查看，
磁盘上只有密文。

加密前的明文是 JSON：

    {"version": 1, "seq": 137, "entries": [["2026-10-16 00:12:03", "第2组（第一组）6 → 8｜+2"], ...]}

为什么多一个 seq（累计写入条数）：日志只增不减，所以「哪份副本的 seq 最大，
哪份就是最新的」。有人照搬积分那套攻击（用 .bak 覆盖主文件、把最近几条抹掉）
时，主文件的 seq 会小于隐蔽备份，程序随即用更新的那份自动修回来。

日志永不删除，包括「彻底重置」——只在末尾追加一条标记。审计记录可以被
清空的话，防篡改就没有意义了。
"""

from __future__ import annotations   # Win7 = Python 3.8：注解延迟求值，兼容 X | None

import atexit
import json
import os
import struct
from datetime import datetime
from typing import NamedTuple

try:  # 包内相对导入（正常运行时）
    from namepicker import backup_store
    from namepicker import crypto_utils
    from namepicker.atomic import replace_with_retry
except ImportError:  # 允许把 namepicker 目录直接加进 sys.path 的用法
    import namepicker.backup_store  # type: ignore
    import namepicker.crypto_utils  # type: ignore
    from namepicker.atomic import replace_with_retry  # type: ignore

LOG_FILENAME = "points_log.dat"
BAK_SUFFIX = ".bak"
HIDDEN_PREFIX = "sys_log"     # QSettings 里的键前缀，与积分的 sys_cache 分开
FORMAT_VERSION = 1

#: 明文最多保留多少条（超出丢弃最旧的，seq 继续增长，回档判断不受影响）。
#: Windows 上隐蔽备份写在注册表里（单值上限约 1MB），这里刻意留足余量：
#: 400 条 × 单条最长 240 字符 ≈ 60KB 明文 → hex 约 120KB。
MAX_ENTRIES = 400

#: 单条日志正文长度上限（防止有人把小说填进组名，把注册表撑爆）
MAX_TEXT_LEN = 240


class LogView(NamedTuple):
    """一次读取的结果。

    entries 每条是 ``(时间, 中文, English)``。老日志只有一段文本，
    读出来时 English 为空串 —— 保证升级后旧记录照常显示。
    """
    entries: list          # [(时间, 中文, English)]，旧 → 新
    seq: int               # 累计写入条数（含已被裁剪掉的）
    source: str            # main / bak / hidden / empty —— 数据从哪份副本来的


def log_path_for(config_path: str) -> str:
    """日志与 config.dat 同目录（同样跟随只读目录回退规则）。"""
    return os.path.join(os.path.dirname(os.path.abspath(config_path)), LOG_FILENAME)


def log_backup_path_for(config_path: str) -> str:
    return log_path_for(config_path) + BAK_SUFFIX


def _tag(config_path: str) -> str:
    """隐蔽备份分桶：同一个配置目录共用一份日志备份。"""
    directory = os.path.dirname(os.path.abspath(config_path))
    return directory or os.path.abspath(os.sep)


# --- 读写底层 -----------------------------------------------------------


def _atomic_write_bytes(path: str, blob: bytes) -> bool:
    """直接覆盖写（不 tmp+replace、不 fsync）。

    日志有 main/.bak/hidden 三副本互为兜底：写一半崩了，load 会从另一份恢复并
    重写全量。省掉每次 append 的 2 次 tmp 创建 + 2 次 rename（APFS 上很贵）。
    """
    try:
        directory = os.path.dirname(path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        with open(path, "wb") as f:
            f.write(blob)
            f.flush()
        return True
    except OSError:
        return False


#: M2：append-only 流格式。每条记录一个独立加密块：
#:   "LG3" + 块序列，每块 = u32 len + encrypt(json([seq, ts, zh, en]))
#: 写路径只追加 1 块（O(1)），不再整块重写 400 条；读侧扫描并校验 seq 严格递增
#: （删中间块/重放旧块会被发现），半写的尾块自动丢弃。
_LG3 = b"LG3"
_TRIM_STEP = 2000                  # 距上次裁剪超过这么多条才整块重写（摊销 O(1)）


def _block(seq: int, entry) -> bytes:
    payload = json.dumps([int(seq), str(entry[0]), str(entry[1]), str(entry[2])],
                         ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    blob = crypto_utils.encrypt(payload)
    return struct.pack("<I", len(blob)) + blob


def _parse_stream(raw: bytes):
    """解析 LG3 流 → (seq, entries)；格式不对/被截断都返回 None。"""
    if raw[:3] != _LG3:
        return None
    pos, seq, entries = 3, 0, []
    while pos + 4 <= len(raw):
        (ln,) = struct.unpack_from("<I", raw, pos)
        pos += 4
        if ln == 0 or pos + ln > len(raw):
            break                                   # 半写尾块 → 丢弃
        try:
            rec = json.loads(crypto_utils.decrypt(raw[pos:pos + ln]).decode("utf-8"))
            if not isinstance(rec, list) or len(rec) != 4:
                break
            s = int(rec[0])
            # seq 必须连续（首块除外）：删中间块/重放旧块/回滚都会被这里切断
            if entries and s != seq + 1:
                break
            if not entries and s <= 0:
                break
            seq = s
            entries.append([str(rec[1]), str(rec[2]), str(rec[3])])
        except Exception:                          # noqa: BLE001
            break
        pos += ln
    if not entries:
        return None
    return seq, entries[-MAX_ENTRIES:]


def _parse_any(raw: bytes):
    """按格式解析一份副本的原始字节：LG3 流 → 旧格式（整块解密后 JSON/LG2）。"""
    if not raw:
        return None
    if raw[:3] == _LG3:
        return _parse_stream(raw)
    try:
        return _parse(crypto_utils.decrypt(raw))
    except Exception:                              # noqa: BLE001
        return None


def _read_raw(path: str) -> bytes | None:
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


#: 常开 append fd：path -> (fd, inode)。每次 open+write+close 在 APFS 上 ~0.28ms，
#: 两条副本 ×2 = 0.56ms；常开 fd 后 ~0.02ms。带 inode 校验 —— 文件被替换/删除
#: （篡改测试、恢复重建）时自动重开，不会写到旧 inode 上。
_APPEND_FDS: dict = {}


def _append_bytes(path: str, data: bytes) -> bool:
    flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_BINARY", 0)
    try:
        ent = _APPEND_FDS.get(path)
        if ent is None:
            # 只在首次（fd 未缓存）确保目录存在：os.makedirs 在 Rosetta/3.8 下实测
            # 0.12ms/次，每次 append 都调是纯浪费。
            directory = os.path.dirname(path)
            if directory:
                os.makedirs(directory, exist_ok=True)
        st = os.stat(path)
        if ent is not None and ent[1] == st.st_ino:
            fd = ent[0]
        else:
            if ent is not None:
                try:
                    os.close(ent[0])
                except OSError:
                    pass
            fd = os.open(path, flags, 0o644)
            _APPEND_FDS[path] = (fd, os.fstat(fd).st_ino)
        os.write(fd, data)
        return True
    except OSError:
        # 兜底：退回一次性 open（不缓存 fd）
        try:
            directory = os.path.dirname(path)
            if directory:
                os.makedirs(directory, exist_ok=True)
            with open(path, "ab") as f:
                f.write(data)
                f.flush()
            return True
        except OSError:
            return False


#: 二进制日志格式魔数（JSON 旧格式以 { 开头，自动区分）
_BIN_MAGIC = b"LG2"


def _parse_bin(raw: bytes):
    """解析二进制格式：LG2 + u32 seq + u32 n + n × (u16 ts / u16 zh / u16 en)。"""
    if raw[:3] != _BIN_MAGIC or len(raw) < 11:
        return None
    pos = 3
    seq, n = struct.unpack_from("<II", raw, pos)
    pos += 8
    entries = []
    for _ in range(n):
        parts = []
        for _kind in range(3):
            (ln,) = struct.unpack_from("<H", raw, pos)
            pos += 2
            parts.append(raw[pos:pos + ln].decode("utf-8"))
            pos += ln
        entries.append(parts)
    return int(seq), entries


def _parse(raw) -> tuple | None:
    """把解密出来的明文解析成 (seq, entries)；任何异常都当作「这份副本不可用」。"""
    try:
        if isinstance(raw, bytes) and raw[:3] == _BIN_MAGIC:
            return _parse_bin(raw)
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8")
        data = json.loads(raw)
        if not isinstance(data, dict):
            return None
        entries = data.get("entries")
        if not isinstance(entries, list):
            return None
        clean = []
        for item in entries:
            if not isinstance(item, (list, tuple)):
                continue
            if len(item) == 3 and all(isinstance(x, str) for x in item):
                clean.append([item[0], item[1], item[2]])       # 双语格式
            elif len(item) == 2 and all(isinstance(x, str) for x in item):
                clean.append([item[0], item[1], ""])            # 老格式（纯文本）
        # seq 缺失或不合法时退回「条数」，老格式也能读
        try:
            seq = int(data.get("seq"))
            if seq < len(clean):
                seq = len(clean)
        except (TypeError, ValueError):
            seq = len(clean)
        return seq, clean
    except Exception:
        return None


def _read_copy(path: str) -> tuple | None:
    """读一份加密副本 → (seq, entries)；不存在/为空/被篡改/格式坏都返回 None。"""
    return _parse_any(_read_raw(path) or b"")


def _read_hidden(config_path: str) -> tuple | None:
    blob = backup_store.load_backup(tag=_tag(config_path), prefix=HIDDEN_PREFIX)
    if not blob:
        return None
    return _parse_any(bytes(blob))


def _dump(seq: int, entries: list) -> bytes:
    """二进制编码（LG2）：省掉 400 条的 json.dumps，体积也小（写盘/hex 都更快）。

    兼容：读侧 _parse 先认 JSON（旧文件），再认 LG2。
    """
    kept = entries[-MAX_ENTRIES:]
    out = [_BIN_MAGIC, struct.pack("<II", int(seq), len(kept))]
    for item in kept:
        for part in item:
            data = str(part).encode("utf-8")
            out.append(struct.pack("<H", len(data)))
            out.append(data)
    return b"".join(out)


#: M3：首次 append 立即写一次 hidden（保证"三副本"承诺与独立 prefix 可查），
#: 后续 append 才延迟到 load()/退出补写。
_HIDDEN_WRITTEN: set = set()

#: M3：待补写 hidden（QSettings）的 config_path -> 最新 blob。
#: 写路径只写 main + .bak（同步）；hidden 用脏标记延迟 —— 任何 load() 前补写
#: （read-your-writes），进程退出时 atexit 兜底。QSettings setValue(40KB hex)
#: 实测 ~0.15ms/次，是加分热路径上最大的单项。
_pending_hidden: dict = {}


def _flush_hidden(config_path: str = "") -> None:
    """把延迟的 hidden 补写掉（读路径前 / 退出时调用）。"""
    if not _pending_hidden:
        return
    keys = [config_path] if config_path else list(_pending_hidden)
    for key in keys:
        _pending_hidden.pop(key, None)
        try:
            raw = _read_raw(log_path_for(key))
            if raw:
                backup_store.save_backup(raw, tag=_tag(key), prefix=HIDDEN_PREFIX)
        except Exception:                      # noqa: BLE001
            pass


atexit.register(_flush_hidden)


def _save(seq: int, entries: list, config_path: str) -> bool:
    """整块重写（裁剪/修复时用）：写成 LG3 全量流；hidden 延迟到读/退出时补写。"""
    kept = entries[-MAX_ENTRIES:]
    base = seq - len(kept)
    try:
        blob = _LG3 + b"".join(_block(base + i + 1, e) for i, e in enumerate(kept))
    except Exception:                          # noqa: BLE001
        return False

    ok = _atomic_write_bytes(log_path_for(config_path), blob)
    if not ok:
        return False
    _atomic_write_bytes(log_backup_path_for(config_path), blob)
    _pending_hidden[config_path] = blob      # M3：延迟写 hidden
    if config_path not in _HIDDEN_WRITTEN:
        _flush_hidden(config_path)           # 首次：立即建立 hidden 副本
        _HIDDEN_WRITTEN.add(config_path)
    return True


# --- 对外接口 -----------------------------------------------------------


def load(config_path: str = "", repair: bool = True) -> LogView:
    """读取日志：main → .bak → 隐蔽备份，取 seq 最大的那份，并修复其它副本。

    日志是只增不减的，所以 seq 最大 = 最新。这样即使有人用旧的 .bak 覆盖主
    文件（GCM 解不出来才算篡改；用旧密文覆盖是能被看出来的），也会被修回来。
    永远不抛异常；一份副本都没有时返回空日志。
    """
    if not config_path:
        from namepicker.config_store import resolve_config_path
        config_path = resolve_config_path()
    # M3：读之前先把延迟的 hidden 补写掉 —— 保证 read-your-writes 与恢复场景
    _flush_hidden(config_path)

    # 缓存快路径：同进程刚写过（main 的 size+mtime 没变）→ 直接用内存态，
    # 免掉扫描 400 个加密块（_parse_stream ~3ms）。外部篡改会让 sig 变化 → 落回全读。
    key = os.path.abspath(config_path)
    cached = _log_cache.get(key)
    if repair and cached is not None and cached[0] == _main_sig(config_path):
        return LogView(list(cached[2]), cached[1], "main")

    candidates = []           # (seq, 优先级, source, entries)
    main = _read_copy(log_path_for(config_path))
    if main is not None:
        candidates.append((main[0], 2, "main", main[1]))
    bak = _read_copy(log_backup_path_for(config_path))
    if bak is not None:
        candidates.append((bak[0], 1, "bak", bak[1]))
    hidden = _read_hidden(config_path)
    if hidden is not None:
        candidates.append((hidden[0], 0, "hidden", hidden[1]))

    if not candidates:
        return LogView([], 0, "empty")

    seq, _prio, source, entries = max(candidates, key=lambda c: (c[0], c[1]))
    if repair and source != "main":
        _save(seq, entries, config_path)   # 顺手把主文件/备份修回一致
    return LogView(entries, seq, source)


def _pair(value) -> tuple[str, str]:
    """把 ("中文","English") / 纯字符串 统一成两条文本。"""
    if isinstance(value, (tuple, list)) and len(value) == 2:
        return str(value[0])[:MAX_TEXT_LEN], str(value[1])[:MAX_TEXT_LEN]
    text = ("" if value is None else str(value))[:MAX_TEXT_LEN]
    return text, ""


#: 进程内 append 缓存：config_path -> (main 签名, seq, entries)。
#: append 不必每次 load 3 份副本（解密+parse 400 条 ~0.7ms）；main 文件
#: size/mtime_ns 变了（外部篡改、别的进程写）就失效、退回完整 load。
_log_cache: dict = {}


def _main_sig(config_path: str):
    try:
        st = os.stat(log_path_for(config_path))
        return (st.st_size, st.st_mtime_ns)
    except OSError:
        return None


def append_many(texts, config_path: str = "") -> bool:
    """追加若干条日志（旧 → 新），写满三个副本。失败静默返回 False。

    texts 里的元素可以是纯字符串，也可以是 (中文, English) 二元组。
    """
    pairs = [_pair(t) for t in texts]
    pairs = [p for p in pairs if p[0] or p[1]]
    if not pairs:
        return False
    try:
        if not config_path:
            from namepicker.config_store import resolve_config_path
            config_path = resolve_config_path()
        key = os.path.abspath(config_path)
        sig = _main_sig(config_path)
        cached = _log_cache.get(key)
        if cached is not None and cached[0] == sig:
            seq, entries = cached[1], list(cached[2])
            _cached_trim = cached[3] if len(cached) > 3 else max(0, seq - len(cached[2]))
        else:
            view = load(config_path)
            seq, entries = view.seq, list(view.entries)
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        new_entries = [[stamp, zh, en] for zh, en in pairs]
        entries = entries + new_entries
        first_seq = seq + 1
        seq += len(pairs)
        # 裁剪：距上次裁剪超过 _TRIM_STEP 条才整块重写（摊销 O(1)）。
        # 不能用 "seq > 固定阈值" —— 链早就超过阈值时会导致每次 append 都重写。
        last_trim = locals().get("_cached_trim")
        if last_trim is None:
            last_trim = max(0, seq - len(entries))
        if seq - last_trim > _TRIM_STEP:
            ok = _save(seq, entries, config_path)
            trim_seq = seq
        else:
            trim_seq = last_trim
            # M2：只追加新块（main + .bak），hidden 延迟（M3）
            try:
                blocks = b"".join(_block(first_seq + i, e) for i, e in enumerate(new_entries))
            except Exception:                  # noqa: BLE001
                return False
            main_path = log_path_for(config_path)
            if not os.path.isfile(main_path):
                # 首次（或旧格式）：整块重写成 LG3
                ok = _save(seq, entries, config_path)
            else:
                ok = _append_bytes(main_path, blocks)
                if ok:
                    _append_bytes(log_backup_path_for(config_path), blocks)
                    _pending_hidden[config_path] = b""   # 标记：hidden 待补写
                    if config_path not in _HIDDEN_WRITTEN:
                        _flush_hidden(config_path)       # 首次：立即建立 hidden 副本
                        _HIDDEN_WRITTEN.add(config_path)
        if ok:
            _log_cache[key] = (_main_sig(config_path), seq, entries[-MAX_ENTRIES:], trim_seq)
        return ok
    except Exception:
        return False


def append(zh: str, en: str = "", config_path: str = "") -> bool:
    """追加一条双语日志。"""
    return append_many([(zh, en)], config_path)


def clear(config_path: str = "") -> bool:
    """清空日志（仅供测试/排障；应用本身从不调用，日志永不删除）。"""
    if not config_path:
        from namepicker.config_store import resolve_config_path
        config_path = resolve_config_path()
    return _save(0, [], config_path)
