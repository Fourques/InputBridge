"""Own input-core lifecycle and configuration; no installed Deskflow dependency."""
from .i18n import tr
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, QSettings, Qt, QTimer, Signal
from PySide6.QtNetwork import QLocalSocket

from . import scroll
from .files import TransferError
from .security import atomic_json

CORE_PORT = 24830
ID = re.compile(r'^[0-9a-f]{32}$')


def screen_name(device_id):
    if not isinstance(device_id, str) or not ID.fullmatch(device_id):
        raise TransferError(tr('设备 ID 无效'))
    return 'ib-' + device_id


def validate_layout(value, local_id, peer_ids):
    if not isinstance(value, dict) or type(value.get('version')) is not int or value['version'] not in {1, 2}:
        raise TransferError(tr('布局版本无效'))
    version = value['version']
    positions = value.get('positions')
    if not isinstance(positions, dict) or not 2 <= len(positions) <= 8:
        raise TransferError(tr('请选择要连接的电脑'))
    controller = value.get('controller_id')
    screen_name(controller)
    if local_id not in positions or controller not in positions:
        raise TransferError(tr('布局必须包含本机和键鼠所在电脑'))
    if not layout_peer_ids(value, local_id) <= set(peer_ids):
        raise TransferError(tr('布局包含未配对设备'))
    occupied = set()
    for device_id, point in positions.items():
        screen_name(device_id)
        if (not isinstance(point, list) or len(point) != 2 or
                any(type(n) is not int or not -4 <= n <= 4 for n in point)):
            raise TransferError(tr('设备位置无效'))
        if tuple(point) in occupied:
            raise TransferError(tr('每台电脑需要独立的位置'))
        occupied.add(tuple(point))
    reached = {tuple(positions[local_id])}
    while True:
        adjacent = {p for p in occupied if any(abs(p[0]-q[0]) + abs(p[1]-q[1]) == 1 for q in reached)}
        if adjacent <= reached:
            break
        reached |= adjacent
    if reached != occupied:
        raise TransferError(tr('请将屏幕相邻摆放'))
    return {'version': version, 'controller_id': controller, 'positions': positions}


def layout_peer_ids(layout, local_id):
    # On a v2 client, other clients are coordinates, not TLS peers.
    controller = layout['controller_id']
    if layout['version'] == 2 and controller != local_id:
        return {controller}
    return set(layout['positions']) - {local_id}


def render_server_config(layout):
    positions = layout['positions']
    by_point = {tuple(point): device_id for device_id, point in positions.items()}
    lines = ['section: links']
    for device_id, (x, y) in positions.items():
        lines.append('  ' + screen_name(device_id) + ':')
        for side, dx, dy in [('left',-1,0),('right',1,0),('up',0,-1),('down',0,1)]:
            other = by_point.get((x+dx, y+dy))
            if other:
                lines.append('    ' + side + ' = ' + screen_name(other))
    return '\n'.join(lines + ['end', ''])


def find_core():
    name = 'inputbridge-core.exe' if sys.platform == 'win32' else 'inputbridge-core'
    if getattr(sys, 'frozen', False):
        root = Path(sys._MEIPASS)
        choices = [root / 'engine' / name]
    else:
        root = Path(__file__).resolve().parents[1]
        choices = [root / 'local' / 'core-build' / 'bin' / name, root / 'local' / 'engine' / name]
    return next((p for p in choices if p.is_file()), None)


def mac_drag_helper():
    root = Path(sys._MEIPASS) if getattr(sys, 'frozen', False) else Path(__file__).resolve().parents[1] / 'local'
    return root / 'engine/inputbridge-drag-macos'


