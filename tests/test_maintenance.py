import importlib.util
import os
from pathlib import Path
import sys
import shutil
import subprocess
import tempfile
import time
import unittest
from unittest.mock import MagicMock, patch
import uuid

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from inputbridge.cache import Cache, DAY
from inputbridge.engine import screen_name
from inputbridge.files import TransferError
from inputbridge.routes import neighbours, edge_target, route_event
from inputbridge.service import Service
from inputbridge.desktop import Window

spec = importlib.util.spec_from_file_location('mac_sign', Path(__file__).resolve().parents[1]/'packaging/mac_sign.py')
sign = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sign)


class SigningTests(unittest.TestCase):
    def test_explicit_identity_never_downgrades(self):
        digest = 'A'*40
        with patch.object(sign, 'output', return_value='0 valid identities found'):
            with self.assertRaises(ValueError):
                sign.select_identity(digest)
        with patch.object(sign, 'output', return_value=f'1) {digest} "Developer ID Application: Example (ABCDEFGHIJ)"'):
            self.assertEqual(sign.select_identity(digest.lower()), digest)
        with self.assertRaises(ValueError):
            sign.seal(Path('/unused'), previous=Path('/unused'))

    @unittest.skipUnless(sys.platform == 'darwin', 'system codesign')
    def test_codesign_uses_inline_requirements(self):
        with tempfile.TemporaryDirectory() as tmp:
            tool = Path(tmp)/'local-check'
            shutil.copyfile('/usr/bin/true', tool)
            subprocess.run(['codesign', '--force', '--sign', '-', '--identifier',
                            'org.inputbridge.check', str(tool)], check=True, stderr=subprocess.PIPE)
            sign.verify_requirement(tool, 'identifier "org.inputbridge.check"')
            with self.assertRaises(subprocess.CalledProcessError):
                sign.verify_requirement(tool, 'identifier "org.inputbridge.changed"')

    def test_missing_or_wrong_local_identity_is_never_accepted(self):
        fp = 'C' * 40
        with patch.object(sign, 'output', return_value=f'1) {fp} "Another Local Certificate"'):
            with self.assertRaises(ValueError):
                sign.select_local(fp)
        with patch.object(sign, 'output', return_value=f'1) {fp} "{sign.LOCAL_NAME}"'):
            with self.assertRaises(ValueError):
                sign.select_identity(fp)
        with self.assertRaises(ValueError):
            sign.seal(Path('/unused'), identity=fp, local=fp)
        with self.assertRaises(ValueError):
            sign.seal(Path('/unused'), local='')

    def test_local_upgrade_pins_identity_of_all_helpers(self):
        fp = 'A' * 40
        with patch.object(sign, 'verify_requirement') as verify, patch.object(
                sign, 'output', return_value='designated => previous rule'):
            sign.verify_upgrade('/old', '/new', local=fp)
            for relative in sign.PARTS:
                name = Path(relative).name or 'org.inputbridge.desktop'
                rule = f'identifier "{name}" and certificate leaf = H"{fp}"'
                verify.assert_any_call(Path('/old')/relative, rule)
                verify.assert_any_call(Path('/new')/relative, rule)
                verify.assert_any_call(Path('/new')/relative, 'previous rule')

    def test_team_change_rejected(self):
        with patch.object(sign, 'details', side_effect=[('desktop','A'), ('desktop','B')]):
            with self.assertRaises(ValueError):
                sign.verify_upgrade('/a','/b')


class CacheTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cache = Cache(Path(folder.name))

    def item(self, pending=False):
        folder = self.cache.root/uuid.uuid4().hex
        folder.mkdir(parents=True)
        path = folder/'文件'
        path.write_bytes(b'1234')
        self.cache.record([path], pending)
        return path

    def test_quota_age_and_clipboard(self):
        now = time.time()
        with patch('inputbridge.cache.time.time', side_effect=[now-3, now-2, now-1]):
            a, b, c = self.item(), self.item(), self.item()
        self.assertEqual(self.cache.collect(now=now, limit=0), 0)
        self.assertEqual(self.cache.collect([a], now+2*DAY, 8), 4)
        self.assertTrue(a.exists())
        self.assertFalse(b.exists())
        self.assertTrue(c.exists())
        self.assertEqual(self.cache.collect([c], now+9*DAY), 4)
        self.assertTrue(c.exists())

    def test_unresolved_receipt_survives_restart(self):
        path = self.item(True)
        cache = Cache(self.cache.root.parent)
        self.assertEqual(cache.collect(now=time.time()+9*DAY), 0)
        cache.release([path])
        self.assertEqual(cache.collect(now=time.time()+9*DAY), 4)

    def test_modified_unknown_incomplete_and_linked_files_survive(self):
        a, b = self.item(), self.item()
        a.write_bytes(b'4567')
        (b.parent/'added').touch()
        unknown = self.cache.root/uuid.uuid4().hex
        partial = self.cache.root/(uuid.uuid4().hex+'.part')
        for folder in (unknown,partial):
            folder.mkdir()
            (folder/'file').touch()
        if sys.platform != 'win32':
            c = self.item()
            c.unlink()
            c.symlink_to(a)
        self.assertEqual(self.cache.collect(now=time.time()+8*DAY), 0)
        self.assertTrue(all(p.exists() for p in (a,b,unknown,partial)))


