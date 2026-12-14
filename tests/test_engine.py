import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from PySide6.QtCore import QProcess, QSettings

from inputbridge.engine import InputEngine, core_environment, validate_layout, render_server_config, write_core_settings
from inputbridge.files import TransferError
from inputbridge.security import request_json
from inputbridge.service import Service


class CoreRuntimeTests(unittest.TestCase):
    def test_private_runtime_overrides_ui_plugin_paths_and_checks_files(self):
        with tempfile.TemporaryDirectory() as directory:
            core = Path(directory) / 'inputbridge-core'
            private = core.parent / 'qt'
            plugin = private / 'plugins/platforms/platform-plugin'
            plugin.parent.mkdir(parents=True)
            (private / 'inputbridge-engine-qt.json').write_text(
                json.dumps({'runtime_files': ['plugins/platforms/platform-plugin']})
            )
            with self.assertRaises(TransferError):
                core_environment(core)
            plugin.touch()
            with patch.dict(os.environ, {
                'QT_PLUGIN_PATH': '/ui/qt/plugins',
                'QT_QPA_PLATFORM_PLUGIN_PATH': '/ui/qt/plugins/platforms',
                'QT_STYLE_OVERRIDE': 'external',
            }):
                child = core_environment(core)
            self.assertEqual(child.value('QT_PLUGIN_PATH'), str(private / 'plugins'))
            self.assertEqual(child.value('QT_QPA_PLATFORM_PLUGIN_PATH'), str(plugin.parent))
            self.assertFalse(child.contains('QT_STYLE_OVERRIDE'))


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.a = Service(Path(self.temp.name) / 'a', name='Mac')
        self.b = Service(Path(self.temp.name) / 'b', name='Linux')
        for s in [self.a, self.b]:
            s.start('127.0.0.1', 0, '127.0.0.1', polling=False)
        self.b.pair(self.a.create_invite())
        self.layout = {'version': 1, 'controller_id': self.a.device_id,
                       'positions': {self.a.device_id: [0, 0], self.b.device_id: [1, 0]}}

    def tearDown(self):
        self.a.stop()
        self.b.stop()

    def test_own_tls_config_and_reciprocal_screen_links(self):
        server, pa = write_core_settings(self.a, self.layout)
        client, pb = write_core_settings(self.b, self.layout)
        self.assertEqual((server, client), ('server', 'client'))
        self.assertTrue(pa.is_relative_to(self.a.profile.resolve()))
        self.assertTrue(pb.is_relative_to(self.b.profile.resolve()))
        settings = QSettings(str(pb), QSettings.IniFormat)
        self.assertEqual(settings.value('client/remoteHost'), '127.0.0.1')
        self.assertTrue(settings.value('security/checkPeerFingerprints', type=bool))
        pins = (pb.parent / 'tls/trusted-servers').read_text()
        self.assertEqual(pins, 'v2:sha256:' + self.a.fingerprint + '\n')
        config = render_server_config(self.layout)
        self.assertIn('right = ib-' + self.b.device_id, config)
        self.assertIn('left = ib-' + self.a.device_id, config)

    def test_authenticated_layout_is_saved_on_both_without_launching_core(self):
        self.a.configure_input(self.layout)
        for s in [self.a, self.b]:
            self.assertEqual(json.loads((s.profile / 'input-layout.json').read_text()), self.layout)

    def test_legacy_push_cannot_change_existing_controller(self):
        self.a.configure_input(self.layout)
        other_controller = {**self.layout, 'controller_id': self.b.device_id}
        with self.assertRaises(TransferError):
            self.a.accept_input_layout(self.b.device_id, other_controller)
        self.assertEqual(json.loads(self.a.input_layout_path.read_text()), self.layout)

    def test_saving_layout_keeps_launched_layout_until_next_start(self):
        self.a.configure_input(self.layout)
        engine = InputEngine(self.a)
        process = Mock()
        process.state.return_value = QProcess.NotRunning
        engine.process = process
        path = self.a.profile / 'engine' / 'layout.conf'
        binary = self.a.profile / 'inputbridge-core'
        with patch('inputbridge.engine.find_core', return_value=binary), \
             patch('inputbridge.engine.subprocess.check_output', return_value='{"accessibilityGranted": true}'), \
             patch('inputbridge.engine.subprocess.run', return_value=Mock(returncode=1)):
            engine.start()
            original_config = path.read_text()
            changed = copy.deepcopy(self.layout)
            changed['positions'][self.b.device_id] = [-1, 0]
            self.a.configure_input(changed)
            self.assertEqual(engine.layout(), changed)
            self.assertEqual(engine.active_layout, self.layout)
            self.assertIn('重新启用', engine.layout_saved_status(changed))
            self.assertEqual(path.read_text(), original_config)
            engine.process_finished()
            engine.start()
            self.assertEqual(engine.active_layout, changed)
            self.assertNotEqual(path.read_text(), original_config)

    def test_layout_rejects_unknown_overlap_disconnected_and_config_injection(self):
        cases = []
        for point in [[0, 0], [4, 4], [True, 0], [1.5, 0]]:
            value = copy.deepcopy(self.layout)
            value['positions'][self.b.device_id] = point
            cases.append(value)
        for invalid_id in ['c' * 32, 'bad\nsection: options']:
            value = copy.deepcopy(self.layout)
            value['positions'][invalid_id] = value['positions'].pop(self.b.device_id)
            cases.append(value)
        for case in cases:
            with self.subTest(case=case), self.assertRaises(TransferError):
                validate_layout(case, self.a.device_id, self.a.peers)

    def test_peer_cannot_authorize_third_device_through_layout(self):
        value = copy.deepcopy(self.layout)
        value['positions']['c' * 32] = [0, 1]
        with self.assertRaises(TransferError):
            self.b.accept_input_layout(self.a.device_id, value)
        self.assertFalse((self.b.profile / 'input-layout.json').exists())

    def test_three_screens_follow_the_host_without_pairing_siblings(self):
        c = Service(Path(self.temp.name) / 'c', name='Windows')
        self.addCleanup(c.stop)
        c.start('127.0.0.1', 0, '127.0.0.1', polling=False)
        c.pair(self.a.create_invite())
        layout = {'version': 2, 'controller_id': self.a.device_id,
                  'positions': {self.a.device_id: [0, 0], self.b.device_id: [1, 0], c.device_id: [1, 1]}}
        self.assertNotIn(c.device_id, self.b.peers)
        self.assertNotIn(self.b.device_id, c.peers)
        self.a.configure_input(layout)
        self.assertFalse(self.b.input_layout_path.exists())
        for client in [self.b, c]:
            self.assertEqual(client.follow_input_controller(self.a.device_id), layout)
            mode, config = write_core_settings(client, layout)
            pins = config.parent / 'tls'
            self.assertEqual(mode, 'client')
            self.assertEqual((pins / 'trusted-clients').read_text(), '')
            self.assertEqual((pins / 'trusted-servers').read_text(), f'v2:sha256:{self.a.fingerprint}\n')
            engine = InputEngine(client)
            engine.revoke_removed_peers()
            self.assertEqual(engine.layout(), layout)
        mode, config = write_core_settings(self.a, layout)
        self.assertEqual(mode, 'server')
        client_pins = (config.parent / 'tls' / 'trusted-clients').read_text()
        self.assertEqual(set(client_pins.splitlines()),
                         {'v2:sha256:' + client.fingerprint for client in [self.b, c]})
        self.assertIn(f'down = ib-{c.device_id}', render_server_config(layout))
        self.assertEqual((config.parent / 'tls' / 'trusted-servers').read_text(), '')
        with self.assertRaises(TransferError):
            self.b.accept_input_layout(self.a.device_id, self.layout)
        with self.assertRaises(TransferError):
            c.follow_input_controller(self.b.device_id)

        # Removing B from the group does not unpair it or authorize a fresh pull.
        reduced = {'version': 2, 'controller_id': self.a.device_id,
                   'positions': {self.a.device_id: [0, 0], c.device_id: [0, 1]}}
        self.a.configure_input(reduced)
        engine = InputEngine(self.a)
        engine.active_layout = layout
        engine.stop = Mock()
        self.assertTrue(engine.apply_layout_revocation(reduced))
        engine.stop.assert_called_once()
        self.assertEqual((config.parent / 'tls' / 'trusted-clients').read_text(), '')
        with self.assertRaises(TransferError):
            self.b.follow_input_controller(self.a.device_id)
        self.assertEqual(json.loads(self.b.input_layout_path.read_text()), layout)
        self.assertEqual(c.follow_input_controller(self.a.device_id, expected_layout=layout), reduced)
        with self.assertRaises(TransferError):
            c.follow_input_controller(self.a.device_id, expected_layout=layout)
        with self.assertRaises(TransferError):
            request_json(self.a.public_device(), '/v3/input/layout', local_id=c.device_id)

        c.pair(self.b.create_invite())
        linux_controller = {**layout, 'controller_id': self.b.device_id}
        self.b.configure_input(linux_controller)
        self.assertEqual(self.a.follow_input_controller(self.b.device_id), linux_controller)
        self.assertEqual(c.follow_input_controller(self.b.device_id), linux_controller)
        self.assertEqual(write_core_settings(self.b, linux_controller)[0], 'server')
        self.assertEqual(write_core_settings(self.a, linux_controller)[0], 'client')

    def test_changing_active_controller_stops_core_and_clears_pins(self):
        engine = InputEngine(self.a)
        engine.active_layout = self.layout
        engine.stop = Mock()
        _, settings = write_core_settings(self.a, self.layout)
        changed_host = {**self.layout, 'controller_id': self.b.device_id}
        self.assertTrue(engine.apply_layout_revocation(changed_host))
        engine.stop.assert_called_once()
        self.assertEqual((settings.parent / 'tls' / 'trusted-clients').read_text(), '')

    def test_reconnect_respects_disabled_input_and_can_resume_an_enabled_core(self):
        engine = InputEngine(self.a)
        engine.process = Mock()
        engine.process.state.return_value = QProcess.NotRunning
        engine.start_async = Mock()
        engine.reconnect()
        engine.start_async.assert_not_called()
        engine.enabled_path.write_text('{"enabled": true}')
        engine.reconnect()
        engine.start_async.assert_called_once()
        engine.reconnecting = True
        engine.reconnect()
        engine.start_async.assert_called_once()

    def test_preflight_is_discarded_when_input_is_disabled(self):
        self.a.configure_input(self.layout)
        engine = InputEngine(self.a)
        engine.launch = Mock()
        with patch.object(engine, 'preflight', return_value=('unused-binary', 'unused-environment')):
            engine.start_async()
            future = engine.start_request[0]
            self.assertFalse(engine.enabled())
            engine.stop_async()
            future.result(timeout=2)
            engine.finish_start(future)
        self.assertFalse(engine.enabled())
        engine.launch.assert_not_called()

    def test_core_connection_reports_are_limited_to_the_active_layout(self):
        engine = InputEngine(self.a)
        engine.active_layout = self.layout
        engine.update_link_state({'event': 'input-state', 'state': 'Listening'})
        engine.update_link_state({'event': 'input-peer', 'screen': 'ib-' + 'c' * 32, 'connected': True})
        self.assertEqual(engine.input_peers, set())
        self.assertEqual(engine.link_state, 'Listening')
        screen = 'ib-' + self.b.device_id
        engine.update_link_state({'event': 'input-peer', 'screen': screen, 'connected': True})
        self.assertEqual(engine.input_peers, {self.b.device_id})
        engine.update_link_state({'event': 'input-peer', 'screen': screen, 'connected': False})
        self.assertEqual(engine.input_peers, set())
