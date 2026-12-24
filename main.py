"""班级多用教学辅助终端 — 入口点。

一个基于 PySide6 的教师课堂终端。
功能：
  - 屏幕右侧悬浮球（不遮挡 PPT）
  - 公平加权抽选（加权少抽优先）+ 每个名字 10 分钟冷却
  - 揭晓被抽中名字前的滚动动画
  - 居中结果弹窗，带醒目的 X 按钮和倒计时；揭晓后按人数停留
    5s（1~2 人）/ 20s（3~6 人）/ 60s（7 人以上），可随时手动关闭
  - 连抽：右键点击悬浮球 → 一次抽取 2-10 个名字，在同一个弹窗中显示
  - 界面三语（中文 / English / 日本語）热切换，无需重启；预设可绑定语言
  - 日语模式下名字渲染成三行卡：罗马音 / 假名 / 中文，多音字按语义判定读音
  - 小组积分面板（默认 6 个小组），分数以**事件链**为准：
    每次变动由原生模块 cmd_native 校验规则、加密、签名后追加到
    Data/ledger.esc；启动时验签并重放。config.dat 里的分数只是缓存。
  - 操作日志（points_log.dat）独立加密保存，入口是积分面板底栏「操作日志」
  - config.ini 只是明文查看副本，程序永不读取
  - config.ini 旁边生成 crash.log / startup.log，便于无控制台时诊断
"""
import sys
import os

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QMessageBox

from namepicker import about_dialog
from namepicker.about_dialog import VERSION
from namepicker import crash_log
from namepicker import i18n
from namepicker import ja_mode
from namepicker import macos_window
from namepicker import restart as restart_service
from namepicker import legacy_dialog
from namepicker import startup_log
from namepicker import win_window
from namepicker import theme
from namepicker.config_store import (
    ConfigStore, app_name, migrate_legacy_plaintext, read_saved_language,
    resolve_config_path, DEFAULT_GROUP_COUNT,
)
from namepicker.name_engine import NameEngine
from namepicker.floating_ball import FloatingBall
from namepicker.draw_popup import DrawResultPopup
from namepicker.main_window import MainWindow
from namepicker.points_window import PointsWindow
from namepicker.profile_dialog import ProfileDialog
from namepicker.single_instance import SingleInstance
from namepicker.stats_store import StatsStore
from namepicker.profiles import ProfileStore
from namepicker import wipe_service
from namepicker.i18n import tr

#: 全局界面语言基准（设置里选的，不被预设语言改写）。
#: 切到「跟随全局」的预设时恢复它，避免残留上一个预设的语言。
GLOBAL_LANG = "zh"

#: 热切换调度器是否就绪（窗口都建好、apply_language_live 已定义）。
#: 启动早期 apply_active_profile 会被调用，那时不能触发热刷。
_LIVE_READY = False


def _live_ready() -> bool:
    return _LIVE_READY


def _get_bundled_path(relative_path: str) -> str:
    """Get the absolute path to a resource, works for both source and PyInstaller bundle."""
    if getattr(sys, 'frozen', False):
# 以打包 EXE 方式运行
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), relative_path)


def _show_update(parent, remote, cfg, local_pair):
    """有新版本时弹窗：**只跳转浏览器**，不在程序里下载。

    早期实现把「下载到 Downloads」做成阻塞调用，ui 线程被占住，
    点一下整个窗口卡死。现在只给两个链接：直连和 gh-proxy。
    """
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices

    from namepicker import updater

    box = QMessageBox(parent)
    box.setWindowTitle(tr("发现新版本", "Update available", "新しいバージョンがあります"))
    box.setIcon(QMessageBox.Information)
    box.setText(tr("发现新版本 {v}（当前 {c}）",
                   "New version {v} (current {c})", "新しいバージョン {v} があります（現在 {c}）",
                   v=remote["version"], c=local_pair[0]))
    if remote.get("notes"):
        box.setInformativeText(remote["notes"])
    open_btn = box.addButton(tr("打开下载页", "Open download page", "ダウンロードページを開く"),
                             QMessageBox.AcceptRole)
    proxy_btn = box.addButton(tr("用 gh-proxy 打开", "Open via gh-proxy", "gh-proxy で開く"),
                              QMessageBox.ActionRole)
    box.addButton(tr("稍后", "Later", "後で"), QMessageBox.RejectRole)
    box.exec()

    clicked = box.clickedButton()
    if clicked is open_btn:
        QDesktopServices.openUrl(QUrl(updater.release_page(cfg)))
    elif clicked is proxy_btn:
        QDesktopServices.openUrl(QUrl(updater.release_page_via_proxy(cfg)))


def _start_update_check(window):
    """启动后台检查新版本；失败静默，绝不阻塞或报错。"""
    try:
        from namepicker import updater

        if os.environ.get("CLASSMANAGE_NO_UPDATE_CHECK"):
            return
        cfg = updater.load_config()
        if not cfg.get("enabled", True):
            return
        local_pair = updater.local()
        if not local_pair[0]:
            return                       # 源码运行 / 旧包：没有 build-info，跳过
    except Exception:                                  # noqa: BLE001
        return

    from PySide6.QtCore import QUrl
    from PySide6.QtNetwork import (QNetworkAccessManager, QNetworkProxy,
                                   QNetworkReply, QNetworkRequest)

    manager = QNetworkAccessManager(window)
    # 不走系统代理：macOS 上的 PAC 脚本（通常是代理工具的本地端口）一旦失效，
    # CFNetwork 会往终端刷 "Execution of PAC script ... failed"。
    # 更新检查是尽力而为的，失败就静默跳过；需要代理时用 update.json 里的前缀。
    manager.setProxy(QNetworkProxy(QNetworkProxy.NoProxy))
    urls = updater.check_urls(cfg)

    def attempt(index: int) -> None:
        """直连失败再试 proxy；都失败就静默放弃。"""
        if index >= len(urls):
            return
        request = QNetworkRequest(QUrl(urls[index]))
        try:
            request.setTransferTimeout(4000)
        except AttributeError:
            pass
        reply = manager.get(request)

        def finished():
            # 请求失败时 reply 可能没打开，直接 readAll() 会打印
            # "QIODevice::read ... device not open"。先看错误码，再读。
            if reply.error() != QNetworkReply.NetworkError.NoError:
                reply.deleteLater()
                attempt(index + 1)
                return
            try:
                remote = updater.parse_remote(bytes(reply.readAll().data()))
            except Exception:                          # noqa: BLE001
                remote = None
            reply.deleteLater()
            if remote is None:
                attempt(index + 1)
                return
            if updater.is_newer(remote, local_pair):
                _show_update(window, remote, cfg, local_pair)

        reply.finished.connect(finished)

    attempt(0)