def core_environment(binary):
    environment = QProcessEnvironment.systemEnvironment()
    runtime = binary.parent / 'qt'
    if not runtime.exists():
        return environment
    try:
        metadata = json.loads((runtime / 'inputbridge-engine-qt.json').read_text())
        files = metadata['runtime_files']
        if not files or any(not (runtime / name).is_file() for name in files):
            raise ValueError('incomplete runtime')
    except (KeyError, OSError, TypeError, ValueError) as error:
        raise TransferError(tr('内置输入核心的 Qt 组件不完整，请重新安装')) from error

    for name in environment.keys():
        if name.startswith('DYLD_') or name in {
            'LD_PRELOAD', 'LD_AUDIT', 'QT_QPA_GENERIC_PLUGINS', 'QT_QPA_PLATFORMTHEME',
            'QT_STYLE_OVERRIDE',
        }:
            environment.remove(name)
    # A frozen Linux GUI prepends its PySide directories to LD_LIBRARY_PATH.
    # The input process must resolve its *own* private Qt via its rpath.
    if sys.platform.startswith('linux') and getattr(sys, 'frozen', False):
        environment.remove('LD_LIBRARY_PATH')
        environment.remove('LD_LIBRARY_PATH_ORIG')
    plugins = runtime / 'plugins'
    environment.insert('QT_PLUGIN_PATH', str(plugins))
    environment.insert('QT_QPA_PLATFORM_PLUGIN_PATH', str(plugins / 'platforms'))
    return environment


def write_core_settings(service, layout):
    """Derive native settings and pins solely from this app's paired identity."""
    layout = validate_layout(layout, service.device_id, service.peers)
    folder = service.profile.resolve() / 'engine'
    folder.mkdir(mode=0o700, exist_ok=True)
    tls = folder / 'tls'
    tls.mkdir(mode=0o700, exist_ok=True)
    pem = folder / 'identity.pem'
    fd, temporary = tempfile.mkstemp(dir=folder)
    try:
        with os.fdopen(fd, 'wb') as identity_file:
            identity_file.write((service.profile / 'certificate.pem').read_bytes() +
                                (service.profile / 'private-key.pem').read_bytes())
        os.replace(temporary, pem)
    finally:
        Path(temporary).unlink(missing_ok=True)
    controller = layout['controller_id']
    mode = 'server' if controller == service.device_id else 'client'
    selected = set(layout['positions']) - {service.device_id} if mode == 'server' else {controller}
    pins = ''.join('v2:sha256:' + service.peers[i]['fingerprint'] + '\n' for i in sorted(selected))
    for name in ['trusted-servers', 'trusted-clients']:
        path = tls / name
        path.write_text(pins if name == ('trusted-clients' if mode == 'server' else 'trusted-servers') else '')
        os.chmod(path, 0o600)
    config = folder / 'layout.conf'
    config.write_text(render_server_config(layout))
    os.chmod(config, 0o600)
    path = folder / 'core.ini'
    settings = QSettings(str(path), QSettings.IniFormat)
    settings.clear()
    values = {
        'core/computerName': screen_name(service.device_id), 'core/port': CORE_PORT,
        'core/interface': urlsplit(service.endpoint).hostname,
        'security/tlsEnabled': True, 'security/checkPeerFingerprints': True,
        'security/certificate': str(pem), 'log/level': 'INFO',
        'server/externalConfig': True, 'server/externalConfigFile': str(config),
        'server/enableClipboard': True, 'server/protocol': 'synergy',
        'server/enableSwitchDelay': False, 'server/enableSwitchDoubleTap': False,
        'client/languageSync': False,
    }
    if mode == 'client':
        values['client/remoteHost'] = urlsplit(service.peers[controller]['endpoint']).hostname
    for key, value in values.items():
        settings.setValue(key, value)
    for device_id in layout['positions']:
        name = screen_name(device_id)
        settings.setValue('computer_' + name + '/name', name)
    settings.sync()
    if settings.status() != QSettings.NoError:
        raise OSError(tr('无法写入输入核心配置'))
    os.chmod(path, 0o600)
    return mode, path


