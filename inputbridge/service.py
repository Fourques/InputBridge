"""Paired LAN transport for files and copied images. Input events use a separate core."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import hashlib
import hmac
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import queue
import secrets
import socket
from socketserver import TCPServer
import sys
import threading
import time
import uuid

from .cache import Cache
from .files import (Cancelled, CHUNK, Offer, TransferError, build_image_offer, build_offer,
                    check_cancel, receive_offer, validate_manifest, ID, OFFER_TTL, stamp)
from .security import (MAX_JSON, PinnedConnection, atomic_json, decode_invite,
                       encode_invite, identity, request_json, validate_device)


class SendBudget:
    """One smooth upload budget across all peers; leave room for interactive input."""
    def __init__(self, bytes_per_second=4 * 1024**2):
        if bytes_per_second <= 0:
            raise ValueError('Upload budget must be positive')
        self.rate = bytes_per_second
        self.lock = threading.Lock()
        self.next_slot = 0.0

    def wait(self, size, closed):
        with self.lock:
            now = time.monotonic()
            slot = max(now, self.next_slot)
            self.next_slot = slot + size / self.rate
        return not closed.wait(max(0, slot - now))


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, service):
        self.service = service
        self.slots = threading.BoundedSemaphore(8)
        super().__init__(address, Handler)

    def server_bind(self):
        # HTTPServer normally resolves the address in reverse before listening.
        # InputBridge advertises an explicit address, so startup needs only the socket.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def get_request(self):
        connection, address = self.socket.accept()
        connection.settimeout(15)
        return self.service.tls.wrap_socket(connection, server_side=True,
                                            do_handshake_on_connect=False), address

    def process_request(self, request, address):
        if not self.slots.acquire(False):
            request.close()
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()

    def handle_error(self, request, address):
        pass  # No request bodies, credentials or private paths in default logs.


class Handler(BaseHTTPRequestHandler):
    server_version = "InputBridge/0.1"

    def log_message(self, *args):
        pass

    def reply(self, status, value):
        raw = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def authenticated(self):
        ident = self.headers.get("X-InputBridge-Device", "")
        supplied = self.headers.get("Authorization", "")
        with self.server.service.lock:
            peer = self.server.service.peers.get(ident)
            if peer and hmac.compare_digest(supplied, "Bearer " + peer["incoming_token"]):
                self.session_peer = peer
                return ident
        raise TransferError("设备尚未配对或配对已被移除")

    def do_POST(self):
        if self.path.startswith('/v2/drag/'):
            stage, sender, data = 'auth', None, None
            action = self.path.removeprefix('/v2/drag/')
            try:
                sender = self.authenticated()
                stage = 'body'
                if self.headers.get('Transfer-Encoding'):
                    raise TransferError('无效请求')
                size = int(self.headers.get('Content-Length', '0'))
                if not 1 <= size <= MAX_JSON:
                    raise TransferError('拖放请求过大')
                data = json.loads(self.rfile.read(size))
                stage = 'session'
                result = self.server.service.drags.accept(sender, action, data)
                self.server.service.drags.trace('accepted', data.get('id'), action)
                self.reply(200, {'ok': True, **(result or {})})
            except (TransferError, ValueError, KeyError, TypeError) as error:
                code = getattr(error, 'code', stage + '-invalid')
                self.server.service.drags.trace('rejected',
                    data.get('id') if isinstance(data, dict) else None, action, code)
                self.reply(400, {'error': '拖放请求失败 [' + code + ']'})
            return
        if self.path == '/v2/input/layout':
            try:
                sender = self.authenticated()
                if self.headers.get('Transfer-Encoding'):
                    raise TransferError('无效请求')
                size = int(self.headers.get('Content-Length', '0'))
                if not 1 <= size <= 8192:
                    raise TransferError('布局请求大小无效')
                self.server.service.accept_input_layout(sender, json.loads(self.rfile.read(size)))
                self.reply(200, {'ok': True})
            except (TransferError, ValueError, KeyError, TypeError):
                self.reply(400, {'error': '未授权或布局无效'})
            return
        if self.path != "/v1/pair":
            self.reply(404, {"error": "未知操作"})
            return
        try:
            if self.headers.get("Transfer-Encoding"):
                raise TransferError("不接受分块配对请求")
            size = int(self.headers.get("Content-Length", "0"))
            if not 1 <= size <= 8192:
                raise TransferError("配对请求大小无效")
            data = json.loads(self.rfile.read(size))
            result = self.server.service.accept_pair(data)
            self.reply(200, result)
        except (TransferError, ValueError, KeyError, TypeError):
            self.reply(400, {"error": "配对邀请已失效或请求不合法，请重新生成邀请"})

    def do_GET(self):
        try:
            peer_id = self.authenticated()
        except TransferError as error:
            self.reply(401, {"error": str(error)})
            return
        service = self.server.service
        if self.path == '/v3/input/layout':
            try:
                self.reply(200, service.input_layout_for(peer_id))
            except (TransferError, OSError, ValueError):
                self.reply(409, {'error': '主控尚未把本机加入布局'})
            return
        if self.path == "/v1/offer":
            with service.lock:
                offer = service.clipboard_offer_for(peer_id, self.session_peer)
                if offer and time.monotonic() >= offer.expires:
                    offer = None
                payload = service.offer_payload(offer)
            self.reply(200, payload)
            return
        parts = self.path.split("/")
        drag_request = len(parts) == 6 and parts[1:4] == ['v2', 'drag', 'file']
        if not drag_request and (len(parts) != 5 or parts[1:3] != ["v1", "file"]):
            self.reply(404, {"error": "未知操作"})
            return
        with service.lock:
            offer_id, file_id = (parts[4], parts[5]) if drag_request else (parts[3], parts[4])
            offer = service.drags.source_offer(offer_id, peer_id) if drag_request else service.clipboard_offer_for(peer_id, self.session_peer)
            valid = not service.paused and offer is not None and offer.manifest["id"] == offer_id
        if not valid:
            self.reply(409, {"error": "复制事件已更改，请重新复制"})
            return
        try:
            handle = offer.open_file(file_id)
        except (TransferError, OSError):
            self.reply(409, {"error": "源文件不可用或已发生变化，请重新复制"})
            return
        size = offer.file_size(file_id)
        digest = hashlib.sha256() if drag_request and offer.manifest.get('stream_digest') else None
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(size + (digest.digest_size if digest else 0)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        with handle:
            remaining = size
            while remaining:
                with service.lock:
                    current = service.drags.source_offer(offer_id, peer_id) if drag_request else service.clipboard_offer_for(peer_id, self.session_peer)
                    if service.paused or peer_id not in service.peers or current is not offer:
                        return
                # Small paced writes avoid filling the LAN queue with 256 KiB bursts.
                data = handle.read(min(16 * 1024, remaining))
                if not data:
                    return
                if not service.send_budget.wait(len(data), service.closed):
                    return
                with service.lock:
                    current = service.drags.source_offer(offer_id, peer_id) if drag_request else service.clipboard_offer_for(peer_id, self.session_peer)
                    if service.paused or peer_id not in service.peers or current is not offer:
                        return
                self.wfile.write(data)
                remaining -= len(data)
                if digest:
                    digest.update(data)
                if drag_request and offer.expires - time.monotonic() < OFFER_TTL / 2:
                    with service.lock:
                        if service.drags.source_offer(offer_id, peer_id) is offer:
                            offer.expires = time.monotonic() + OFFER_TTL
            if digest:
                with service.lock:
                    current = service.drags.source_offer(offer_id, peer_id)
                    if current is not offer or stamp(os.fstat(handle.fileno())) != offer.stamps[file_id]:
                        return
                self.wfile.write(digest.digest())


class Service:
    def __init__(self, profile, name=None, poll_interval=1.5):
        self.profile = Path(profile)
        self.cache = Cache(self.profile)
        self.tls, self.fingerprint = identity(self.profile)
        self.config_path = self.profile / "settings.json"
        self.lock = threading.RLock()
        if self.config_path.exists():
            data = json.loads(self.config_path.read_text())
            self.device_id, self.name, self.peers = data["id"], data["name"], data["peers"]
            self.paused = data.get("paused", False)
            self.validated_settings()
        else:
            self.device_id = uuid.uuid4().hex
            self.name = (name or socket.gethostname().split(".")[0])[:80]
            self.peers = {}
            self.paused = False
        self.endpoint = None
        self.offer = None
        self.offer_peers = {}
        self.revision = 0
        self.receive_generation = 0
        self.events = queue.Queue()
        self.event_wakeup = None
        self.seen, self.online = {}, {}
        self.remote_paused, self.platforms = {}, {}
        self.drag_stream_peers = set()
        self.invite = None
        self.invite_expiry = 0
        self.build_cancel, self.receive_cancel = threading.Event(), threading.Event()
        self.closed = threading.Event()
        self.poll_wakeup = threading.Event()
        self.input_layout_path = self.profile / 'input-layout.json'
        self.send_budget = SendBudget()
        self.poll_interval = poll_interval
        self.poll_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="ib-poll")
        self.io_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="ib-peer")
        self.work_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="ib-file")
        self.server = None
        from .drag_transfer import DragTransfers
        self.drags = DragTransfers(self)
        self.save()

    def validated_settings(self):
        import re
        for ident, peer in self.peers.items():
            validate_device(peer)
            if ident != peer["id"]:
                raise TransferError("设备记录不一致")
            for key in ["incoming_token", "outgoing_token"]:
                if not re.fullmatch(r"[0-9a-f]{64}", str(peer.get(key, ""))):
                    raise TransferError("设备授权记录无效")

    def save(self):
        with self.lock:
            atomic_json(self.config_path, {"id": self.device_id, "name": self.name,
                        "peers": self.peers, "paused": self.paused})

    def emit(self, kind, **data):
        self.events.put({"kind": kind, **data})
        wakeup = self.event_wakeup
        if wakeup is not None:
            wakeup()

    def start(self, host="0.0.0.0", port=24820, advertise_host="127.0.0.1", polling=True):
        self.server = Server((host, port), self)
        address = "[" + advertise_host + "]" if ":" in advertise_host else advertise_host
        self.endpoint = "https://%s:%s" % (address, self.server.server_port)
        self.server_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.server_thread.start()
        if polling:
            self.poll_thread = threading.Thread(target=self.poll_loop, daemon=True)
            self.poll_thread.start()
        return self.endpoint

    def public_device(self):
        return {"id": self.device_id, "name": self.name,
                "fingerprint": self.fingerprint, "endpoint": self.endpoint}

    def offer_payload(self, offer):
        return {"device": self.public_device(), "offer": offer.manifest if offer else None,
                "platform": {"darwin": "macOS", "win32": "Windows", "linux": "Linux"}.get(sys.platform),
                "paused": self.paused, "drag_stream_digest": True}

    def clipboard_offer_for(self, ident, session):
        # Called under lock. Pairing creates a new peer object, even for the same ID.
        if (self.paused or self.peers.get(ident) is not session or
                self.offer_peers.get(ident) is not session):
            return None
        return self.offer

    def invalidate_session(self, ident):
        self.drags.revoke(ident)
        self.offer_peers.pop(ident, None)
        if ident in self.peers:
            self.receive_cancel.set()
            self.receive_generation += 1

    def create_invite(self):
        with self.lock:
            self.invite = secrets.token_hex(32)
            self.invite_expiry = time.monotonic() + 10 * 60
            return encode_invite({"device": self.public_device(), "secret": self.invite})

    def accept_pair(self, data):
        import re
        device = validate_device(data["device"])
        incoming = data["incoming_token"]
        baseline = data.get("baseline_offer")
        if baseline is not None and not ID.fullmatch(str(baseline)):
            raise TransferError("复制事件 ID 无效")
        if not isinstance(incoming, str) or not re.fullmatch(r"[0-9a-f]{64}", incoming) or device["id"] == self.device_id:
            raise TransferError("设备授权无效")
        with self.lock:
            if (self.invite is None or time.monotonic() > self.invite_expiry or
                    not hmac.compare_digest(str(data["secret"]), self.invite)):
                raise TransferError("配对邀请已失效")
            if device["id"] not in self.peers and len(self.peers) >= 8:
                raise TransferError("最多连接 8 台电脑")
            outgoing = secrets.token_hex(32)
            peer = {**device, "incoming_token": outgoing, "outgoing_token": incoming}
            self.invalidate_session(device["id"])
            self.peers[device["id"]] = peer
            self.invite = None
            self.seen[device["id"]] = baseline
            self.save()
        self.emit("peers")
        return {"device": self.public_device(), "incoming_token": outgoing,
                "baseline_offer": None}

    def pair(self, invite):
        import re
        data = decode_invite(invite)
        device = data["device"]
        if device["id"] == self.device_id:
            raise TransferError("请在另一台电脑上使用这个邀请")
        with self.lock:
            if device["id"] not in self.peers and len(self.peers) >= 8:
                raise TransferError("最多连接 8 台电脑")
        incoming = secrets.token_hex(32)
        reply = request_json(device, "/v1/pair", {"device": self.public_device(),
                             "secret": data["secret"], "incoming_token": incoming,
                             "baseline_offer": None})
        remote = validate_device(reply["device"])
        if (remote["id"] != device["id"] or remote["fingerprint"] != device["fingerprint"] or
                not re.fullmatch(r"[0-9a-f]{64}", str(reply.get("incoming_token", "")))):
            raise TransferError("配对响应身份不一致")
        baseline = reply.get("baseline_offer")
        if baseline is not None and not ID.fullmatch(str(baseline)):
            raise TransferError("复制事件 ID 无效")
        with self.lock:
            if device["id"] not in self.peers and len(self.peers) >= 8:
                raise TransferError("最多连接 8 台电脑")
            self.invalidate_session(device["id"])
            self.peers[device["id"]] = {**device, "incoming_token": incoming,
                                       "outgoing_token": reply["incoming_token"]}
            self.seen[device["id"]] = baseline
            self.save()
        self.emit("peers")
        return device["id"]

    def remove_peer(self, ident):
        with self.lock:
            self.invalidate_session(ident)
            self.peers.pop(ident, None)
            self.online.pop(ident, None)
            self.remote_paused.pop(ident, None)
            self.platforms.pop(ident, None)
            self.seen.pop(ident, None)
            self.drag_stream_peers.discard(ident)
            self.receive_cancel.set()
            self.revision += 1
            self.save()
        self.emit("peers")

    def accept_input_layout(self, sender, value):
        from .engine import validate_layout
        # Initial two-machine setup cannot authorize a third device transitively.
        if not isinstance(value, dict) or value.get('version') != 1:
            raise TransferError('布局无效')
        if set(value.get('positions', {})) != {self.device_id, sender}:
            raise TransferError('只能配置本次连接的两台电脑')
        with self.lock:
            if sender not in self.peers:
                raise TransferError('设备尚未配对')
            layout = validate_layout(value, self.device_id, self.peers)
            if self.input_layout_path.exists():
                saved = json.loads(self.input_layout_path.read_text())
                if (saved['version'] == 2 or saved['controller_id'] != layout['controller_id'] or
                        saved['positions'].keys() != layout['positions'].keys()):
                    raise TransferError('请在本机选择键鼠主控')
            atomic_json(self.input_layout_path, layout)
        self.emit('input-layout', layout=layout)

    def configure_input(self, value):
        from .engine import validate_layout
        with self.lock:
            layout = validate_layout(value, self.device_id, self.peers)
            if layout['version'] == 2:
                if layout['controller_id'] != self.device_id:
                    raise TransferError('请在主控电脑上编辑布局')
                atomic_json(self.input_layout_path, layout)
                self.emit('input-layout', layout=layout)
                return layout
            ids = [i for i in layout['positions'] if i != self.device_id]
            if len(ids) != 1:
                raise TransferError('当前请配置两台电脑')
            peer = dict(self.peers[ids[0]])
        request_json(peer, '/v2/input/layout', layout, token=peer['outgoing_token'], local_id=self.device_id)
        with self.lock:
            if peer['id'] not in self.peers:
                raise TransferError('设备配对已被移除')
            atomic_json(self.input_layout_path, layout)
        self.emit('input-layout', layout=layout)
        return layout

    def input_layout_for(self, recipient):
        from .engine import validate_layout
        with self.lock:
            if recipient not in self.peers or not self.input_layout_path.exists():
                raise TransferError('主控尚未把本机加入布局')
            layout = validate_layout(json.loads(self.input_layout_path.read_text()), self.device_id, self.peers)
            if layout['controller_id'] != self.device_id or recipient not in layout['positions']:
                raise TransferError('主控尚未把本机加入布局')
            return {**layout, 'version': 2}

    def follow_input_controller(self, controller, *, expected_layout=None):
        from .engine import validate_layout
        with self.lock:
            if controller not in self.peers:
                raise TransferError('请先与键鼠主控配对')
            peer = dict(self.peers[controller])
        value = request_json(peer, '/v3/input/layout', token=peer['outgoing_token'],
                             local_id=self.device_id, timeout=4)
        if value.get('version') != 2 or value.get('controller_id') != controller:
            raise TransferError('设备没有提供自己的主控布局')
        with self.lock:
            if self.peers.get(controller) != peer:
                raise TransferError('主控的配对发生了变化，请重试')
            layout = validate_layout(value, self.device_id, self.peers)
            saved = json.loads(self.input_layout_path.read_text()) if self.input_layout_path.exists() else None
            if expected_layout is not None and saved != expected_layout:
                raise TransferError('本机布局已更改')
            changed = saved != layout
            if changed:
                atomic_json(self.input_layout_path, layout)
        if changed:
            self.emit('input-layout', layout=layout)
        return layout

    def refresh_connections(self):
        with self.lock:
            self.poll_wakeup.set()

    def set_paused(self, paused):
        with self.lock:
            self.drags.revoke()
            self.paused = bool(paused)
            self.build_cancel.set()
            self.receive_cancel.set()
            self.offer = None
            self.offer_peers.clear()
            self.revision += 1
            self.save()
        self.emit("paused", paused=self.paused)

    def cancel_clipboard_transfer(self):
        # A completed worker may already have queued a ready event for the UI.
        with self.lock:
            self.build_cancel.set()
            self.receive_cancel.set()
            self.receive_generation += 1
            self.revision += 1
            self.offer = None
            self.offer_peers.clear()
            self.emit("cancelled", revision=self.revision, generation=self.receive_generation)

    def clipboard_changed(self, content=None):
        with self.lock:
            self.revision += 1
            revision = self.revision
            self.offer = None
            self.build_cancel.set()
            self.receive_cancel.set()
            self.build_cancel = cancel = threading.Event()
            # Freeze the audience before hashing, not when the worker finishes.
            self.offer_peers = dict(self.peers) if content and not self.paused else {}
            if not self.offer_peers:
                return None
        return self.work_pool.submit(self.prepare, content if isinstance(content, bytes) else list(content),
                                     revision, cancel)

    def prepare(self, content, revision, cancel):
        self.emit("preparing", revision=revision)
        try:
            offer = build_image_offer(content) if isinstance(content, bytes) else build_offer(content, cancel)
            if len(json.dumps(self.offer_payload(offer)).encode()) > MAX_JSON:
                raise TransferError("文件清单过大，请分批发送")
            with self.lock:
                if revision != self.revision or self.paused or cancel.is_set() or not self.offer_peers:
                    return
                self.offer = offer
            self.emit("offered", revision=revision, count=len(offer.manifest["roots"]), total=offer.manifest["total_bytes"])
        except Cancelled:
            pass
        except (TransferError, OSError) as error:
            if not cancel.is_set():
                self.emit("error", revision=revision, message=str(error))

    def poll_loop(self):
        pending, retry_at, failures = {}, {}, {}
        while not self.closed.is_set():
            self.poll_wakeup.wait(self.poll_interval)
            if self.closed.is_set():
                break
            with self.lock:
                refreshed = self.poll_wakeup.is_set()
                self.poll_wakeup.clear()
                peers = list(self.peers)
            if refreshed:
                retry_at.clear()
                failures.clear()
            now = time.monotonic()
            for ident in peers:
                future = pending.get(ident)
                if future is not None:
                    if not future.done():
                        continue
                    success = future.result()
                    failures[ident] = 0 if success else min(failures.get(ident, 0) + 1, 5)
                    retry_at[ident] = now + (0 if refreshed or success else 2 ** failures[ident])
                    pending.pop(ident)
                if now >= retry_at.get(ident, 0):
                    pending[ident] = self.poll_pool.submit(self.poll_peer, ident)

    def poll_peer(self, ident):
        with self.lock:
            if ident not in self.peers:
                return False
            peer = dict(self.peers[ident])
            revision, was_paused = self.revision, self.paused
        try:
            reply = request_json(peer, "/v1/offer", token=peer["outgoing_token"],
                                 local_id=self.device_id, timeout=4)
            device = validate_device(reply["device"])
            if device["id"] != ident or device["fingerprint"] != peer["fingerprint"]:
                raise TransferError("对端设备身份不一致")
            manifest = reply.get("offer")
            if manifest is not None:
                validate_manifest(manifest)
            with self.lock:
                if self.peers.get(ident) != peer:
                    return False
                previous = self.seen.get(ident, "first-poll")
                offer_id = manifest["id"] if manifest else None
                self.seen[ident] = offer_id
                paused = reply.get('paused') is True
                platform = reply.get('platform')
                if platform not in ('macOS', 'Windows', 'Linux'):
                    platform = ''
                changed = (not self.online.get(ident, False) or self.remote_paused.get(ident) != paused
                           or self.platforms.get(ident) != platform)
                self.remote_paused[ident] = paused
                self.platforms[ident] = platform
                self.online[ident] = True
                if reply.get('drag_stream_digest') is True:
                    self.drag_stream_peers.add(ident)
                else:
                    self.drag_stream_peers.discard(ident)
                # Consume stale offers without allowing a slow poll to replace a newer copy.
                if (manifest is not None and previous != offer_id and previous != "first-poll"
                        and revision == self.revision and not (was_paused or self.paused or paused)):
                    self.schedule_receive(ident, manifest)
            if changed:
                self.emit("peers")
            return True
        except (TransferError, OSError, HTTPException, ValueError, KeyError, TypeError):
            with self.lock:
                if self.peers.get(ident) != peer:
                    return False
                changed = self.online.get(ident) is not False
                self.online[ident] = False
                self.drag_stream_peers.discard(ident)
            if changed:
                self.emit("peers")
            return False

    def schedule_receive(self, ident, manifest):
        with self.lock:
            self.receive_cancel.set()
            self.receive_cancel = cancel = threading.Event()
            revision = self.revision
            self.receive_generation += 1
            generation = self.receive_generation
            peer = dict(self.peers[ident])
        return self.work_pool.submit(self.receive, peer, manifest, revision, cancel, generation)

    def receive(self, peer, manifest, revision, cancel, generation):
        self.emit("receiving", revision=revision, peer=peer["name"], total=manifest["total_bytes"], generation=generation)
        last_progress = [0.0]

        def progress(done, total):
            now = time.monotonic()
            if now - last_progress[0] > 0.15 or done == total:
                last_progress[0] = now
                self.emit("progress", revision=revision, done=done, total=total, generation=generation)

        @contextmanager
        def fetch(entry):
            check_cancel(cancel)
            connection = PinnedConnection(peer, timeout=30)
            try:
                connection.request("GET", "/v1/file/%s/%s" % (manifest["id"], entry["id"]),
                    headers={"Authorization": "Bearer " + peer["outgoing_token"],
                             "X-InputBridge-Device": self.device_id})
                response = connection.getresponse()
                if response.status != 200 or response.getheader("Content-Length") != str(entry["size"]):
                    raise TransferError("源文件已更改或设备拒绝传输，请重新复制")
                yield response
            finally:
                connection.close()
        try:
            paths = receive_offer(manifest, fetch, self.profile / "cache", cancel, progress)
            self.cache.record(paths)
            with self.lock:
                if (self.paused or revision != self.revision or self.peers.get(peer["id"]) != peer or
                        generation != self.receive_generation or cancel.is_set()):
                    return
            self.emit("ready", paths=[str(p) for p in paths], revision=revision,
                      generation=generation, peer=peer["name"], offer_id=manifest["id"],
                      image=manifest.get("clipboard_image", False))
        except Cancelled:
            self.emit("cancelled", generation=generation)
        except (TransferError, OSError, HTTPException, ValueError) as error:
            self.emit("error", revision=revision, message=str(error), generation=generation)

    def stop(self):
        with self.lock:
            self.drags.revoke()
        self.closed.set()
        self.poll_wakeup.set()
        self.build_cancel.set()
        self.receive_cancel.set()
        if self.server:
            self.server.shutdown()
            self.server.server_close()
        if hasattr(self, 'poll_thread'):
            self.poll_thread.join()
        self.poll_pool.shutdown(wait=True, cancel_futures=True)
        self.io_pool.shutdown(wait=True, cancel_futures=True)
        self.work_pool.shutdown(wait=True, cancel_futures=True)
        for handler in list(self.drags.log.handlers):
            handler.close()
            self.drags.log.removeHandler(handler)