def main():
    global GLOBAL_LANG, _LIVE_READY
# 必须在任何 Qt 对象之前存在，这样启动阶段的故障也能被捕获。
    crash_log.install(os.path.dirname(resolve_config_path()))

    # Qt6 起高分屏缩放与高清图标默认开启，AA_EnableHighDpiScaling /
    # AA_UseHighDpiPixmaps 已废弃（设置它们只会产生 DeprecationWarning），
    # 所以这里不再显式设置。

    app = QApplication(sys.argv)
# 内部（ASCII）标识保持不变，这样在重命名后 QSettings 路径 / 单实例键 后仍能继续正常工作。
    app.setApplicationName("RandomNamePicker")
    app.setApplicationDisplayName(app_name())
    app.setOrganizationName("NamePicker")

    # 该应用常驻托盘：悬浮球是一个 Qt.Tool 窗口（Qt 不将其视为“主”窗口），
    # 而主窗口是隐藏到托盘而不是关闭。因此一旦主窗口被收起，积分面板
    # 就成了最后一个主窗口——在默认的 quitOnLastWindowClosed = True 下，
    # 关闭面板会导致整个应用退出。唯一预期的退出方式是托盘中的“退出”菜单。
    app.setQuitOnLastWindowClosed(False)

# --- 单实例守护 ---
    # 由「切换语言 → 立即重启」拉起来的新进程带 --restarted：旧进程可能还在
    # 收尾（保存配置、销毁窗口），这里多等几秒，避免误判「已有实例」而自杀。
    _restarted = restart_service.RESTART_FLAG in sys.argv
    single = SingleInstance()
    _retry = restart_service.RETRY_SECONDS if _restarted else 0.0
    if not single.try_acquire(retry_seconds=_retry):
