import concurrent.futures
from pathlib import Path
import stat
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import uuid

from inputbridge.drag_transfer import commit_direct_items, commit_native_destination, retire_move_sources
from inputbridge.files import CHUNK, Cancelled, TransferError, build_offer
from inputbridge.security import request_json
from inputbridge.service import Service


class DragTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.a, self.b = Service(self.root/'a'), Service(self.root/'b')
        for s in [self.a, self.b]:
            s.start('127.0.0.1', 0, '127.0.0.1', polling=False)
        self.b.pair(self.a.create_invite())
        self.folder = self.root / '拖放 文件夹 📁'
        self.folder.mkdir()
        (self.folder/'空目录').mkdir()
        (self.folder/'data.bin').write_bytes(bytes(range(256))*8192)
        (self.folder/'空文件').touch()

    def tearDown(self):
        self.a.stop()
        self.b.stop()
        self.temp.cleanup()

    def offer(self):
        ident = uuid.uuid4().hex
        manifest = self.a.drags.prepare(self.b.device_id, [self.folder], ident)
        return ident, manifest

    def test_drag_uses_independent_tls_session_and_preserves_new_local_clipboard(self):
        ident, _ = self.offer()
        self.a.drags.send(self.b.device_id, 'begin', {'id': ident})
        future = self.b.work_pool.submit(self.b.drags.receive, ident)
        self.b.clipboard_changed(None)
        paths = future.result(timeout=10)
        self.assertEqual((paths[0]/'data.bin').read_bytes(), (self.folder/'data.bin').read_bytes())
        self.assertTrue((paths[0]/'空目录').is_dir())
        self.assertEqual((paths[0]/'空文件').read_bytes(), b'')
        self.assertIsNone(self.b.offer)

    def test_stream_digest_skips_preparing_hash_and_preserves_bytes(self):
        self.assertTrue(self.a.poll_peer(self.b.device_id))
        ident, manifest = self.offer()
        self.assertTrue(manifest['stream_digest'])
        self.assertTrue(all('sha256' not in item for item in manifest['entries']))
        paths = self.b.drags.receive(ident)
        self.assertEqual((paths[0] / 'data.bin').read_bytes(), (self.folder / 'data.bin').read_bytes())
        self.assertEqual((paths[0] / '空文件').stat().st_size, 0)

    def test_stream_digest_refuses_source_changed_while_streaming(self):
        self.assertTrue(self.a.poll_peer(self.b.device_id))
        ident, _ = self.offer()
        path = self.folder / 'data.bin'
        write = self.a.send_budget.wait

        def change(size, close):
            if path.stat().st_size > 1:
                path.write_bytes(b'x')
            return write(size, close)

        with patch.object(self.a.send_budget, 'wait', side_effect=change):
            with self.assertRaises(TransferError):
                self.b.drags.receive(ident)
        self.assertEqual(list((self.b.profile / 'cache').iterdir()), [])

    def test_third_paired_peer_cannot_download_or_start_someone_elses_drag(self):
        ident, manifest = self.offer()
        other = Service(self.root/'other')
        other.start('127.0.0.1', 0, '127.0.0.1', polling=False)
        try:
            other.pair(self.a.create_invite())
            peer = other.peers[self.a.device_id]
            item = next(e for e in manifest['entries'] if e['kind'] == 'file')
            with self.assertRaises(TransferError):
                request_json(peer, '/v2/drag/file/%s/%s' % (manifest['id'], item['id']),
                    token=peer['outgoing_token'], local_id=other.device_id)
            with self.assertRaises(TransferError):
                self.b.drags.accept(other.device_id, 'begin', {'id': ident})
        finally:
            other.stop()

    def test_drop_destination_is_exclusive_on_supported_platforms(self):
        ident, _ = self.offer()
        source = self.b.drags.receive(ident)[0]
        destination = self.root/'chosen by native target'
        if sys.platform not in ('darwin', 'linux'):
            with self.assertRaisesRegex(TransferError, '尚未实现'):
                commit_native_destination(source, destination, self.b.profile/'cache')
            self.assertFalse(destination.exists())
            self.assertEqual(list(self.root.glob('.inputbridge-*')), [])
            return
        commit_native_destination(source, destination, self.b.profile/'cache')
        self.assertEqual((destination/'data.bin').read_bytes(), (self.folder/'data.bin').read_bytes())
        (destination/'data.bin').write_bytes(b'keep this')
        with self.assertRaises(FileExistsError):
            commit_native_destination(source, destination, self.b.profile/'cache')
        self.assertEqual((destination/'data.bin').read_bytes(), b'keep this')
        self.assertEqual(list(self.root.glob('.inputbridge-*')), [])
        self.assertTrue(self.folder.exists())

    def test_native_destination_cannot_read_arbitrary_source_paths(self):
        with self.assertRaises(TransferError):
            commit_native_destination(self.folder, self.root/'out', self.b.profile/'cache')

    @unittest.skipUnless(sys.platform in ('darwin', 'linux'), 'POSIX executable permissions')
    def test_executable_survives_network_receive_and_native_drop(self):
        script = self.folder / 'script.sh'
        script.write_text('#!/bin/sh\nexit 0\n')
        script.chmod(0o755)
        ident, manifest = self.offer()
        source = self.b.drags.receive(ident)[0]
        destination = self.root / 'dropped folder'
        commit_native_destination(source, destination, self.b.profile/'cache')
        self.assertEqual((destination / script.name).read_bytes(), script.read_bytes())
        self.assertEqual(stat.S_IMODE((destination / script.name).stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE((destination / 'data.bin').stat().st_mode), 0o600)
        self.a.drags.handed_off(ident, self.b.device_id)
        with patch('inputbridge.drag_transfer.retire_move_sources') as retire:
            self.assertEqual(self.b.drags.confirm_move(self.a.device_id, ident, manifest['id']), 'moved')
            retire.assert_called_once()

    @unittest.skipUnless(sys.platform in ('darwin', 'linux'), 'native verified file install')
    def test_cancel_during_native_copy_leaves_no_target_or_staging(self):
        cache = self.b.profile / 'cache'
        cache.mkdir()
        source = cache / 'big file'
        source.write_bytes(b'x' * (2 * CHUNK))
        destination = self.root / 'chosen file'
        # Cancel between the first and second chunk, after staging starts.
        cancel = threading.Event()
        with patch.object(cancel, 'is_set', side_effect=[False, False, True]):
            with self.assertRaises(Cancelled):
                commit_native_destination(source, destination, cache, cancel)
        self.assertFalse(destination.exists())
        self.assertEqual(list(self.root.glob('.inputbridge-*')), [])
        self.assertTrue(source.exists())

    def test_pause_and_revoke_remove_drag_authorization(self):
        ident, manifest = self.offer()
        self.a.set_paused(True)
        self.assertIsNone(self.a.drags.source_offer(manifest['id'], self.b.device_id))
        self.b.remove_peer(self.a.device_id)
        self.assertNotIn(ident, self.b.drags.incoming)

    def test_protocol_diagnostics_identify_failed_stage_without_private_data(self):
        peer = self.a.peers[self.b.device_id]
        with self.assertRaisesRegex(TransferError, 'session-missing'):
            self.a.drags.send(self.b.device_id, 'begin', {'id': uuid.uuid4().hex})
        with self.assertRaisesRegex(TransferError, 'auth-invalid'):
            request_json(peer, '/v2/drag/offer', {'id': uuid.uuid4().hex},
                         token='0'*64, local_id=self.a.device_id)
        trace = (self.b.profile/'drag-diagnostics.jsonl').read_text()
        self.assertIn('session-missing', trace)
        self.assertIn('auth-invalid', trace)
        self.assertNotIn(peer['outgoing_token'], trace)
        self.assertNotIn(str(self.folder), trace)

    def test_receiver_finish_revokes_source_session_and_late_download(self):
        ident, manifest = self.offer()
        self.b.drags.send(self.a.device_id, 'finish', {'id': ident})
        self.assertNotIn(ident, self.a.drags.outgoing)
        self.assertIsNone(self.a.drags.source_offer(manifest['id'], self.b.device_id))

    def test_release_before_begin_is_retained_and_receiver_can_cancel(self):
        ident, _ = self.offer()
        self.a.drags.send(self.b.device_id, 'button-up', {'id': ident})
        self.a.drags.send(self.b.device_id, 'begin', {'id': ident})
        self.assertTrue(self.b.drags.incoming[ident]['released'])
        self.b.drags.send(self.a.device_id, 'cancel', {'id': ident})
        self.assertNotIn(ident, self.a.drags.outgoing)

    def test_late_download_cancel_cannot_swallow_release_after_return(self):
        ident, manifest = self.offer()
        self.b.drags.send(self.a.device_id, 'return', {'id': ident})
        self.b.drags.send(self.a.device_id, 'cancel', {'id': ident})
        self.assertTrue(self.a.drags.outgoing[ident]['returned'])
        self.assertIsNone(self.a.drags.source_offer(manifest['id'], self.b.device_id))
        self.b.drags.send(self.a.device_id, 'return-up', {'id': ident})
        self.assertNotIn(ident, self.a.drags.outgoing)
        self.assertTrue(self.folder.exists())

    def test_return_revokes_old_download_but_allows_a_new_handoff(self):
        ident, manifest = self.offer()
        with self.assertRaises(TransferError):
            self.b.drags.send(self.a.device_id, 'return-up', {'id': ident})
        self.b.drags.send(self.a.device_id, 'return', {'id': ident})
        self.assertIsNone(self.a.drags.source_offer(manifest['id'], self.b.device_id))
        with self.assertRaises(TransferError):
            self.b.drags.send(self.a.device_id, 'return', {'id': ident})
        new_id, new_manifest = self.offer()
        self.b.drags.send(self.a.device_id, 'return-up', {'id': ident})
        self.assertNotIn(ident, self.a.drags.outgoing)
        self.assertIn(new_id, self.a.drags.outgoing)
        self.assertIsNotNone(self.a.drags.source_offer(new_manifest['id'], self.b.device_id))

    def test_move_receipt_requires_the_exact_handoff_and_is_idempotent(self):
        ident, manifest = self.offer()
        receipt = {'id': ident, 'offer': manifest['id']}
        with self.assertRaisesRegex(TransferError, 'move-mismatch'):
            self.b.drags.send(self.a.device_id, 'commit-move', receipt)
        self.a.drags.handed_off(ident, self.b.device_id)
        with self.assertRaisesRegex(TransferError, 'move-mismatch'):
            self.b.drags.send(self.a.device_id, 'commit-move', {**receipt, 'offer': uuid.uuid4().hex})
        with patch('inputbridge.drag_transfer.retire_move_sources') as retire:
            self.assertEqual(self.b.drags.confirm_move(self.a.device_id, ident, receipt['offer']), 'moved')
            self.assertEqual(self.b.drags.confirm_move(self.a.device_id, ident, receipt['offer']), 'moved')
            retire.assert_called_once()

    @unittest.skipUnless(sys.platform in ('darwin', 'linux'), 'POSIX executable permissions')
    def test_old_receiver_retains_executable_source(self):
        (self.folder / 'data.bin').chmod(0o700)
        ident, manifest = self.offer()
        self.a.drags.handed_off(ident, self.b.device_id)
        receipt = {'id': ident, 'offer': manifest['id']}
        with patch('inputbridge.drag_transfer.retire_move_sources') as retire:
            self.assertEqual(self.b.drags.send(self.a.device_id, 'commit-move', receipt)['status'], 'retained')
            self.assertEqual(self.b.drags.confirm_move(self.a.device_id, ident, manifest['id']), 'retained')
            retire.assert_not_called()
        self.assertTrue(self.folder.exists())

    @unittest.skipUnless(sys.platform in ('darwin', 'linux'), 'native file commits')
    def test_direct_drop_tracks_conflict_and_keeps_other_writes(self):
        cache = self.b.profile / 'cache'
        target = self.root / 'target'
        cache.mkdir()
        target.mkdir()
        files = [cache / name for name in ('first', 'conflict', 'last')]
        for file in files:
            file.write_text(file.name)
        (target / 'conflict').write_text('keep')
        self.assertEqual(commit_direct_items(files, target/'first', cache, threading.Event()),
                         ['saved', 'failed', 'saved'])
        self.assertEqual([(target / file.name).read_text() for file in files], ['first', 'keep', 'last'])

    def test_item_receipt_is_idempotent_and_never_retires_failed_target(self):
        paths = [self.root / name for name in ('first', 'conflict', 'last')]
        for path in paths:
            path.touch()
        drag_id = uuid.uuid4().hex
        manifest = self.a.drags.prepare(self.b.device_id, paths, drag_id)
        self.a.drags.handed_off(drag_id, self.b.device_id)
        results = ['saved', 'failed', 'saved']

        def retire(offer):
            if offer.manifest['roots'] == ['last']:
                raise TransferError('simulate Trash failure')

        with patch('inputbridge.drag_transfer.retire_move_sources', side_effect=retire) as retire_mock:
            expected = ['moved', 'retained', 'retained']
            self.assertEqual(self.b.drags.confirm_items(self.a.device_id, drag_id, manifest['id'], results), expected)
            self.assertEqual(self.b.drags.confirm_items(self.a.device_id, drag_id, manifest['id'], results), expected)
            self.assertEqual([call.args[0].manifest['roots'] for call in retire_mock.call_args_list], [['first'], ['last']])
            with self.assertRaisesRegex(TransferError, 'receipt-mismatch'):
                self.b.drags.send(self.a.device_id, 'commit-items', {'id': drag_id, 'offer': manifest['id'],
                    'items': ['saved', 'saved', 'saved']})

    @unittest.skipUnless(sys.platform in ('darwin', 'linux'), 'native verified source retirement')
    def test_changed_source_and_failed_trash_leave_originals_in_place(self):
        with patch('PySide6.QtCore.QFile') as trash:
            offer = build_offer([self.folder])
            changed = self.folder / 'data.bin'
            changed.write_bytes(b'subsequent edit')
            with self.assertRaisesRegex(TransferError, '源文件发生变化'):
                retire_move_sources(offer)
            trash.assert_not_called()
            current = build_offer([self.folder])
            trash.return_value.moveToTrash.return_value = False
            with self.assertRaisesRegex(TransferError, '废纸篓'):
                retire_move_sources(current)
            self.assertEqual(changed.read_bytes(), b'subsequent edit')
            self.assertEqual(list(self.root.glob('.inputbridge-move-*')), [])

    def test_missing_child_retains_folder_even_when_directory_stamp_matches(self):
        offer = build_offer([self.folder])
        (self.folder / "空文件").unlink()
        # Simulate a filesystem whose directory metadata doesn't reflect the deletion.
        current = build_offer([self.folder])
        offer.tree[self.folder.name] = current.tree[self.folder.name]
        with patch("PySide6.QtCore.QFile") as trash:
            with self.assertRaisesRegex(TransferError, "源文件发生变化"):
                retire_move_sources(offer)
            trash.assert_not_called()
        self.assertTrue((self.folder / "data.bin").exists())

    def test_returned_handoff_cannot_be_used_to_move_source(self):
        ident, manifest = self.offer()
        self.a.drags.handed_off(ident, self.b.device_id)
        self.b.drags.send(self.a.device_id, 'return', {'id': ident})
        with self.assertRaisesRegex(TransferError, 'move-mismatch'):
            self.b.drags.send(self.a.device_id, 'commit-move', {'id': ident, 'offer': manifest['id']})
        self.assertTrue(self.folder.exists())

    def test_same_gesture_reuses_snapshot_with_new_transfer_identity(self):
        ident, manifest = self.offer()
        outgoing = self.a.drags.outgoing[ident]['offer']
        self.b.drags.send(self.a.device_id, 'return', {'id': ident})
        with patch('inputbridge.drag_transfer.build_offer') as rebuild:
            fresh = self.a.drags.prepare(self.b.device_id, [self.folder], uuid.uuid4().hex, previous=outgoing)
            rebuild.assert_not_called()
        self.assertNotEqual(fresh['id'], manifest['id'])
        self.assertEqual(fresh['entries'], manifest['entries'])
        self.assertIsNone(self.a.drags.source_offer(manifest['id'], self.b.device_id))
