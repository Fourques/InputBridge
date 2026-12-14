import ast
import os
from pathlib import Path
import tempfile
import unittest

os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QApplication
from inputbridge.i18n import configure, EN, tr
from inputbridge.desktop import Window, PairDialog
from inputbridge.service import Service


class LanguageTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(configure, 'zh')

    def test_locale_and_fallback(self):
        for value in ('zh_CN','zh-Hant','zh_SG'):
            self.assertEqual(configure(system=value),'zh')
        for value in ('en_US','de_DE','C'):
            self.assertEqual(configure(system=value),'en')
        self.assertEqual(tr('配对邀请已失效'),'Invite expired')
        self.assertEqual(tr('拖放请求失败 [x]'),'Drop failed [x]')
        self.assertEqual(tr('sample 文件.png'),'sample 文件.png')
        self.assertEqual(configure('zh','en_US'),'zh')
        self.assertEqual(tr('正在接收'),'正在接收')

    def test_translation_catalog(self):
        for key,value in EN.items():
            self.assertTrue(value.strip(),key)
            for slot in ('{}','%s'):
                self.assertEqual(key.count(slot),value.count(slot),key)
        for name in ('desktop','input_settings','layout_canvas','drag_bridge','engine','drag_native','__main__'):
            src = (Path(__file__).resolve().parents[1]/'inputbridge'/(name+'.py')).read_text(encoding='utf-8')
            for node in ast.walk(ast.parse(src)):
                if isinstance(node,ast.Call) and getattr(node.func,'id',None)=='tr' and isinstance(node.args[0],ast.Constant):
                    self.assertIn(node.args[0].value,EN)

    def test_english_window_keeps_names_and_localizes_receipts(self):
        app = QApplication.instance() or QApplication([])
        configure('en')
        with tempfile.TemporaryDirectory() as tmp:
            service = Service(Path(tmp),'家里的电脑')
            window = Window(service,clipboard_enabled=False)
            try:
                window.show()
                app.processEvents()
                self.assertEqual(window.add_button.accessibleName(),'Add device')
                self.assertEqual(window.input_switch.accessibleName(),'Input sharing')
                self.assertEqual(window.history.text(),'Last drop')
                dialog = PairDialog(window)
                self.assertEqual(dialog.copy.text(),'Copy invite')
                self.assertEqual(dialog.connect_button.text(),'Connect')
                self.assertEqual(service.name,'家里的电脑')
                window.show_drop_result('demo',[{'destination':'saved','source':'moved','name':'文件.txt'},
                                                {'destination':'failed','source':'retained','name':'图片.png'}])
                self.assertIn('Saved 1/2',window.transfer_title.text())
                self.assertIn('Originals kept',window.transfer_title.text())
                dialog.deleteLater()
            finally:
                window.deleteLater()
                service.stop()