# 已有另一个实例正在运行——唤醒它并退出
        single.notify_existing()
        startup_log.record([f"exit: another instance is running "
                            f"(restarted={_restarted})"])
        sys.exit(0)

    # 界面语言：环境变量 > config.dat > QSettings > 系统语言。
    # config.dat 是已在 Windows 上实测可靠的存储，QSettings 作为兜底。
    # 必须在建窗口之前定好。
    _ui_settings = QSettings("NamePicker", "Config")
    _cfg_lang = read_saved_language()
    _qsettings_lang = str(_ui_settings.value("language", "") or "")
    _env_lang = os.environ.get("CLASSMANAGE_LANG", "").strip()
    GLOBAL_LANG = i18n.set_language(_env_lang or _cfg_lang or _qsettings_lang
                                    or i18n.system_language())

    # 深/浅色自适应：字体、调色板与样式表都由 theme 统一生成（见 namepicker/theme.py）。
    # 必须在创建任何窗口之前应用，否则先建出来的控件会拿到默认字体。
    theme.apply(app)

    # macOS：必须切到 accessory 激活策略，悬浮球才能加入别的 App 的全屏 Space。
    # 代价是没有 Dock 图标（Alfred / Raycast 同样如此）；这不是可选项 ——
    # regular 策略下窗口会留在桌面 Space，PPT 全屏时必然被盖住。
    macos_window.set_accessory_policy()

    # Qt 自带控件的文案（对话框按钮等）：zh 装中文翻译，en 用 Qt 默认英文。
    i18n.translator_for_qt(app, i18n.language())

    # macOS：积分面板/弹窗是 level 25 的浮层，普通对话框（改名、确认框）会被
    # 它盖住并表现为假死。这里统一把对话框抬到 level 26。
    macos_window.install_dialog_raiser(app)
    # Windows：同样的问题换了个形式 —— 对话框是普通窗口，会被全屏 PPT 盖住，
    # 用户看到的是「点了没弹出窗口」。这里把它们钉到 topmost 层。
    win_window.install_dialog_raiser(app)

    # 启动事实（诊断「重启失败 / 语言没生效」用），失败静默
    startup_log.record([
        f"start version={VERSION} frozen={getattr(sys, 'frozen', False)}"
        f" restarted={_restarted}",
        f"lang env={_env_lang!r} config={_cfg_lang!r} "
        f"qsettings={_qsettings_lang!r} -> {i18n.language()!r}",
    ])


    # --- 旧版明文迁移（一次性）---
    # 老版本把分数明文写在 config.ini 里；如果还没有加密主文件，先把旧数据加密
    # 落盘，之后就再也不读明文 config.ini 了（它只是给人看的副本）。
    migrate_legacy_plaintext()

    # --- 层 2：原生模块完整性（被换/损坏 → 尝试一键还原） -----------
    native_state = {"ok": True, "restored": False, "reason": "OK"}
    try:
        from namepicker import guard as _guard
        native_state = _guard.check_both()
        if native_state["restored"]:
            startup_log.record([f"native module restored from backup: {native_state['reason']}"])
            try:
                from namepicker import integrity as _integrity_pre
                _integrity_pre.append_tamper_log(
                    os.path.dirname(resolve_config_path()), "critical",
                    "NATIVE_REPLACED", native_state["reason"])
            except Exception:                  # noqa: BLE001
                pass
        elif not native_state["ok"]:
            startup_log.record([f"native module rejected: {native_state['reason']}"])
    except Exception as exc:                      # noqa: BLE001
        native_state = {"ok": False, "restored": False, "reason": str(exc)}
        startup_log.record([f"native module unavailable: {exc}"])

    store = ConfigStore()

    # --- 事件链：校验 / 迁移 / 重放 --------------------------------
    # 分数以事件链为准：启动时先验签，通过则重放出组名与分数；
    # 失败说明文件被替换或损坏，此时**不采用**链上数据，并记录告警。
    class _ForeignData(Exception):
        """链属于另一个用户/机器，解密不可能成功。"""

    class _LegacyData(Exception):
        """链是旧版本（3.x）写的，V4 格式不兼容，只能提示手动重录。"""

    ledger_state = {"ok": True, "error": ""}
    security = {"level": "info", "problems": [], "ntp": {}}
    chain = None                                  # 链不可用时保持 None
    from namepicker import guard as _guard

    def _guard_pubkey() -> str:
        try:
            return _guard.pubkey_b64()
        except Exception:                         # noqa: BLE001
            return ""

    try:
        from namepicker import ledger as _ledger
        chain = _ledger.Ledger(store.path)
        if getattr(chain, "_resigned", False):
            startup_log.record(["ledger re-signed: legacy gen>0 records repaired"])
        if chain.count() == 0:
            # 首次运行：写一条 init（V4 的 init 只记「预设列表」，此刻是空的）。
            # 默认预设随后由 ProfileStore.ensure_default 建，见下方 attach 处。
            chain.migrate_from(0, [], [])
        problem = ""
        # 先看公钥：锚点记录的公钥与当前机器/用户的不一致，
        # 说明整条链是用另一把密钥加密的，解密必然失败 —— 这不是篡改，
        # 而是“换了机器或换了用户”，要给出不同的提示。
        _anchor = chain.read_anchor_full()
        _current_pub = _guard_pubkey()
        if (_anchor.get("pubkey") and _current_pub
                and _anchor["pubkey"] != _current_pub):
            ledger_state = {"ok": False, "foreign": True,
                            "error": _current_pub}
            startup_log.record([
                "ledger belongs to another user/machine: "
                f"anchor={_anchor['pubkey'][:8]}… current={_current_pub[:8]}…"])
            raise _ForeignData()

        if chain.is_legacy():
            # 旧版本（3.x）写的链：V4 的格式变了，读不了。
            # 这是"已知的旧数据"，不是"数据被篡改"，提示要写得不一样 ——
            # 老师看到"被篡改"会以为数据被人动过，实际只是版本升级。
            ledger_state = {"ok": False, "legacy": True, "error": "LEGACY_DATA"}
            startup_log.record(["ledger is from an older version (V4 cannot read it)"])
            raise _LegacyData()

        if chain.count() and not chain.verify():
            problem = chain.verify_error() or "BAD_CHAIN"
        elif chain.count():
            problem = chain.rollback_reason()

        if problem and chain.restore_from_shadow():
            # 主链被删/被换，但安全副本完好：直接恢复，并告诉老师发生过什么
            state = chain.state()
            store.apply_ledger_state(state)
            pubkey = _guard_pubkey()
            chain._pubkey_b64 = pubkey
            # 先比对，再写锚点：反过来的话“当前值”会覆盖掉上一次的记录，
            # 比对就变成了自己跟自己比，永远一致。
            security = _guard.evaluate(chain, state, pubkey, _guard.network_time())
            chain.write_anchor(chain.count(), chain.head(), ts=int(state.get("ts", 0)),
                               digest=chain.state_digest(state), pubkey=pubkey)
            ledger_state = {"ok": True, "error": problem, "recovered": True}
            # 回滚事件本身必须留档：恢复成功不代表没发生过
            try:
                from namepicker import integrity as _integrity_rec
                _integrity_rec.append_tamper_log(
                    os.path.dirname(store.path), "warn", "SHADOW_RESTORED",
                    f"detected={problem}")
            except Exception:                      # noqa: BLE001
                pass
            startup_log.record([f"ledger restored from shadow: {problem}"])
        elif problem:
            ledger_state = {"ok": False, "error": problem}
            startup_log.record([f"ledger rejected: {problem}"])
            try:
                from namepicker import integrity as _integrity_rej
                _integrity_rej.append_tamper_log(
                    os.path.dirname(store.path), "critical", "LEDGER_REJECTED", problem)
            except Exception:                  # noqa: BLE001
                pass
        elif chain.count():
            state = chain.state()
            store.apply_ledger_state(state)
            pubkey = _guard_pubkey()
            chain._pubkey_b64 = pubkey
            # 先比对，再写锚点：反过来的话“当前值”会覆盖掉上一次的记录，
            # 比对就变成了自己跟自己比，永远一致。
            security = _guard.evaluate(chain, state, pubkey, _guard.network_time())
            chain.write_anchor(chain.count(), chain.head(), ts=int(state.get("ts", 0)),
                               digest=chain.state_digest(state), pubkey=pubkey)

        # 只有链可信时才挂上：链不可信还继续追加，会把坏链写得更长
        if ledger_state["ok"]:
            store.attach_ledger(chain)
            # 首次运行补一个默认预设：V4 的组名与分数只活在预设里，
            # 一条预设都没有的话主窗口就是「0 个小组」，等于开箱不可用。
            # 只在真正第一次启动时做（见 ProfileStore.ensure_default）。
            created = ProfileStore(chain=chain).ensure_default(
                DEFAULT_GROUP_COUNT)
            if created:
                startup_log.record([f"created the default profile: id={created}"])
        else:
            startup_log.record(["ledger not attached: chain is not trustworthy"])
    except _ForeignData:
        pass                                      # 已经设置好 foreign 状态
    except _LegacyData:
        pass                                      # 已经设置好 legacy 状态
    except Exception as exc:                      # noqa: BLE001
        # 这里只可能是“安全模块不可用 / 程序内部错误”，不是数据被篡改。
        # 两者必须分开提示：把程序 bug 说成“数据被替换”会误导老师。
        ledger_state = {"ok": False, "internal": True, "error": str(exc)}
        startup_log.record([f"ledger unavailable: {type(exc).__name__}: {exc}"])

    # 长期抽取次数现在是事件链的一部分（op=draw），不再有明文文件
    stats = StatsStore(chain=chain if ledger_state["ok"] else None)
    engine = NameEngine()

