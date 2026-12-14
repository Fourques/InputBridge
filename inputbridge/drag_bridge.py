"""Connect real edge drags, native input focus, and authenticated file sessions."""
from .i18n import tr
import base64
import os
from pathlib import Path
import sys
import time

from PySide6.QtCore import QObject, QProcess, Qt, QTimer, Signal
from PySide6.QtGui import QCursor

from .drag_native import LinuxDrag, MacDrag
from .drag_transfer import DestinationUnconfirmed, commit_direct_items, commit_native_destination, drop_rows
from .engine import screen_name
from .files import Cancelled, TransferError
from .routes import edge_target, neighbours
from .images import MAX_PREVIEW_BYTES, decode_raster, png_bytes


class DragBridge(QObject):
    future_ready = Signal(object, object)

    def __init__(self, window):
        super().__init__(window)
        self.window, self.service, self.engine = window, window.service, window.engine
        self.native = None
        self.edges = {}
        self.return_route = None
        self.remote_gesture = None
        self.focus = None
        self.context = None
        self.resume_delivery = None
        self.resumed_local = None
        self.resume_snapshot = None
        self.incoming = {}
        self.future_ready.connect(self.finish_future, Qt.QueuedConnection)
        self.last_arm = 0
        self.engine.process.started.connect(self.start)
        self.engine.process.finished.connect(self.stop)
        self.engine.native_event.connect(self.input_event)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(25)
        self.feedback_timer = QTimer(self)
        self.feedback_timer.timeout.connect(self.update_drop_feedback)

    def track_drop_feedback(self, entry):
        if entry['record']['manifest']['total_bytes'] >= 32 * 1024**2:
            entry.setdefault('feedback_position', QCursor.pos())
            if not self.feedback_timer.isActive():
                self.feedback_timer.start(160)

    def update_drop_feedback(self):
        for drag_id, entry in reversed(self.incoming.items()):
            total = entry['record']['manifest']['total_bytes']
            position = entry.get('feedback_position')
            if position is not None and not entry['record']['cancel'].is_set():
                roots = entry['record']['manifest']['roots']
                name = roots[0] if len(roots) == 1 else tr('{} 个项目').format(len(roots))
                self.window.drop_progress.update_drop(drag_id, position, name, entry['received'], total,
                                                      entry['future'].done())
                return
        self.feedback_timer.stop()

    def watch(self, future, callback):
        future.add_done_callback(lambda result: self.future_ready.emit(result, callback))

    def finish_future(self, future, callback):
        try:
            if future is None:
                callback()
            else:
                callback(future.result())
        except Exception as error:
            self.fail(error)

    def watch_gesture(self, future, drag_id, callback=None):
        def guarded():
            try:
                value = future.result()
                if callback:
                    callback(value)
            except Exception as error:
                if self.context and self.context['id'] == drag_id:
                    self.cancel_drag(drag_id, notify=True)
                self.fail(error)
        future.add_done_callback(lambda _: self.future_ready.emit(None, guarded))

    def tick(self):
        context = self.context
        if not context:
            return
        now = time.monotonic()
        if now >= context['deadline']:
            self.cancel_drag(context['id'], notify=True)
            self.window.transfer_title.setText(tr('拖放已超时'))
        elif (context.get('armed') and not context.get('crossed') and not context.get('released') and
              self.controls_input() and now - self.last_arm > .5):
            try:
                self.engine.arm_file_drag()
                self.last_arm = time.monotonic()
            except (OSError, TransferError):
                pass

    def controls_input(self):
        layout = self.engine.active_layout
        return bool(layout and layout['controller_id'] == self.service.device_id)

    def clear_context(self, drag_id):
        if not self.context or self.context['id'] != drag_id:
            return
        self.context = None
        if self.controls_input() and self.engine.process.state() == QProcess.Running:
            try:
                self.engine.arm_file_drag(False)
            except (OSError, TransferError):
                pass

    def cancel_drag(self, drag_id, notify=False):
        context = self.context
        if self.remote_gesture and self.remote_gesture['id'] == drag_id:
            self.remote_gesture = None
        self.clear_context(drag_id)
        if context and context['id'] == drag_id and context.get('coordinator'):
            if notify:
                self.route_command(context, 'route-cancel')
            return
        entry = self.incoming.get(drag_id)
        if entry:
            entry['record']['cancel'].set()
            if entry.get('ended') or entry.get('saving') or entry.get('requested'):
                roots = entry['record']['manifest']['roots']
                results = [entry.get('results', {}).get(index, 'unconfirmed') for index in range(len(roots))]
                self.window.show_drop_result(drag_id, drop_rows(roots, results, ['retained'] * len(roots)))
            self.cleanup(drag_id, notify=notify)
        elif notify:
            with self.service.lock:
                record = self.service.drags.incoming.pop(drag_id, None)
                if record:
                    record['cancel'].set()
                outgoing = self.service.drags.outgoing.pop(drag_id, None)
            if record or outgoing:
                self.watch(self.service.io_pool.submit(self.service.drags.send,
                    (record or outgoing)['peer'], 'cancel', {'id': drag_id}), lambda _: None)
        if isinstance(self.native, MacDrag):
            self.native.send({'op': 'cancel', 'drag': drag_id})
        elif self.native:
            self.native.cancel(drag_id)

    def fail(self, error):
        self.service.drags.trace('bridge-failed', (self.context or {}).get('id'),
                                 code=type(error).__name__)
        self.window.apply_event({'kind': 'error', 'message': str(error)})

    def start(self):
        self.stop()
        if self.service.paused:
            return
        layout = self.engine.active_layout
        if not layout:
            return
        if sys.platform not in {'darwin', 'linux'}:
            return
        if sys.platform == 'linux' and os.environ.get('XDG_SESSION_TYPE', '').lower() == 'wayland':
            return
        with self.service.lock:
            self.edges = neighbours(layout, self.service.device_id, self.service.peers)
            self.service.drags.layout = layout
        if not self.edges:
            return
        try:
            self.native = MacDrag(self) if sys.platform == 'darwin' else LinuxDrag(self)
            self.native.event.connect(self.native_event)
            self.native.start(tuple(self.edges))
        except Exception as error:
            self.fail(error)
            self.stop()

    def stop(self, *_):
        self.edges = {}
        self.return_route = None
        self.remote_gesture = None
        self.focus = None
        with self.service.lock:
            self.service.drags.layout = None
        self.feedback_timer.stop()
        self.window.drop_progress.reset()
        if self.context and self.engine.process.state() == QProcess.Running:
            try:
                self.engine.arm_file_drag(False)
            except TransferError:
                pass
        if self.native:
            self.native.stop()
            self.native.deleteLater()
            self.native = None
        self.context = None
        self.resume_delivery = None
        self.resumed_local = None
        self.resume_snapshot = None
        for entry in self.incoming.values():
            entry['record']['cancel'].set()
        self.incoming.clear()

    def source(self, event):
        peer_id = edge_target(self.edges, event.get('side'))
        if not self.native or not peer_id or self.context or self.service.paused:
            return
        if self.service.remote_paused.get(peer_id) or self.service.online.get(peer_id) is False:
            self.window.set_input_status(tr('目标设备未开启文件共享'))
            return
        layout = self.engine.active_layout
        if not layout or peer_id not in self.service.peers:
            return
        drag_id = event.get('drag')
        self.service.drags.trace('native-edge', drag_id)
        paths = event.get('paths')
        if not isinstance(paths, list) or not paths or not all(isinstance(p, str) for p in paths):
            return
        paths = [str(Path(path).absolute()) for path in paths]
        previous = self.resume_snapshot if self.resumed_local else None
        if previous and paths != [previous.tree[name][0] for name in previous.manifest['roots']]:
            previous = None
        self.context = {'id': drag_id, 'source': self.service.device_id,
                        'target': peer_id, 'armed': False, 'released': False,
                        'paths': paths,
                        'deadline': time.monotonic() + 45}
        self.window.begin_transfer()
        self.window.transfer_title.setText(tr('准备拖放'))
        self.window.transfer_hint.setText('')

        def prepare():
            preview = None
            if len(paths) == 1 and not previous:
                try:
                    data = png_bytes(decode_raster(paths[0], preview=True))
                    if 0 < len(data) <= MAX_PREVIEW_BYTES:
                        preview = base64.b64encode(data).decode("ascii")
                except OSError:
                    pass  # Preview failure must never prevent moving the original file.
            return self.service.drags.prepare(peer_id, paths, drag_id, preview, previous)

        future = self.service.work_pool.submit(prepare)

        def ready(manifest):
            if not self.context or self.context['id'] != drag_id or self.context.get('released'):
                with self.service.lock:
                    self.service.drags.outgoing.pop(drag_id, None)
                self.service.io_pool.submit(self.service.drags.send, peer_id, 'cancel', {'id': drag_id})
                return
            self.context['armed'] = True
            self.context['manifest'] = manifest
            with self.service.lock:
                record = self.service.drags.outgoing.get(drag_id)
                self.context['snapshot'] = record['offer'] if record else None
            self.context['deadline'] = time.monotonic() + 12
            if self.controls_input():
                self.engine.arm_file_drag()
            else:
                host = layout['controller_id']
                if host == peer_id:
                    command, fields = 'arm', {'id': drag_id}
                else:
                    command, fields = 'route-arm', {'id': drag_id, 'target': peer_id}
                future = self.service.io_pool.submit(self.service.drags.send, host, command, fields)
                self.watch_gesture(future, drag_id)
        self.watch_gesture(future, drag_id, ready)

    def resume_source(self, context):
        drag_id = context['id']
        self.clear_context(drag_id)
        self.resumed_local = drag_id
        self.resume_snapshot = context.get('snapshot')
        self.window.transfer_title.setText(tr('已回到来源屏'))
        self.window.dismiss_transfer.start(3000)
        self.native.resume_local(drag_id, context['paths'], context['manifest'])
        QTimer.singleShot(90000, lambda: self.cancel_drag(drag_id)
                          if self.resumed_local == drag_id else None)

    def return_to_source(self, context):
        drag_id = context['id']
        self.service.drags.trace('input-returned', drag_id)
        if context['source'] == self.service.device_id:
            self.cancel_drag(drag_id, notify=True)
            self.resume_source(context)
        else:
            self.cancel_drag(drag_id)
            peer_id = context['source']
            future = self.service.io_pool.submit(self.service.drags.send, peer_id, 'return', {'id': drag_id})
            self.resume_delivery = (peer_id, drag_id, future)
            self.watch(future, lambda _: None)

    def release_resumed(self):
        if self.resumed_local and self.native:
            self.native.released(self.resumed_local)
        if self.resume_delivery:
            peer_id, drag_id, delivered = self.resume_delivery
            self.resume_delivery = None

            def release(_):
                self.service.io_pool.submit(self.service.drags.send, peer_id, 'return-up', {'id': drag_id})
            self.watch(delivered, release)

    def route_command(self, context, action):
        # Dispatch in focus order even if the physical release follows immediately.
        previous = context.get('delivery')
        def send():
            if previous:
                previous.result()
            return self.service.drags.send(context['source'], action,
                    {'id': context['id'], 'target': context['target']})
        context['delivery'] = self.service.io_pool.submit(send)
        self.watch_gesture(context['delivery'], context['id'])

    def route_event(self, event):
        action, ident = event['kind'], event['drag_id']
        source, target = event['peer_id'], event['target']
        context = self.context
        if action == 'drag-route-arm':
            if not self.controls_input() or not self.native:
                return
            if context and context['id'] == ident:
                return
            request = dict(id=ident, source=source, target=target, coordinator=True,
                           armed=True, released=False, deadline=time.monotonic()+12)
            if (context or self.focus != screen_name(source)
                    or not {source, target} <= self.engine.input_peers):
                self.route_command(request, 'route-cancel')
                return
            self.context = request
            self.engine.arm_file_drag()
            return
        layout = self.engine.active_layout
        if not layout or source != layout['controller_id'] or not self.native:
            return
        if action == 'drag-route-return-up':
            if self.resumed_local == ident:
                self.native.released(ident)
            return
        if not context or context['id'] != ident or context['target'] != target:
            return
        if action == 'drag-route-cancel':
            self.cancel_drag(ident, notify=True)
        elif action == 'drag-route-cross' and not context.get('crossed'):
            context['crossed'] = True
            context['deadline'] = time.monotonic()+90
            self.forward_source(context)
        elif action == 'drag-route-up' and context.get('crossed'):
            self.send_release(context)
        elif action == 'drag-route-return' and context.get('crossed'):
            with self.service.lock:
                outgoing = self.service.drags.outgoing.get(ident)
                if not outgoing:
                    return
                outgoing['returned'] = True
            self.service.io_pool.submit(self.service.drags.send, target, 'cancel', {'id': ident})
            self.resume_source(context)

    def forward_source(self, context):
        ident, target = context['id'], context['target']
        self.service.drags.handed_off(ident, target)
        if isinstance(self.native, MacDrag):
            self.native.send({'op': 'swallow', 'drag': ident})
        else:
            self.native.swallow(ident)
        future = self.service.io_pool.submit(self.service.drags.send, target, 'begin', {'id': ident})
        context['begin'] = future
        self.watch_gesture(future, ident)

    def send_release(self, context):
        # A fast release must not race the begin request on another TLS connection.
        def release():
            context['begin'].result()
            self.service.drags.send(context['target'], 'button-up', {'id': context['id']})
        self.watch(self.service.io_pool.submit(release), lambda _: None)
        self.clear_context(context['id'])

    def input_event(self, event):
        released = event['event'] == 'button-up' and event.get('button') == 1
        if event['event'] == 'focus':
            self.focus = event.get('to')
        if released:
            if self.return_route:
                self.route_command(self.return_route, 'route-return-up')
                self.return_route = None
            self.release_resumed()
        context = self.context
        if not context:
            return
        drag_id = context['id']
        if (event['event'] == 'focus' and context.get('crossed') and
                event.get('from') == screen_name(context['target']) and
                event.get('to') == screen_name(context['source'])):
            if not context.get('released') and event.get('buttons', 0) & (1 << 1):
                if context.get('coordinator'):
                    self.route_command(context, 'route-return')
                    self.return_route = context
                    self.clear_context(drag_id)
                else:
                    self.return_to_source(context)
            else:
                self.clear_context(drag_id)
            return
        if event['event'] == 'focus' and context.get('armed') and not context.get('crossed'):
            if event.get('from') != screen_name(context['source']) or event.get('to') != screen_name(context['target']):
                self.cancel_drag(drag_id, notify=True)
                return
            if not event.get('buttons', 0) & (1 << 1):
                self.cancel_drag(drag_id, notify=True)
                return
            context['crossed'] = True
            self.resume_delivery = None
            context['deadline'] = time.monotonic() + 90
            self.service.drags.trace('input-crossed', drag_id)
            self.return_route = None
            if context.get('coordinator'):
                self.route_command(context, 'route-cross')
            elif context['source'] == self.service.device_id:
                self.forward_source(context)
            else:
                record = self.service.drags.incoming.get(drag_id)
                if record is None or record['cancel'].is_set():
                    self.cancel_drag(drag_id, notify=True)
                    return
                if not record['begun']:
                    record['begun'] = True
                    # Start on this focus event before a queued release can overtake it.
                    self.begin(drag_id)
                future = self.service.io_pool.submit(self.service.drags.send, context['source'], 'swallow', {'id': drag_id})
                self.watch(future, lambda _: None)
        elif released:
            if (context.get('crossed') and event.get('screen') and
                    event['screen'] != screen_name(context['target'])):
                self.cancel_drag(drag_id, notify=True)
                return
            context['released'] = True
            self.engine.arm_file_drag(False)
            if not context.get('crossed'):
                self.cancel_drag(drag_id, notify=True)
                return
            if context.get('coordinator'):
                self.route_command(context, 'route-up')
                self.clear_context(drag_id)
            elif context['target'] != self.service.device_id:
                self.send_release(context)
            else:
                if isinstance(self.native, MacDrag):
                    self.native.send({'op': 'buttonUp', 'drag': drag_id})
                self.clear_context(drag_id)

    def service_event(self, event):
        kind, drag_id = event['kind'], event['drag_id']
        if kind in ('drag-finish', 'drag-source-retained', 'drag-cancel'):
            self.forget_gesture(drag_id)
        if kind.startswith('drag-route-'):
            self.route_event(event)
        elif kind == 'drag-arm':
            if not self.native or event.get('peer_id') not in self.edges.values() or not self.controls_input():
                return
            if self.context:
                if self.context['id'] != drag_id:
                    self.cancel_drag(drag_id, notify=True)
                return
            if len(self.edges) > 1 and self.focus != screen_name(event['peer_id']):
                self.cancel_drag(drag_id, notify=True)
                return
            self.context = {'id': drag_id, 'source': event['peer_id'],
                            'target': self.service.device_id, 'armed': True, 'released': False,
                            'deadline': time.monotonic() + 12}
            self.engine.arm_file_drag()
        elif kind == 'drag-begin':
            peer = event.get('peer_id')
            if (peer not in self.edges.values() or
                    (self.controls_input() and (not self.context or self.context['id'] != drag_id
                     or self.context['source'] != peer or not self.context.get('crossed')))):
                self.cancel_drag(drag_id, notify=True)
                return
            self.begin(drag_id)
        elif kind == 'drag-button-up' and self.native:
            if isinstance(self.native, MacDrag):
                self.native.send({'op': 'buttonUp', 'drag': drag_id})
            else:
                self.native.released(drag_id)
        elif kind in ('drag-finish', 'drag-source-retained'):
            if not self.context or self.context['id'] == drag_id:
                self.clear_context(drag_id)
                self.window.dismiss_transfer.start(3500)
                self.window.transfer_title.setText(tr('拖放完成') if kind == 'drag-finish' else tr('已复制 · 源文件保留'))
        elif kind == 'drag-return':
            context = self.context
            if not context and self.remote_gesture and self.remote_gesture['id'] == drag_id:
                context, self.remote_gesture = self.remote_gesture, None
            if (context and context['id'] == drag_id and context['source'] == self.service.device_id
                    and self.native and 'manifest' in context):
                self.resume_source(context)
        elif kind == 'drag-return-up':
            if self.resumed_local == drag_id and self.native:
                self.native.released(drag_id)
        elif kind == 'drag-swallow' and self.native:
            if (self.context and self.context['id'] == drag_id and self.engine.active_layout
                    and event['peer_id'] == self.engine.active_layout['controller_id']):
                self.service.drags.handed_off(drag_id, event['peer_id'])
                # The controller owns the physical release. Keep just the return
                # gesture, without the 12s arm timer cancelling a long transfer.
                self.remote_gesture = self.context
                self.clear_context(drag_id)
                QTimer.singleShot(90000, lambda: self.forget_gesture(drag_id))
                self.native.send({'op': 'swallow', 'drag': drag_id}) if isinstance(self.native, MacDrag) else self.native.swallow(drag_id)
        elif kind == 'drag-cancel':
            self.cancel_drag(drag_id)
        elif kind == 'drag-receive-error':
            if drag_id in self.incoming:
                entry = self.incoming[drag_id]
                if not entry['requested'] and not entry.get('saving'):
                    roots = entry['record']['manifest']['roots']
                    self.cancel_drag(drag_id, notify=True)
                    self.window.show_drop_result(drag_id, drop_rows(roots, ['failed'] * len(roots),
                                                                  ['retained'] * len(roots)))
        elif kind == 'drag-settled':
            entry = self.incoming.get(drag_id)
            if entry and not entry.get('saving'):
                self.finish_drop(drag_id, entry)
        elif kind == 'drag-linux-ended':
            QTimer.singleShot(event['delay'], lambda: self.service.emit('drag-settled', drag_id=drag_id))
        elif kind in ('drag-direct-result', 'drag-promise-result'):
            if kind == 'drag-promise-result' and isinstance(self.native, MacDrag):
                message = {'op': 'written', 'drag': drag_id, 'index': event['index']}
                if event['result'] != 'saved':
                    message['error'] = tr('未确认目标保存，源文件已保留')
                self.native.send(message)
            entry = self.incoming.get(drag_id)
            if entry:
                if kind == 'drag-direct-result':
                    entry['results'].update(enumerate(event['results']))
                else:
                    entry['results'][event['index']] = event['result']
                self.finish_drop(drag_id, entry)

    def forget_gesture(self, drag_id):
        if self.remote_gesture and self.remote_gesture['id'] == drag_id:
            self.remote_gesture = None

    def begin(self, drag_id):
        self.service.drags.trace('native-begin', drag_id)
        if not self.native:
            raise TransferError(tr('原生拖放尚未启用'))
        record = self.service.drags.incoming.get(drag_id)
        if record is None or drag_id in self.incoming:
            return
        if record.get('released'):
            record['cancel'].set()
            self.incoming[drag_id] = {'record': record}
            self.cleanup(drag_id)
            return
        manifest = record['manifest']
        entry = {'record': record, 'results': {}, 'requested': set(), 'settle': 0, 'received': 0,
                 'activity': time.monotonic()}

        def progress(done=None, _total=None):
            if done is not None:
                entry['received'] = done
            entry['activity'] = time.monotonic()

        entry['progress'] = progress
        future = self.service.work_pool.submit(self.service.drags.receive, drag_id, progress)
        entry['future'] = future
        self.incoming[drag_id] = entry

        def receive_done(result):
            if not result.cancelled() and (error := result.exception()) is not None and not isinstance(error, Cancelled):
                self.service.emit('drag-receive-error', drag_id=drag_id)
        future.add_done_callback(receive_done)
        self.window.begin_transfer()
        self.window.transfer_title.setText(tr('正在拖放'))
        self.window.transfer_hint.setText('')
        if isinstance(self.native, MacDrag):
            entries = {e['path']: e for e in manifest['entries']}
            items = [{'name': name, 'dir': entries[name]['kind'] == 'directory'} for name in manifest['roots']]
            self.native.send({'op': 'start', 'drag': drag_id, 'items': items,
                              'preview': manifest.get('preview_png') if len(items) == 1 else None})
        else:
            # QDrag enters a nested native loop; defer until the service queue is drained.
            save = (lambda path: self.write_direct(drag_id, path)) if record['move'] else None
            QTimer.singleShot(0, lambda: self.native.incoming(drag_id, manifest, future, save=save,
                              activity=lambda: entry['activity'], cancel=record['cancel'])
                              if self.native and drag_id in self.incoming else None)

    def native_event(self, event):
        try:
            if event.get('event') == 'edgeDrag':
                self.source(event)
            elif event.get('event') == 'dragStarted':
                self.service.drags.trace('native-started', event.get('drag'))
            elif event.get('event') == 'dragWrite':
                self.write_promise(event)
            elif event.get('event') == 'dragEnded':
                drag_id = event['drag']
                result = event.get('result')
                reason = event.get('reason')
                if self.resumed_local == drag_id:
                    self.resumed_local = None
                    self.resume_snapshot = None
                    with self.service.lock:
                        outgoing = self.service.drags.outgoing.get(drag_id)
                        if outgoing and outgoing.get('returned'):
                            self.service.drags.outgoing.pop(drag_id)
                    return
                code = 'dropped' if result == 'dropped' else 'failed' if result == 'failed' else 'cancelled'
                if reason in ('busy', 'arming-timeout'):
                    code = reason
                self.service.drags.trace('native-ended', drag_id, code=code)
                entry = self.incoming.get(drag_id)
                if not entry:
                    return
                if result != 'dropped' and not entry.get('saving'):
                    entry['record']['cancel'].set()
                    self.window.transfer_title.setText(tr('拖放已取消'))
                    self.window.dismiss_transfer.start(3000)
                else:
                    self.window.transfer_title.setText(tr('已放下'))
                    self.track_drop_feedback(entry)
                self.clear_context(drag_id)
                entry['ended'] = True
                if isinstance(self.native, MacDrag):
                    entry['move_target'] = event.get('moveTarget') is True
                    self.finish_drop(drag_id, entry)
                elif entry.get('saving'):
                    self.finish_drop(drag_id, entry)
                else:
                    # On X11 the file manager requests Direct Save after QDrag returns.
                    delay = 7000 if result == 'dropped' and entry['record']['move'] else 0
                    entry['future'].add_done_callback(lambda _: self.service.emit(
                        'drag-linux-ended', drag_id=drag_id, delay=delay))
        except Exception as error:
            self.fail(error)

    def write_direct(self, drag_id, path):
        entry = self.incoming.get(drag_id)
        if not entry or entry.get('saving') or entry['record']['cancel'].is_set():
            raise TransferError(tr('拖放已取消'))
        entry['saving'] = True
        entry['move_target'] = True
        self.track_drop_feedback(entry)
        entry['progress']()

        def write():
            paths = entry['future'].result()
            return commit_direct_items(paths, path, self.service.profile / 'cache', entry['record']['cancel'],
                                       entry['progress'])

        future = self.service.work_pool.submit(write)
        def done(result):
            try:
                results = result.result()
            except Exception:
                results = ['failed'] * len(entry['record']['manifest']['roots'])
            self.service.emit('drag-direct-result', drag_id=drag_id, results=results)
        future.add_done_callback(done)
        return future

    def write_promise(self, event):
        drag_id, index = event['drag'], event['index']
        entry = self.incoming.get(drag_id)
        if not entry or type(index) is not int or not 0 <= index < len(entry['record']['manifest']['roots']):
            if isinstance(self.native, MacDrag) and type(index) is int:
                self.native.send({'op': 'written', 'drag': drag_id, 'index': index, 'error': tr('拖放已取消')})
            return
        if index in entry['requested']:
            return
        self.track_drop_feedback(entry)
        entry['requested'].add(index)
        # Destination came from our child helper's NSFilePromiseProvider callback.
        destination = event['path']

        def write():
            paths = entry['future'].result()
            return commit_native_destination(paths[index], destination, self.service.profile / 'cache',
                                             entry['record']['cancel'])
        future = self.service.work_pool.submit(write)

        def done(result):
            try:
                result.result()
                status = 'saved'
            except DestinationUnconfirmed:
                status = 'unconfirmed'
            except Exception:
                status = 'failed'
            self.service.emit('drag-promise-result', drag_id=drag_id, index=index,
                              result=status)
        future.add_done_callback(done)

    def finish_drop(self, drag_id, entry, settled=False):
        record = entry['record']
        if self.incoming.get(drag_id) is not entry or not entry.get('ended'):
            return
        roots = record['manifest']['roots']
        if entry.get('saving') and len(entry['results']) < len(roots):
            return
        if entry['requested'] - entry['results'].keys():
            return
        if isinstance(self.native, MacDrag) and not record['cancel'].is_set():
            if len(entry['results']) < len(roots) and not settled:
                entry['settle'] += 1
                generation = entry['settle']
                QTimer.singleShot(10000, lambda: self.finish_drop(drag_id, entry, settled=True)
                                  if entry['settle'] == generation else None)
                return
        results = [entry['results'].get(index, 'unconfirmed') for index in range(len(roots))]
        confirm = (record['move'] and record.get('item_receipts') and entry.get('move_target') and
                   not record['cancel'].is_set())
        entry['awaiting_receipt'] = confirm
        self.cleanup(drag_id, notify=not confirm)
        sources = ['unknown' if confirm and result == 'saved' else 'retained' for result in results]
        self.window.show_drop_result(drag_id, drop_rows(roots, results, sources))
        if confirm:
            future = self.service.io_pool.submit(self.service.drags.confirm_items,
                record['peer'], drag_id, record['manifest']['id'], results)
            def received(states):
                if all(state in ('moved', 'retained') for state in states):
                    self.release_cache(entry)
                self.window.show_drop_result(drag_id, drop_rows(roots, results, states), update=True)
            self.watch(future, received)

    def release_cache(self, entry):
        def release(future):
            if not future.cancelled() and future.exception() is None:
                self.service.cache.release(future.result())
        if entry.get('future') is not None:
            entry['future'].add_done_callback(release)

    def cleanup(self, drag_id, notify=True):
        entry = self.incoming.pop(drag_id, None)
        self.clear_context(drag_id)
        if entry and not entry.get('awaiting_receipt'):
            self.release_cache(entry)
        if entry and notify:
            action = 'cancel' if entry['record']['cancel'].is_set() else 'finish'
            self.watch(self.service.io_pool.submit(self.service.drags.send,
                entry['record']['peer'], action, {'id': drag_id}), lambda _: None)
        with self.service.lock:
            self.service.drags.incoming.pop(drag_id, None)