class RouteTests(unittest.TestCase):
    def test_map_only_direct_paired_edges_and_no_ambiguous_fallback(self):
        layout = dict(positions=dict(a=[0,0],b=[-1,0],c=[1,0],d=[1,1],e=[0,-1],f=[0,1]))
        edges = neighbours(layout,'a',set('bcdef'))
        self.assertEqual(edges, dict(left='b',right='c',up='e',down='f'))
        self.assertIsNone(edge_target(edges, None))
        self.assertEqual(edge_target(edges, 'up'), 'e')
        self.assertEqual(neighbours(layout, 'b', set('cde')), {})

    def test_reject_unrelated_focus_or_wrong_target(self):
        layout = dict(controller_id='a',positions=dict(a=[0,0],b=[1,0],c=[2,0],d=[1,1]))
        for sender, target in [('c','c'),('a','d')]:
            with self.assertRaises(TransferError):
                route_event(layout,'b',set('acd'),sender,'route-cross',dict(target=target,id='1'),
                            dict(peer='c',controller='a'))


@unittest.skipUnless(sys.platform in ('darwin','linux'), 'Native direct save')
class ThreeNodeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def wait(self, predicate):
        end = time.monotonic()+8
        while time.monotonic()<end:
            self.app.processEvents()
            if predicate():
                return
            QTest.qWait(10)
        self.fail('Timed out awaiting drag event')

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(self.app.sendPostedEvents, None, QEvent.DeferredDelete)
        self.root = Path(tmp.name)
        self.nodes = [Service(self.root/name, name) for name in 'ABC']
        for node in self.nodes:
            node.start('127.0.0.1',0,'127.0.0.1',polling=False)
            self.addCleanup(node.stop)
        a,b,c = self.nodes
        b.pair(a.create_invite())
        c.pair(a.create_invite())
        c.pair(b.create_invite())
        self.windows = [Window(n,False) for n in self.nodes]
        for w in self.windows:
            self.addCleanup(w.deleteLater)
            w.engine.arm_file_drag = MagicMock()
            w.drag.native = MagicMock()
        self.host, self.middle, self.end = self.windows
        self.host.engine.input_peers = {b.device_id,c.device_id}
        self.path = self.root/'sample.txt'
        self.path.write_text('跨屏联调')
        self.ident = uuid.uuid4().hex

    def arrange(self, points):
        layout = dict(version=2,controller_id=self.nodes[0].device_id,
                      positions={n.device_id:point for n,point in zip(self.nodes,points)})
        for w in self.windows:
            w.engine.active_layout = w.service.drags.layout = layout
            w.drag.edges = neighbours(layout,w.service.device_id,w.service.peers)
        self.app.processEvents()

    def focus(self, source, target):
        self.host.drag.input_event(dict(event='focus',buttons=2, **{
            'from':screen_name(source.service.device_id),'to':screen_name(target.service.device_id)}))

    def start(self, source, side):
        source.drag.source(dict(drag=self.ident,side=side,paths=[str(self.path)]))
        self.wait(lambda:self.host.engine.arm_file_drag.called)

    def test_adjacent_clients_coordinated_by_host_without_host_receiving_file(self):
        self.arrange([[0,0],[1,0],[2,0]])
        self.focus(self.host,self.middle)
        self.start(self.middle,'right')
        self.focus(self.middle,self.end)
        self.wait(lambda:self.ident in self.end.drag.incoming and self.end.drag.incoming[self.ident]['future'].done())
        self.assertFalse(self.host.service.drags.incoming)
        self.assertFalse((self.host.service.profile/'cache').exists())
        self.host.drag.input_event(dict(event='button-up',button=1))
        self.wait(lambda:self.end.drag.native.released.called)
        target = self.root/'received.txt'
        with patch('inputbridge.drag_transfer.retire_move_sources') as retire:
            self.end.drag.write_direct(self.ident,str(target))
            self.end.drag.native_event(dict(event='dragEnded',drag=self.ident,result='dropped'))
            self.wait(lambda:self.end.drop_result_rows and self.end.drop_result_rows[0]['source']=='moved')
            retire.assert_called_once()
        self.assertEqual(target.read_bytes(),self.path.read_bytes())
        self.assertFalse(list(self.end.service.cache.index.glob('*.pending')))

    def test_wrong_edge_focus_cancels_without_handoff(self):
        self.arrange([[0,0],[-1,0],[1,0]])
        self.start(self.host,'left')
        self.focus(self.host,self.end)
        self.wait(lambda:self.ident not in self.middle.service.drags.incoming)
        self.assertFalse(self.host.service.drags.outgoing)
        self.assertFalse(self.end.service.drags.incoming)
        self.host.drag.native.swallow.assert_not_called()
        self.assertTrue(self.path.exists())

    def test_return_then_release_preserves_original(self):
        self.arrange([[0,0],[1,0],[2,0]])
        self.focus(self.host,self.middle)
        self.start(self.middle,'right')
        self.focus(self.middle,self.end)
        self.wait(lambda:self.ident in self.end.drag.incoming)
        self.focus(self.end,self.middle)
        self.host.drag.input_event(dict(event='button-up',button=1))
        self.wait(lambda:self.middle.drag.native.released.called)
        self.middle.drag.native.resume_local.assert_called_once()
        self.wait(lambda:self.ident not in self.end.drag.incoming)
        self.assertTrue(self.path.exists())

    def test_release_on_right_edge_does_not_target_left_peer(self):
        self.arrange([[0,0],[-1,0],[1,0]])
        self.start(self.host,'right')
        self.focus(self.host,self.end)
        self.wait(lambda:self.ident in self.end.drag.incoming)
        self.host.drag.input_event(dict(event='button-up',button=1))
        self.wait(lambda:self.end.drag.native.released.called)
        self.assertFalse(self.middle.service.drags.incoming)
        self.assertIsNone(self.host.drag.context)
        self.end.drag.cancel_drag(self.ident, notify=True)
        self.wait(lambda:not self.host.service.drags.outgoing)
        self.assertTrue(self.path.is_file())

    def test_direct_client_handoff_no_longer_bound_by_arm_timeout(self):
        self.arrange([[0,0],[-1,0],[1,0]])
        self.focus(self.host,self.middle)
        self.start(self.middle,'right')
        self.focus(self.middle,self.host)
        self.wait(lambda:self.middle.drag.native.swallow.called and self.ident in self.host.drag.incoming)
        self.assertIsNone(self.middle.drag.context)
        self.middle.drag.tick()
        self.assertTrue(self.middle.service.drags.outgoing[self.ident]['handed_off'])
        self.focus(self.host,self.middle)
        self.wait(lambda:self.middle.drag.native.resume_local.called)
        self.host.drag.input_event(dict(event='button-up',button=1))
        self.wait(lambda:self.middle.drag.native.released.called)
        self.assertTrue(self.path.is_file())

    def test_screen_mismatch_on_release_never_confirms_move(self):
        self.arrange([[0,0],[-1,0],[1,0]])
        self.start(self.host,'left')
        self.focus(self.host,self.middle)
        self.wait(lambda:self.ident in self.middle.drag.incoming)
        self.host.drag.input_event(dict(event='button-up', button=1, screen=screen_name(self.end.service.device_id)))
        self.wait(lambda:self.ident not in self.middle.drag.incoming)
        self.assertFalse(self.host.service.drags.outgoing)
        self.assertTrue(self.path.is_file())

    def test_revoking_controller_invalidates_client_transfer(self):
        self.arrange([[0,0],[1,0],[2,0]])
        self.focus(self.host,self.middle)
        self.start(self.middle,'right')
        self.middle.service.remove_peer(self.host.service.device_id)
        self.assertFalse(self.middle.service.drags.outgoing)
        self.assertTrue(self.path.is_file())