# --- 课堂预设（分组制）--------------------------------------
    # 预设只活在事件链里，不产生任何文件。切换预设只是把「人 → 组」的
    # 映射交给引擎，权重立刻按组生效，抽取次数一点都不动。
    profile_store = ProfileStore(chain=chain if ledger_state["ok"] else None)

# --- 公平性统计：stats.ini <-> 引擎 ------------------------
    # 抽取计数必须在重启后仍然保留，这样“加权少抽优先”才有意义，
    # 而且它们必须在“清空历史”后也仍然保留——这就是为什么它们
    # 存放在自己的文件中，而不是 config.ini 里。每次滚动动画
    # 最多只发生一次抽取，所以每次抽取都写入并没有任何开销。
    def save_stats() -> None:
        stats.save(engine.get_draw_counts())

    def restore_stats() -> None:
        # 链上按下标存次数，先把当前名单交给它，名字才翻译得成下标。
        stats.set_names(engine.get_names())
        engine.set_draw_counts(stats.load())

    def apply_active_profile() -> None:
        """把当前预设的「人 → 组」映射交给引擎；没有预设就清空（纯个人权重）。"""
        current = engine.get_names()
        profile = profile_store.active()
        # 只有当前名单确实属于这个预设时，才允许按人数对齐/套用分组。
        # 以前不管名单是不是这个预设绑定的，一律 sync_roster(len(current))：
        # 切到「化学(38人)」但化学名单不在本机、仍沿用「日语(25人)」时，
        # 会拿 25 去 resize 化学的成员表，把 38 人的分组截断丢掉；反向也会串组。
        from namepicker import name_sources as NS
        roster_ok = (profile is None
                     or NS.roster_matches_profile(profile["id"], current))
        if profile is not None and roster_ok:
            # 名单长度变了就先对齐：次数表按下标存，数组不够长的话，
            # 新下标上的 draw 事件会被静默丢弃（公平计数会悄悄丢）。
            if profile_store.sync_roster(len(current), profile["id"]):
                profile = profile_store.active()
        if profile and profile["group_count"] > 0 and roster_ok:
            member_of = {}
            for index, group in enumerate(profile["members"]):
                if group > 0 and index < len(current):
                    member_of[current[index]] = int(group)
            engine.set_group_map(member_of)
        else:
            engine.set_group_map({})
        # 预设语言驱动界面 + 三行名（都不写事件链，切预设即时生效）。
        # 显式语言 > 全局基准：预设设了日本語就把界面切到 ja，设中/英就切回去；
        # 「跟随全局」恢复成设置里选的语言（GLOBAL_LANG），避免残留上一个预设的。
        try:
            from namepicker import profile_lang
            lang = profile_lang.get_lang(profile.get("id", 0)) if profile else ""
            target = lang or GLOBAL_LANG
            if target and target != i18n.language():
                i18n.set_language(target)
                # 预设语言也走热切换：改了语言立即刷界面，不用重启
                if _live_ready():
                    apply_language_live(target)
        except Exception:
            pass
        ja_mode.sync_for_profile(profile)
        # 次数是「每个预设各一份」：换预设就是换一整套公平记录。
        restore_stats()
        refresh_profile_menu()

    def refresh_profile_menu() -> None:
        ball.set_profiles(profile_store.list(), profile_store.active_id())

