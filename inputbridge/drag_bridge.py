"""Connect real edge drags, native input focus, and authenticated file sessions."""
import base64
from pathlib import Path
import sys
import time

from PySide6.QtCore import QObject, QProcess, Qt, QTimer, Signal
from PySide6.QtGui import QCursor

from .drag_native import LinuxDrag, MacDrag
from .drag_transfer import DestinationUnconfirmed, commit_direct_items, commit_native_destination, drop_rows
from .engine import screen_name
from .files import Cancelled, TransferError
from .images import MAX_PREVIEW_BYTES, decode_raster, png_bytes


class DragBridge(QObject):
    future_ready = Signal(object, object)

    def __init__(self, window):
        super().__init__(window)
        self.window, self.service, self.engine = window, window.service, window.engine
        self.native = None
        self.peer_id = None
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
                name = roots[0] if len(roots) == 1 else f'{len(roots)} 个项目'
                self.window.drop_progress.update_drop(drag_id, position, name, entry['received'], total,
                                                      entry['future'].done())
                return
        self.feedback_timer.stop()

    def watch(self, future, callback):
        future.add_done_callback(lambda result: self.future_ready.emit(result, callback))

    def finish_future(self, future, callback):
        try:
            callback(future.result())
        except Exception as error:
            self.fail(error)

    def tick(self):
        context = self.context
        if not context:
            return
        now = time.monotonic()
        if now >= context['deadline']:
            self.cancel_drag(context['id'], notify=True)
            self.window.transfer_title.setText('拖放已超时')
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
        self.clear_context(drag_id)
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
                    self.peer_id, 'cancel', {'id': drag_id}), lambda _: None)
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
        peers = [i for i in layout['positions'] if i != self.service.device_id]
        if len(peers) != 1:
            return
        self.peer_id = peers[0]
        x, y = layout['positions'][self.service.device_id]
        px, py = layout['positions'][self.peer_id]
        side = 'right' if px > x else 'left' if px < x else 'down' if py > y else 'up'
        try:
            self.native = MacDrag(self) if sys.platform == 'darwin' else LinuxDrag(self)
            self.native.event.connect(self.native_event)
            self.native.start(side)
        except Exception as error:
            self.fail(error)
            self.stop()

    def stop(self, *_):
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
        if not self.native or not self.peer_id or self.context:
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
                        'target': self.peer_id, 'armed': False, 'released': False,
                        'paths': paths,
                        'deadline': time.monotonic() + 45}
        self.window.transfer.show()
        self.window.transfer_title.setText('准备拖放')
        self.window.transfer_hint.setText('')
        peer_id = self.peer_id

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
                self.service.io_pool.submit(self.service.drags.send, self.peer_id, 'cancel', {'id': drag_id})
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
                future = self.service.io_pool.submit(self.service.drags.send, self.peer_id, 'arm', {'id': drag_id})
                self.watch(future, lambda _: None)
        self.watch(future, ready)

    def resume_source(self, context):
        drag_id = context['id']
        self.clear_context(drag_id)
        self.resumed_local = drag_id
        self.resume_snapshot = context.get('snapshot')
        self.window.transfer_title.setText('已回到来源屏')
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

    def input_event(self, event):
        released = event['event'] == 'button-up' and event.get('button') == 1
        if released:
            self.release_resumed()
        context = self.context
        if not context:
            return
        drag_id = context['id']
        if (event['event'] == 'focus' and context.get('crossed') and
                event.get('from') == screen_name(context['target']) and
                event.get('to') == screen_name(context['source'])):
            if not context.get('released') and event.get('buttons', 0) & (1 << 1):
                self.return_to_source(context)
            else:
                self.clear_context(drag_id)
            return
        if event['event'] == 'focus' and context.get('armed') and not context.get('crossed'):
            if event.get('from') != screen_name(context['source']) or event.get('to') != screen_name(context['target']):
                return
            if not event.get('buttons', 0) & (1 << 1):
                self.cancel_drag(drag_id, notify=True)
                return
            context['crossed'] = True
            self.resume_delivery = None
            context['deadline'] = time.monotonic() + 90
            self.service.drags.trace('input-crossed', drag_id)
            if context['source'] == self.service.device_id:
                self.service.drags.handed_off(drag_id, self.peer_id)
                self.native.send({'op': 'swallow', 'drag': drag_id}) if isinstance(self.native, MacDrag) else self.native.swallow(drag_id)
                future = self.service.io_pool.submit(self.service.drags.send, self.peer_id, 'begin', {'id': drag_id})
                self.watch(future, lambda _: None)
            else:
                record = self.service.drags.incoming.get(drag_id)
                if record is None or record['cancel'].is_set():
                    self.cancel_drag(drag_id, notify=True)
                    return
                if not record['begun']:
                    record['begun'] = True
                    self.service.emit('drag-begin', drag_id=drag_id, peer_id=self.peer_id)
                future = self.service.io_pool.submit(self.service.drags.send, self.peer_id, 'swallow', {'id': drag_id})
                self.watch(future, lambda _: None)
        elif released:
            context['released'] = True
            self.engine.arm_file_drag(False)
            if not context.get('crossed'):
                self.cancel_drag(drag_id, notify=True)
                return
            if context['target'] != self.service.device_id:
                self.watch(self.service.io_pool.submit(self.service.drags.send,
                    self.peer_id, 'button-up', {'id': drag_id}), lambda _: None)
                self.clear_context(drag_id)
            elif isinstance(self.native, MacDrag):
                self.native.send({'op': 'buttonUp', 'drag': drag_id})

    def service_event(self, event):
        kind, drag_id = event['kind'], event['drag_id']
        if kind == 'drag-arm':
            if not self.controls_input():
                return
            if self.context:
                if self.context['id'] != drag_id:
                    self.cancel_drag(drag_id, notify=True)
                return
            self.context = {'id': drag_id, 'source': event['peer_id'],
                            'target': self.service.device_id, 'armed': True, 'released': False,
                            'deadline': time.monotonic() + 12}
            self.engine.arm_file_drag()
        elif kind == 'drag-begin':
            self.begin(drag_id)
        elif kind == 'drag-button-up' and self.native:
            if isinstance(self.native, MacDrag):
                self.native.send({'op': 'buttonUp', 'drag': drag_id})
            else:
                self.native.released(drag_id)
        elif kind in ('drag-finish', 'drag-source-retained'):
            if not self.context or self.context['id'] == drag_id:
                self.clear_context(drag_id)
                self.window.transfer_title.setText('拖放完成' if kind == 'drag-finish' else '已复制 · 源文件保留')
        elif kind == 'drag-return':
            context = self.context
            if (context and context['id'] == drag_id and context['source'] == self.service.device_id
                    and self.native and 'manifest' in context):
                self.resume_source(context)
        elif kind == 'drag-return-up':
            if self.resumed_local == drag_id and self.native:
                self.native.released(drag_id)
        elif kind == 'drag-swallow' and self.native:
            if self.context and self.context['id'] == drag_id:
                self.service.drags.handed_off(drag_id, event['peer_id'])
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
                    message['error'] = '未确认目标保存，源文件已保留'
                self.native.send(message)
            entry = self.incoming.get(drag_id)
            if entry:
                if kind == 'drag-direct-result':
                    entry['results'].update(enumerate(event['results']))
                else:
                    entry['results'][event['index']] = event['result']
                self.finish_drop(drag_id, entry)

    def begin(self, drag_id):
        self.service.drags.trace('native-begin', drag_id)
        if not self.native:
            raise TransferError('原生拖放尚未启用')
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
        self.window.transfer.show()
        self.window.transfer_title.setText('正在拖放')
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
                    self.window.transfer_title.setText('拖放已取消')
                else:
                    self.window.transfer_title.setText('已放下')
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
            raise TransferError('拖放已取消')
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
                self.native.send({'op': 'written', 'drag': drag_id, 'index': index, 'error': '拖放已取消'})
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
        self.cleanup(drag_id, notify=not confirm)
        sources = ['unknown' if confirm and result == 'saved' else 'retained' for result in results]
        self.window.show_drop_result(drag_id, drop_rows(roots, results, sources))
        if confirm:
            future = self.service.io_pool.submit(self.service.drags.confirm_items,
                record['peer'], drag_id, record['manifest']['id'], results)
            self.watch(future, lambda states: self.window.show_drop_result(
                drag_id, drop_rows(roots, results, states), update=True))

    def cleanup(self, drag_id, notify=True):
        entry = self.incoming.pop(drag_id, None)
        self.clear_context(drag_id)
        if entry and notify:
            action = 'cancel' if entry['record']['cancel'].is_set() else 'finish'
            self.watch(self.service.io_pool.submit(self.service.drags.send,
                entry['record']['peer'], action, {'id': drag_id}), lambda _: None)
        with self.service.lock:
            self.service.drags.incoming.pop(drag_id, None)
