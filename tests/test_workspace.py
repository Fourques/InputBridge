import os
from pathlib import Path
import tempfile
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from inputbridge.desktop import STYLE, Window
from inputbridge.service import Service


class WorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(STYLE)

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.service = Service(Path(directory.name), 'Local')
        self.addCleanup(self.service.stop)
        self.left, self.right = 'b' * 32, 'c' * 32
        for ident, name in [(self.left, 'Left'), (self.right, 'Right')]:
            self.service.peers[ident] = {'name': name, 'id': ident}
        self.local = self.service.device_id
        self.positions = {self.local: [0, 0], self.left: [-1, 0], self.right: [1, 0]}
        self.service.configure_input(
            {'version': 2, 'controller_id': self.local, 'positions': self.positions})
        self.window = Window(self.service, clipboard_enabled=False)
        self.addCleanup(self.window.deleteLater)
        self.window.show()
        self.app.processEvents()
        self.workspace = self.window.workspace
        self.map = self.workspace.canvas

    def test_cancel_supersedes_pending_progress_and_ready_events(self):
        revision = self.service.revision
        generation = self.service.receive_generation
        self.window.apply_event(dict(kind="preparing", revision=revision))
        self.window.cancel_transfer()
        self.window.drain_events()
        self.assertTrue(self.window.cancel.isHidden())
        title = self.window.transfer_title.text()
        self.window.apply_event(dict(kind="preparing", revision=revision))
        self.window.apply_event(dict(kind="ready", revision=revision, generation=generation,
                                     paths=["stale.txt"]))
        self.assertEqual(title, self.window.transfer_title.text())
        self.assertTrue(self.window.cancel.isHidden())

    def test_mouse_keyboard_and_cancel_share_one_draft(self):
        self.workspace.toggle_arrangement()
        tile = self.map.tiles[self.right]
        QTest.keyClick(tile, Qt.Key_Left)
        self.assertEqual(self.workspace.draft[self.local], [1, 0])
        self.workspace.nudge(1, 0)
        self.assertEqual(self.workspace.draft[self.right], [1, 0])

        center = tile.rect().center()
        destination = center + QPoint(-self.map.cell[0], self.map.cell[1])
        QTest.mousePress(tile, Qt.LeftButton, pos=center)
        QTest.mouseMove(tile, destination)
        self.assertEqual(self.map.destination, (0, 1))
        self.service.online[self.left] = True
        self.workspace.refresh()
        self.assertEqual(self.map.destination, (0, 1))
        QTest.mouseRelease(tile, Qt.LeftButton, pos=destination)
        self.assertEqual(self.workspace.draft[self.right], [0, 1])
        self.assertTrue(self.workspace.commit.isEnabled())

        self.workspace.toggle_arrangement()
        self.assertIsNone(self.workspace.draft)
        self.assertFalse(self.workspace.hint.isVisible())
        self.assertEqual(self.window.engine.layout()['positions'], self.positions)

    def test_invalid_layout_and_live_file_drag_cannot_change_input(self):
        self.workspace.toggle_arrangement()
        self.assertFalse(self.workspace.commit.isEnabled())
        self.workspace.move_screen(self.right, 1, 1)
        self.assertFalse(self.workspace.commit.isEnabled())
        self.workspace.move_screen(self.right, 0, 1)
        self.assertTrue(self.workspace.commit.isEnabled())
        self.window.drag.context = {'id': 'a' * 32}
        self.workspace.save_draft()
        self.window.drag.context = None
        self.assertIsNone(self.workspace.future)
        self.assertEqual(self.window.engine.layout()['positions'], self.positions)

    def test_canvas_does_not_overlap_primary_control_after_devices_change(self):
        self.window.resize(self.window.minimumWidth(), self.window.minimumSizeHint().height())
        QTest.qWait(30)
        self.assertTrue(self.workspace.scroll.isHidden())
        self.workspace.select(self.right)
        QTest.qWait(30)
        def span(widget):
            return (widget.mapTo(self.window, QPoint()).y(),
                    widget.mapTo(self.window, widget.rect().bottomLeft()).y())
        self.assertLess(span(self.map)[1], span(self.workspace.scroll)[0])
        self.assertLess(span(self.workspace.scroll)[1], span(self.workspace.power)[0])

    def test_device_list_and_canvas_share_selection_and_keep_full_device_name(self):
        name = '很长的远程设备名称' * 8
        self.window.resize(self.window.minimumWidth(), self.window.height())
        QTest.qWait(20)
        self.service.peers[self.right]['name'] = name
        self.workspace.refresh()
        row = self.workspace.rows[self.right]
        # A collapsed row still has Qt's default geometry. Select its screen
        # before measuring the caption with the desktop's actual font metrics.
        self.map.tiles[self.right].click()
        self.app.processEvents()
        self.assertTrue(row.name.isVisible())
        self.assertEqual(row.name.accessibleName(), name)
        self.assertEqual(row.name.toolTip(), name)
        self.assertTrue(row.name.text())
        self.assertNotEqual(row.name.text(), name)
        self.assertLessEqual(row.name.fontMetrics().horizontalAdvance(row.name.text()), row.name.width())
        self.assertTrue(row.property('selected'))
        self.assertTrue(self.map.tiles[self.right].isChecked())
        row.name.click()
        self.assertFalse(self.map.tiles[self.right].isChecked())
        self.map.tiles[self.right].click()
        self.map.tiles[self.local].click()
        self.assertFalse(row.property('selected'))
        self.assertTrue(self.map.tiles[self.local].isChecked())
        self.assertNotIn(self.local, self.workspace.rows)

    def test_empty_state_shows_one_pairing_action(self):
        self.service.peers.clear()
        self.workspace.refresh()
        self.assertTrue(self.workspace.add_first.isVisible())
        self.assertFalse(self.workspace.devices_header.isVisible())
        self.assertFalse(self.workspace.arrange.isVisible())
        self.assertFalse(self.workspace.power.isVisible())
        self.assertFalse(self.window.reconnect_button.isVisible())
        self.assertFalse(self.window.file_controls.isVisible())

    def test_eight_tiles_fit_both_axes_and_keep_identity(self):
        for i in range(5):
            ident = str(i) * 32
            self.service.peers[ident] = dict(id=ident, name='Device ' + str(i))
        for vertical in (False, True):
            points = {ident: ([0, n-4] if vertical else [n-4, 0])
                      for n, ident in enumerate([self.local, *self.service.peers])}
            self.service.configure_input(dict(version=2, controller_id=self.local, positions=points))
            self.workspace.refresh()
            QTest.qWait(30)
            self.assertEqual(len(self.map.tiles), 8)
            for tile in self.map.tiles.values():
                self.assertTrue(self.map.rect().contains(tile.geometry()))
                self.assertTrue(tile.accessibleName())
            self.assertFalse(self.map.grab().isNull())

    def test_valid_targets_and_click_placement(self):
        self.workspace.select(self.right)
        self.workspace.toggle_arrangement()
        QTest.qWait(30)
        self.assertNotIn((1, 1), self.map.targets)
        self.assertIn((0, 1), self.map.targets)
        QTest.mouseClick(self.map, Qt.LeftButton, pos=self.map.tile_rect(0, 1).center())
        self.assertEqual(self.workspace.draft[self.right], [0, 1])
        self.assertEqual(self.window.engine.layout()['positions'], self.positions)

    def test_late_drop_receipt_does_not_replace_next_copy(self):
        row = dict(name='文稿.pdf', destination='saved', source='unknown')
        self.window.show_drop_result('first', [row])
        self.window.apply_event(dict(kind='receiving', peer='Right'))
        self.window.show_drop_result('first', [dict(row, source='moved')], update=True)
        self.assertEqual(self.window.transfer_title.text(), '正在接收')
        self.assertTrue(self.window.drop_details.isHidden())
        self.assertTrue(self.window.history.isVisible())
        self.assertEqual(self.window.drop_result_rows[0]['source'], 'moved')

    def test_paused_peer_does_not_imply_lost_input(self):
        self.service.online[self.left] = True
        self.service.remote_paused[self.left] = True
        self.window.engine.active_layout = self.window.engine.layout()
        self.window.engine.input_peers.add(self.left)
        self.workspace.refresh()
        self.assertEqual(self.workspace.rows[self.left].status.text(), '键鼠已连接 · 对端已暂停')
        self.assertEqual(self.map.tiles[self.left].role, '对端已暂停')
        self.window.drag.context = dict(id='test')
        self.window.enabled.click()
        self.assertFalse(self.service.paused)
        self.assertTrue(self.window.enabled.isChecked())
        self.window.drag.context = None