# 在首次加载之前恢复，这样历史计数会立即生效。
    # 名单一换（可能换了班级、人数也变了），就把预设重新映射一次：
    # 组员按下标存，人数对得上就仍然有效。
    def on_names_loaded(_count: int) -> None:
        restore_stats()
        apply_active_profile()

    engine.names_loaded.connect(on_names_loaded)
    engine.name_drawn.connect(lambda _name: save_stats())

    def wipe_everything(parts: dict) -> None:
        """按勾选项执行彻底重置（实现见 namepicker/wipe_service.py）。"""
        report = wipe_service.perform_wipe(store, stats, engine, parts)
        if not report.ok():
            # 没写进磁盘就别在界面上假装已清空：回到磁盘上的真实数据
            store.reload_from_disk()
        points_win.reload_from_store(ok=report.ok())
        if report.ok():
            main_win.on_wipe_complete(
                tr("已重置：{x}", "Reset: {x}", "リセットしました: {x}",
                   x=tr("、", ", ", "、").join(report.labels))
                if report.labels else "")
        else:
            main_win.on_wipe_complete(
                tr("重置未生效：{e}", "Reset did not apply: {e}", "リセットが反映されませんでした: {e}",
                   e=report.error or "unknown"), ok=False)

        # 关键：写入失败/读回校验失败必须让用户看见，不能静默装作成功。
        # （Windows 上文件被占用/目录只读时 os.replace 会失败，以前是静默的。）
        startup_log.record([
            f"wipe parts={parts} saved={report.saved} "
            f"verified={report.verified} error={report.error!r}",
        ])
        if not report.ok():
            from namepicker import dialogs as _dialogs
            QMessageBox.warning(
                _dialogs.visible_parent(main_win),
                tr("重置没有完全生效", "Reset did not fully apply", "リセットが完全には反映されていません"),
                tr("部分数据没能写入磁盘，或写入后校验不一致。\n\n"
                   "原因：{e}\n\n请确认程序所在目录可写、文件没有被其它程序占用后重试。",
                   "Some data could not be written to disk, or did not verify.\n\n"
                   "Reason: {e}\n\nMake sure the program directory is writable and "
                   "the files are not locked by another program, then try again.",
                   "一部のデータをディスクに書き込めなかったか、書き込み後の検証が一致しませんでした。\n\n"
                   "原因: {e}\n\nプログラムのフォルダが書き込み可能で、ファイルが他のプログラムにロックされていないことを確認してから再試行してください。",
                   e=report.error or "unknown"),
            )

    # --- UI ---
    ball = FloatingBall()
    popup = DrawResultPopup()
    points_win = PointsWindow(store)
# 对于 PyInstaller 打包：sys.executable 就是 EXE 路径
    # 对于源码运行：使用 __file__
    if getattr(sys, 'frozen', False):
        app_path = sys.executable
    else:
        app_path = os.path.abspath(__file__)
    main_win = MainWindow(engine, app_path=app_path)
    main_win.set_ball(ball)
    main_win.set_points_window(points_win)
    main_win.set_wipe_handler(wipe_everything)

    # 预设管理窗口：改完点「保存」才写链，误点不会产生事件
    profile_dialog = ProfileDialog(profile_store, name_supplier=engine.get_names)
    main_win.set_profile_handler(profile_dialog.show_and_activate)

    # 事件链校验失败：必须让老师看见，而不是静默用旧数据
    if ledger_state.get("recovered"):
        main_win.statusBar().showMessage(
            tr("⚠ 检测到数据被删除或替换，已从安全副本恢复（{e}）。",
               "⚠ Data deletion or replacement detected; restored from a safe copy ({e}).", "⚠ データの削除または差し替えを検出し、安全なコピーから復元しました ({e})。",
               e=ledger_state["error"]),
            0,
        )
    elif ledger_state.get("legacy"):
        # 旧版本数据：不是被篡改，是格式不兼容。别让老师以为数据被人动过。
        main_win.statusBar().showMessage(
            tr("⚠ 检测到旧版本（3.x）的数据，本版本无法读取。"
               "请在「预设」里重新录入各小组名称与分数。原文件已保留为 "
               "Data/ledger.esc。",
               "⚠ Data from an older version (3.x) was found and cannot be read. "
               "Re-enter the group names and scores under Profiles. The original "
               "file is kept as Data/ledger.esc.", "⚠ 旧バージョン (3.x) のデータが見つかりましたが、このバージョンでは読み込めません。「プリセット」でグループ名とスコアを再入力してください。元ファイルは Data/ledger.esc として保持されています。"),
            0,
        )
        # 弹一次说明：中英双语、按钮 10 秒后才可点、之后不再弹（QSettings 记住）。
        # 状态栏那行字太容易被错过，老师会以为数据丢了。
        if not legacy_dialog.has_shown():
            legacy_dialog.mark_shown()          # 先记，避免弹窗期间重复触发
            from namepicker import dialogs as _dialogs

            def _show_legacy_notice():
                dlg = legacy_dialog.LegacyDataDialog(main_win)
                _dialogs.center_on_screen(dlg)
                dlg.exec()

            _dialogs.defer(_show_legacy_notice)
    elif ledger_state.get("foreign"):
        main_win.statusBar().showMessage(
            tr("⚠ 这份数据属于另一个用户或另一台电脑，本机无法解密。"
               "如需继续使用，请在积分面板按 config.ini 重新录入。",
               "⚠ This data belongs to another user or machine and cannot be "
               "decrypted here. Re-enter the scores from config.ini if needed.", "⚠ このデータは別のユーザーまたは別のコンピュータのもので、この機械では復号できません。必要な場合はポイント画面で config.ini に従って再入力してください。"),
            0,
        )
    elif ledger_state.get("internal"):
        main_win.statusBar().showMessage(
            tr("⚠ 安全模块异常：{e}。已暂停记录新变动，请检查安装是否完整。",
               "⚠ Security module error: {e}. New changes are not being recorded; "
               "check the installation.",
               e=ledger_state["error", "⚠ セキュリティモジュールに異常: {e}。新しい変更の記録を一時停止しました。インストールが完全か確認してください。"]),
            0,
        )
    elif not ledger_state["ok"]:
        main_win.statusBar().showMessage(
            tr("⚠ 数据校验失败：{e}。分数可能被替换过，已暂停采用链上数据。",
               "⚠ Integrity check failed: {e}. Scores may have been replaced; "
               "chain data is not being used.",
               e=ledger_state["error", "⚠ データ検証に失敗: {e}。スコアが差し替えられた可能性があるため、チェーンデータの使用を一時停止しました。"]),
            0,
        )

    # --- 层 2/3/5/6 的结果：分级提示 + 归档 -------------------------
    # 原则：上课时尽量不打断（warn 只放状态栏），critical 才弹一次窗。
    from namepicker import integrity as _integrity

    log_dir = os.path.dirname(store.path)
    if not native_state["ok"]:
        _integrity.append_tamper_log(log_dir, "critical", "NATIVE_REJECTED",
                                     native_state["reason"])
        main_win.statusBar().showMessage(
            tr("⚠ 原生模块不可用（{e}），本次以只读模式运行。",
               "⚠ Native module unavailable ({e}); running read-only.",
               e=native_state["reason"]),
            0,
        )

    if security["problems"]:
        detail = "；".join(_guard.describe(p) for p in security["problems"])
        _integrity.append_tamper_log(log_dir, security["level"], "SECURITY", detail)
        main_win.statusBar().showMessage(
            tr("⚠ 数据完整性提示：{d}", "⚠ Integrity notice: {d}", "⚠ データ整合性のお知らせ: {d}", d=detail), 0)
        if security["level"] == "critical" and os.environ.get("QT_QPA_PLATFORM") != "offscreen":
            QMessageBox.warning(
                main_win,
                tr("数据可能被还原过", "Data may have been rolled back", "データが復元された可能性があります"),
                tr("检测到以下情况：\n\n{d}\n\n"
                   "程序会继续以只读方式使用当前数据，并已记录到 tamper.log。",
                   "Detected:\n\n{d}\n\n"
                   "The app keeps running read-only and logged this to tamper.log.", "次の状況を検出しました:\n\n{d}\n\nプログラムは現在のデータを読み取り専用で使用し続け、tamper.log に記録します。",
                   d=detail),
            )

    def restart_app() -> None:
        """切换语言后立即重启：先释放单实例锁，再拉起新进程，最后退出自己。

        退出前必须等新进程真的把单实例锁接过去（wait_handover）。旧进程
        一 release 就 quit 的话，新进程 try_acquire() 探测时旧进程还在收尾，
        会判定「已有实例」而不再监听 —— 结果中/英两个实例长期并存。
        """
        single.release()
        started = restart_service.restart()
        handover = restart_service.wait_handover() if started else False
        startup_log.record([f"restart requested -> started={started}, "
                            f"handover={handover}"])
        if not started:
            QMessageBox.warning(
                main_win,
                tr("重启失败", "Restart failed", "再起動に失敗"),
                tr("无法自动重启，请手动关闭后重新打开。",
                   "Could not restart automatically. Please close and reopen the app.", "自動再起動できません。手動で閉じてから再度開いてください。"),
            )
            return
        if not handover:
            # 新进程没在超时内接管：仍旧杀死旧进程 —— 宁可短暂没有窗口，
            # 也不要中/英两个实例长期并存。排查线索留在 startup.log。
            startup_log.record(["restart: handover timeout; force quitting anyway"])

        # 激进退出：交接完成（或超时）后当场杀死本进程，也就是「另一个语言」
        # 的旧实例。app.quit() 会让退出路径的保存拖住进程，悬浮球一直挂在
        # 托盘/屏幕上，用户看到两个语言实例并存。语言与数据都已提前落盘，
        # 强退不会丢东西（详见 restart.quit_now 的说明）。
        startup_log.record(["restart: force quit old instance (os._exit)"])
        restart_service.hide_all_windows()
        restart_service.quit_now()

    def save_language(code: str) -> None:
        """语言写入 config.dat（QSettings 之外的第二份保险）。"""
        try:
            store.set_language(code)
            store.save()
        except Exception:
            pass

    main_win.language_saved.connect(save_language)

    def apply_language_live(code: str) -> None:
        """语言热切换：惰性求值 + 脏标记。

        · 可见窗口 → 立即 retranslate（一次重绘，无感）
        · 隐藏窗口 → 只打 dirty 标记，showEvent 时补刷（不做无用功）
        · 悬浮球菜单 / 预设窗口 / 抽签弹窗都是每次现建，下次打开天然是新语言
        """
        i18n.set_language(code)
        main_win.retranslate()          # 主窗口立即刷（它可能是隐藏的，刷了也便宜）
        points_win.mark_translate_dirty()
        # 预设窗口如果正开着，也要刷（它的下拉文案是构造时求值的）
        if profile_dialog.isVisible():
            profile_dialog.retranslate()

    main_win.retranslate_requested.connect(apply_language_live)
    _LIVE_READY = True
    main_win.restart_requested.connect(restart_app)