class InputEngine(QObject):
    status_changed = Signal(str)
    native_event = Signal(object)
    link_state_changed = Signal()
    preflight_ready = Signal(object)
    permission_needed = Signal()

    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        self.process = QProcess(self)
        self.process.readyReadStandardOutput.connect(self.read_events)
        self.process.readyReadStandardError.connect(lambda: self.process.readAllStandardError())
        self.process.finished.connect(self.process_finished)
        self.process.errorOccurred.connect(self.process_error)
        self.active_layout = None
        self.link_state = None
        self.input_peers = set()
        self.pending = b''
        self.reconnecting = False
        self.stopping = False
        self.start_request = None
        self.preflight_ready.connect(self.finish_start, Qt.QueuedConnection)
        self.restart_watchdog = QTimer(self, singleShot=True)
        self.restart_watchdog.timeout.connect(self.kill_for_restart)
        self.path = service.profile / 'input-layout.json'
        self.enabled_path = service.profile / 'input-enabled.json'

    def layout(self):
        if not self.path.exists():
            return None
        return validate_layout(json.loads(self.path.read_text()), self.service.device_id, self.service.peers)

    def layout_saved_status(self, saved_layout):
        if self.active_layout is not None and self.active_layout != saved_layout:
            return tr('布局已保存，重新启用键鼠后生效')
        return tr('布局已保存')

    def apply_layout_revocation(self, layout):
        active = self.active_layout
        if not active:
            return False
        local_was_host = active['controller_id'] == self.service.device_id
        if (active['controller_id'] != layout['controller_id'] or
                (local_was_host and active['positions'].keys() - layout['positions'].keys())):
            self.stop()
            # No unauthorised member may remain on the running core after a removal.
            self.clear_core_pins()
            return True
        return False

    def clear_core_pins(self):
        folder = self.path.parent / 'engine' / 'tls'
        for name in ['trusted-servers', 'trusted-clients']:
            path = folder / name
            if path.exists():
                path.write_text('')

    def process_finished(self, _exit_code=0, exit_status=QProcess.NormalExit):
        requested = self.stopping
        self.stopping = False
        self.active_layout = None
        self.link_state = None
        self.input_peers.clear()
        self.pending = b''
        self.restart_watchdog.stop()
        if self.reconnecting:
            QTimer.singleShot(0, self.restart_core)
            return
        self.status_changed.emit(tr('键鼠已停止') if requested or exit_status == QProcess.NormalExit
                                 else tr('输入核心意外退出 · 可重新连接'))

    def process_error(self, error):
        if error == QProcess.FailedToStart:
            self.active_layout = None
        self.status_changed.emit(tr('输入核心启动失败'))

    def revoke_removed_peers(self):
        with self.service.lock:
            peers = set(self.service.peers)
            saved = json.loads(self.path.read_text()) if self.path.exists() else None
            stale_saved = saved and not layout_peer_ids(saved, self.service.device_id) <= peers
            stale_active = self.active_layout and not layout_peer_ids(self.active_layout, self.service.device_id) <= peers
            if stale_saved:
                self.path.unlink()
        if stale_saved or stale_active:
            self.stop(disable=True)
            self.clear_core_pins()

    def start(self):
        layout = self.layout()
        if layout is None:
            raise TransferError(tr('请先设置屏幕布局'))
        self.launch(layout, self.preflight())

    def start_async(self, prompt_permission=False):
        if self.start_request is not None or self.stopping or self.process.state() != QProcess.NotRunning:
            return
        layout = self.layout()
        if layout is None:
            raise TransferError(tr('请先设置屏幕布局'))
        future = self.service.io_pool.submit(self.preflight)
        self.start_request = (future, layout, prompt_permission)
        future.add_done_callback(self.preflight_ready.emit)
        self.status_changed.emit(tr('正在启动键鼠'))

    def finish_start(self, future):
        if not self.start_request or future is not self.start_request[0]:
            return
        _, layout, prompt_permission = self.start_request
        self.start_request = None
        try:
            self.launch(layout, future.result())
        except PermissionError as error:
            self.status_changed.emit(str(error))
            if prompt_permission:
                self.permission_needed.emit()
        except (OSError, TransferError, ValueError, subprocess.SubprocessError) as error:
            self.status_changed.emit(str(error))

    def preflight(self):
        binary = find_core()
        if binary is None:
            raise TransferError(tr('内置输入核心尚未构建'))
        if sys.platform == 'darwin':
            helper = mac_drag_helper()
            capabilities = json.loads(subprocess.check_output([str(helper), '--capabilities'], text=True, timeout=3))
            if not capabilities['accessibilityGranted']:
                raise PermissionError(tr('需要辅助功能权限'))
        if sys.platform != 'win32' and subprocess.run(
                ['pgrep', '-x', 'deskflow-core'], capture_output=True, timeout=1).returncode == 0:
            raise TransferError(tr('现有键鼠服务仍在运行，请完成切换后启用'))
        environment = core_environment(binary)
        if sys.platform == 'darwin':
            bits, _ = self.wheel_policy(scroll.load(self.service.profile))
            environment.insert('INPUTBRIDGE_WHEEL_OPTIONS', str(bits))
        return binary, environment

    def launch(self, layout, prepared):
        if self.process.state() != QProcess.NotRunning:
            raise TransferError(tr('请先停止当前输入核心'))
        binary, environment = prepared
        with self.service.lock:
            if layout != self.layout():
                raise TransferError(tr('布局已修改，请重新启用键鼠'))
            mode, settings = write_core_settings(self.service, layout)
        environment.insert('INPUTBRIDGE_EVENTS', '1')
        environment.insert('INPUTBRIDGE_ASSET_CLIPBOARD', '1')
        environment.insert('INPUTBRIDGE_ENGINE_HOME', str(settings.parent))
        self.process.setProcessEnvironment(environment)
        self.process.setProgram(str(binary))
        self.process.setArguments([mode, '--settings', str(settings)])
        self.active_layout = layout
        self.process.start()
        atomic_json(self.enabled_path, {'enabled': True})
        self.status_changed.emit(tr('正在启动键鼠'))

    @staticmethod
    def wheel_policy(value):
        bits = scroll.encode(value)
        if not bits & 15:
            return bits, False
        try:
            # Avoid competing with another global scroll filter during trial.
            mos = subprocess.run(['/usr/bin/pgrep', '-x', 'Mos'], capture_output=True, timeout=1)
            if mos.returncode == 1:
                return bits, False
        except (OSError, subprocess.TimeoutExpired):
            pass
        return scroll.encode(value, local=False), True

    def save_wheel(self, value):
        settings = scroll.save(self.service.profile, value)
        bits, blocked = self.wheel_policy(settings)
        if self.process.state() != QProcess.Running:
            return tr('滚轮设置已保存') if not blocked else tr('已保存，退出 Mos 后再启用键鼠')
        from PySide6.QtNetwork import QLocalSocket
        socket = QLocalSocket()
        socket.connectToServer('inputbridge-core')
        try:
            if socket.waitForConnected(150):
                socket.write(('wheel=%d\n' % bits).encode('ascii'))
                socket.flush()
                if socket.bytesAvailable() or socket.waitForReadyRead(180):
                    if b'ok' in bytes(socket.readAll()).splitlines():
                        return tr('已应用') if not blocked else tr('退出 Mos，再点一次应用')
        finally:
            socket.disconnectFromServer()
        return tr('已保存，重新启用键鼠后生效')

    def restore(self):
        if self.enabled():
            try:
                self.start_async()
            except (OSError, TransferError) as error:
                self.status_changed.emit(str(error))

    def enabled(self):
        return self.enabled_path.exists() and json.loads(self.enabled_path.read_text()).get('enabled') is True

    def reconnect(self):
        if not self.enabled() or self.reconnecting or self.stopping or self.process.state() == QProcess.Starting:
            return
        if self.process.state() == QProcess.NotRunning:
            self.start_async()
            return
        self.reconnecting = True
        self.status_changed.emit(tr('正在重连键鼠'))
        self.request_process_stop()

    def stop_async(self):
        atomic_json(self.enabled_path, {'enabled': False})
        self.reconnecting = False
        self.start_request = None
        if self.process.state() == QProcess.NotRunning:
            self.status_changed.emit(tr('键鼠已停止'))
        elif not self.stopping:
            self.status_changed.emit(tr('正在停止键鼠'))
            self.request_process_stop()

    def request_process_stop(self):
        self.stopping = True
        socket = QLocalSocket(self)

        def send_stop():
            if self.stopping:
                socket.write(b'stop\n')
            socket.disconnectFromServer()

        def fallback(_):
            if self.stopping and self.process.state() == QProcess.Running:
                self.process.terminate()
            socket.deleteLater()

        self.restart_watchdog.start(2600)
        socket.connected.connect(send_stop)
        socket.disconnected.connect(socket.deleteLater)
        socket.errorOccurred.connect(fallback)
        socket.connectToServer('inputbridge-core')

    def kill_for_restart(self):
        if self.stopping and self.process.state() != QProcess.NotRunning:
            self.process.kill()

    def restart_core(self):
        if not self.reconnecting:
            return
        self.reconnecting = False
        try:
            if self.enabled():
                self.start_async()
        except (OSError, TransferError, ValueError, subprocess.SubprocessError) as error:
            self.status_changed.emit(str(error))

    def stop(self, disable=False):
        self.reconnecting = False
        self.start_request = None
        self.restart_watchdog.stop()
        if disable:
            atomic_json(self.enabled_path, {'enabled': False})
        if self.process.state() != QProcess.NotRunning:
            self.stopping = True
            from PySide6.QtNetwork import QLocalSocket
            socket = QLocalSocket(self)
            socket.connectToServer('inputbridge-core')
            if socket.waitForConnected(100):
                socket.write(b'stop\n')
                socket.waitForBytesWritten(100)
                socket.disconnectFromServer()
            else:
                self.process.terminate()
            socket.deleteLater()
            if not self.process.waitForFinished(2000):
                self.process.kill()
                self.process.waitForFinished(1000)

    def arm_file_drag(self, enabled=True):
        from PySide6.QtNetwork import QLocalSocket
        if self.process.state() != QProcess.Running:
            raise TransferError(tr('输入核心尚未运行'))
        socket = QLocalSocket(self)
        socket.connectToServer('inputbridge-core')
        if not socket.waitForConnected(100):
            socket.deleteLater()
            raise TransferError(tr('无法连接输入核心'))
        socket.write(b'file-drag=' + (b'1' if enabled else b'0') + b'\n')
        socket.waitForBytesWritten(100)
        socket.disconnectFromServer()
        socket.deleteLater()

    def read_events(self):
        raw = bytes(self.process.readAllStandardOutput())
        self.pending += raw
        if len(self.pending) > 65536:
            self.pending = b''
            return
        while b'\n' in self.pending:
            line, self.pending = self.pending.split(b'\n', 1)
            if line.startswith(b'IB_EVENT ') and len(line) <= 8192:
                try:
                    data = json.loads(line[9:])
                except (ValueError, UnicodeError):
                    continue
                if isinstance(data, dict) and data.get('event') in ('focus', 'button-up'):
                    if data['event'] == 'focus':
                        self.service.drags.trace('input-focus', code=
                            'local' if data.get('to') == screen_name(self.service.device_id) else 'peer')
                    elif data.get('button') == 1:
                        self.service.drags.trace('physical-release', code='left')
                    self.native_event.emit(data)
                elif isinstance(data, dict):
                    self.update_link_state(data)

    def update_link_state(self, event):
        if self.active_layout is None:
            return
        local_id = self.service.device_id
        host = self.active_layout['controller_id']
        kind = event.get('event')
        state = event.get('state')
        if kind == 'input-state':
            allowed = ('Listening',) if host == local_id else ('Connected', 'Disconnected')
            if state in allowed and state != self.link_state:
                self.link_state = state
                self.link_state_changed.emit()
        elif kind == 'input-peer' and host == local_id:
            screen = event.get('screen')
            if not isinstance(screen, str) or not screen.startswith('ib-'):
                return
            ident = screen[3:]
            connected = event.get('connected')
            if ident == local_id or ident not in self.active_layout['positions'] or type(connected) is not bool:
                return
            if connected:
                self.input_peers.add(ident)
            else:
                self.input_peers.discard(ident)
            self.link_state_changed.emit()