# --- 信号连接 ---

    # 单实例：唤醒 → 显示主窗口
    single.wake_up_requested.connect(main_win.showNormal)
    single.wake_up_requested.connect(main_win.activateWindow)
    # 双击悬浮球 → 抽取
    ball.ball_clicked.connect(engine.draw_name)

    # 右键点击悬浮球 → 打开管理面板
    ball.open_panel_requested.connect(main_win.showNormal)
    ball.open_panel_requested.connect(main_win.activateWindow)

    # 右键点击悬浮球 → 打开小组积分面板
    def open_points_panel() -> None:
        """打开积分面板；当前预设没启用小组制时直接拒绝，不打开。

        V4 起组数由预设决定：0 组意味着这节课不计分，
        与其打开一个全灰的面板，不如当场说清楚为什么打不开。
        """
        profile = profile_store.active()
        if not points_win.apply_profile(profile):
            QMessageBox.information(
                main_win,
                tr("积分面板不可用", "Points panel unavailable", "ポイント画面を利用できません"),
                tr("当前预设「{n}」未启用小组制。\n\n"
                   "要计分请先在「预设」里把组数改成 1 以上。",
                   "The current profile \"{n}\" does not use groups.\n\n"
                   "Set the group count to 1 or more under Profiles to score.",
                   "現在のプリセット「{n}」はグループ制が無効です。\n\n採点するには「プリセット」でグループ数を 1 以上に変更してください。",
                   n=(profile or {}).get("name", "")),
            )
            return
        points_win.show_and_activate()

    ball.points_panel_requested.connect(open_points_panel)

    # 右键 → 预设：课前点一下换一套分组规则，立即生效、不用重启
    def switch_profile(pid: int) -> None:
        try:
            profile_store.use(int(pid))
        except Exception as exc:                       # noqa: BLE001
            startup_log.record([f"profile switch failed: {exc}"])
            main_win.statusBar().showMessage(
                tr("切换预设失败：{e}", "Could not switch profile: {e}", "プリセットの切り替えに失敗: {e}", e=exc), 0)
            return
        # 预设绑定了名单就自动换（日语课用另一份名单，不用手动重新导入）。
        # 必须在 apply_active_profile 之前加载：后者要按名单长度对齐组映射。
        # 关键：失败必须提示，否则老师以为名单换了、实际仍是上一份（显示旧花名册）。
        # 下拉切换路径（main_window._on_saved_source_changed）有 warning，这里要对齐。
        try:
            from namepicker import name_sources as NS
            bound = NS.profile_source(int(pid)) if pid else ""
            if not bound:
                # 未绑定名单：沿用当前名单，但明确告知，避免误以为已切换
                main_win.statusBar().showMessage(
                    tr("当前预设未绑定名单，沿用当前名单",
                       "This profile has no bound list; keeping the current list",
                       "このプリセットは名簿未連携のため、現在の名簿を継続します"), 6000)
            else:
                src = NS.get_source(bound)
                if not src:
                    QMessageBox.warning(
                        main_win, tr("提示", "Notice", "お知らせ"),
                        tr("这个预设绑定的名单记录已不存在，已沿用当前名单。\n"
                           "请在「预设」里重新绑定名单。",
                           "The list bound to this profile no longer exists; keeping the "
                           "current list. Please rebind it under Profiles.",
                           "このプリセットに紐づく名簿が見つかりません。現在の名簿を継続します。\n"
                           "「プリセット」で名簿を再連携してください。"))
                    startup_log.record([f"profile bound source missing: {bound}"])
                elif not NS.load_source(engine, src):
                    QMessageBox.warning(
                        main_win, tr("提示", "Notice", "お知らせ"),
                        tr("这份名单文件已经不在原来的位置了，请重新导入。",
                           "This list is no longer at its original path. Please import it again.",
                           "この名簿は元の場所にありません。再度インポートしてください。"))
                    startup_log.record([
                        f"profile bound source load failed: {src.get('value', '')}"])
                else:
                    NS.set_active_source(bound)
                    main_win.refresh_saved_sources(bound)
                    main_win._file_path_edit.setText(
                        src.get("value", "") if src.get("kind") == "file" else "")
        except Exception as exc:                       # noqa: BLE001
            startup_log.record([f"profile name source failed: {exc}"])
        apply_active_profile()
        # 兜底：切预设后强制重建一次名单列表（幂等）。names_loaded 的时序/
        # 重绘不可靠时，界面会停在上一份花名册；这里显式刷一次，代价是 O(n) 建表，
        # 只在切预设时发生，可接受。
        main_win.on_names_loaded(len(engine.get_names()))
        profile = profile_store.active()
        name = (profile or {}).get("name", "") if pid else ""

        # 积分面板跟着换：组数不同就重建卡片；0 组就关掉
        if not points_win.apply_profile(profile) and points_win.isVisible():
            points_win.hide()

        main_win.statusBar().showMessage(
            tr("已切换预设：{n}", "Profile: {n}", "プリセットを切り替えました: {n}", n=name) if pid
            else tr("本次不分组", "No groups this lesson", "今回はグループ分けなし"), 4000)
        # 切换预设会换掉整套分数与组名，必须留痕
        try:
            if profile:
                store.log_operation(
                    f"切换到预设：{name}（{profile.get('group_count', 0)} 组）",
                    f"switch profile: {name} ({profile.get('group_count', 0)} groups)")
            else:
                store.log_operation("切换到：不使用预设", "switch profile: none")
        except Exception:                              # noqa: BLE001
            pass

    ball.profile_selected.connect(switch_profile)

    def on_ja_mode_toggled(value: bool) -> None:
        """日语三行名开关：只写 QSettings（不进事件链），下次抽人立即生效。

        注意清掉预设联动覆盖层——老师刚点了「关」，日语课预设不该马上又自动
        打开它（set_enabled 内部已清，这里不重复处理）。
        """
        ja_mode.set_enabled(bool(value))
        startup_log.record([f"ja_mode toggled -> {bool(value)}"])

    ball.ja_mode_toggled.connect(on_ja_mode_toggled)

    def open_profile_manager() -> None:
        profile_dialog.show_and_activate()

    def on_profile_saved() -> None:
        """管理窗口保存后：重新映射 + 刷新勾选。"""
        apply_active_profile()

    profile_dialog.saved.connect(on_profile_saved)
    ball.profiles_requested.connect(open_profile_manager)
    # 启动时就把菜单填好：否则老师第一次右键悬浮球只会看到空的「预设」，
    # 自然也就找不到「管理预设…」。
    # 启动后按激活预设的绑定名单纠正一次（MainWindow 初始加载的是 last_file，
    # 若激活预设绑了别的名单，这里覆盖）。加载会触发 names_loaded → 重算次数。
    try:
        from namepicker import name_sources as NS
        active_pid = profile_store.active_id()
        bound = NS.profile_source(active_pid) if active_pid else ""
        if bound:
            src = NS.get_source(bound)
            if not src:
                # 启动时不弹框（避免噪音），但必须留痕，否则"名单没换"无法排查
                startup_log.record([f"startup bound source missing: {bound}"])
            elif not NS.load_source(engine, src):
                startup_log.record([
                    f"startup bound source load failed: {src.get('value', '')}"])
            else:
                NS.set_active_source(bound)
                main_win.refresh_saved_sources(bound)
                main_win._file_path_edit.setText(
                    src.get("value", "") if src.get("kind") == "file" else "")
    except Exception as exc:                           # noqa: BLE001
        startup_log.record([f"startup name source failed: {exc}"])

    refresh_profile_menu()

    # 右键菜单里的兜底动作（macOS 没有 Dock 图标、菜单栏可能自动隐藏）
    ball.wipe_requested.connect(main_win._on_wipe_all)
    ball.about_requested.connect(lambda: about_dialog.show_about(main_win))
    ball.quit_requested.connect(app.quit)

    # 滚动开始 → 显示带滚动动画的弹窗
    def on_rolling_start(name: str):
        popup.set_name_pool(engine.get_names())
        popup.show_result(name)

    engine.rolling_start.connect(on_rolling_start)

    # 抽取到名字 → 悬浮球闪烁 + 主窗口更新
    def on_name_drawn(name: str):
        ball.flash_drawing()
        main_win.on_name_drawn(name)

    engine.name_drawn.connect(on_name_drawn)

    # 连抽 → 一个弹窗，所有名字同时滚动
    def on_multi_rolling_start(names: list):
        popup.set_name_pool(engine.get_names())
        popup.show_results(names)

    engine.multi_rolling_start.connect(on_multi_rolling_start)

    def on_names_drawn(names: list):
        ball.flash_drawing()
        main_win.on_names_drawn(names)

    engine.names_drawn.connect(on_names_drawn)

    # 右键点击悬浮球 → 连抽 N 人（人数不足时提示）
    def on_multi_draw_requested(count: int):
        drawn = engine.draw_names(count)
        if drawn and len(drawn) < count:
            main_win.on_partial_multi_draw(len(drawn), count)

    ball.multi_draw_requested.connect(on_multi_draw_requested)

    # 每个名字的冷却时间已更新
    engine.cooldowns_updated.connect(main_win.on_cooldowns_updated)

    # 名字已加载 → 主窗口 + 更新弹窗候选池
    def on_names_loaded(count: int):
        main_win.on_names_loaded(count)
        popup.set_name_pool(engine.get_names())

    engine.names_loaded.connect(on_names_loaded)

    # Errors
    engine.error_occurred.connect(main_win.on_error)

    # Pool refilled
    engine.pool_refilled.connect(main_win.on_pool_refilled)

    # History cleared
    engine.history_cleared.connect(main_win.on_history_cleared)

    # --- Show ---
    # 开机自启动带 --silent：只出悬浮球，不弹管理面板。
    # 老师开机是为了上课，面板要用时点悬浮球右键再打开。
    _silent = "--silent" in sys.argv
    ball.show()
    if _silent:
        startup_log.record(["started with --silent: ball only, panel stays hidden"])
    else:
        main_win.show()

    # 更新检查：窗口出来之后再查，失败静默（学校网络常访问不到 CDN）
    _start_update_check(main_win)

    # --- Auto-load roster: names.ini snapshot first, never silently fall back to 1-99 ---
    # 以前只记 last_file 路径，文件一移动就静默生成 1-99。现在优先按名单标签
    # 从 names.ini 读回快照；找不到才逐级回落，并把原因明确显示给老师。
    from namepicker import name_sources as NS
    from data import name_store
    settings = QSettings("NamePicker", "Config")
    loaded = False
    sid = NS.active_source_id() or str(settings.value("last_stored", "") or "")
    if sid:
        src = NS.get_source(sid)
        if src and NS.load_source(engine, src):
            loaded = True
    if not loaded:
        last_file = str(settings.value("last_file", "") or "")
        if last_file and os.path.isfile(last_file):
            loaded = bool(engine.load_names_from_file(last_file))
        if not loaded and last_file:
            snap = name_store.find_by_source(last_file)
            if snap:
                loaded = engine.load_names(snap["names"])
                main_win.statusBar().showMessage(
                    tr("原名单文件已移动，已自动使用内置副本「{n}」（{c} 人）。",
                       "The original list was moved; using the saved copy \"{n}\" ({c}).",
                       "元の名簿ファイルが移動されたため、保存済みコピー「{n}」（{c} 名）を使用します。",
                       n=snap["label"], c=snap["count"]), 10000)
        if not loaded:
            entries = name_store.list_entries()
            if entries:
                entry = name_store.get_entry(entries[0]["id"])
                if entry and engine.load_names(entry["names"]):
                    loaded = True
                    main_win.statusBar().showMessage(
                        tr("已加载保存的名单「{n}」（{c} 人）。",
                           "Loaded saved list \"{n}\" ({c}).",
                           "保存済み名簿「{n}」（{c} 名）を読み込みました。",
                           n=entry["label"], c=entry["count"]), 6000)
    if loaded:
        popup.set_name_pool(engine.get_names())
    elif not engine.get_names():
        # 只有真正全新安装（从未导入过任何名单）才用默认 1-99，并明确告知
        engine.generate_number_list(1, 99)
        popup.set_name_pool(engine.get_names())
        main_win.statusBar().showMessage(
            tr("首次使用：当前为默认 1-99 学号名单，请点「浏览...」导入花名册。",
               "First run: default 1-99 numeric list. Click Browse to import your roster.",
               "初回起動：既定の 1～99 です。「参照...」から名簿をインポートしてください。"), 10000)

    # --- Run ---
    exit_code = app.exec()
    main_win.save_settings()
    points_win.save_now()
    save_stats()
    # 主动释放单实例资源，避免留下孤儿套接字/共享内存（被强杀时仍可能残留，
    # SingleInstance 的探活逻辑已经能容忍这种情况）。
    single.release()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
