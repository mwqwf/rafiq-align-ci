"""شريطُ التقدّم ليس تحميلاً. التشغيل: python3 tools/ux_crawl/test_crawl_progress.py"""
import importlib.util
import os
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

_argv = sys.argv
sys.argv = ["crawl.py", tempfile.mkdtemp()]
_spec = importlib.util.spec_from_file_location("crawl", os.path.join(os.path.dirname(os.path.abspath(__file__)), "crawl.py"))
c = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(c)
sys.argv = _argv


def screen(bounds):
    return ET.fromstring(f'<hierarchy><node package="{c.PKG}" class="android.widget.ProgressBar" bounds="{bounds}"/></hierarchy>')


class ProgressTest(unittest.TestCase):
    def test_bar_is_not_loading(self):
        self.assertFalse(c.has_progress(screen("[40,775][1040,787]")))   # «السؤال ١ من ٥»

    def test_spinner_is_loading(self):
        self.assertTrue(c.has_progress(screen("[480,1100][600,1220]")))
        self.assertTrue(c.has_progress(screen("")))

    def test_text(self):
        self.assertTrue(c.loading_text(["الأذكار", "جارٍ التحميل…"]))
        self.assertFalse(c.loading_text(["اشتقاق آليّ من النصوص الرسمية للاستئناس — تدقيقه على كتب الفرش جارٍ."]))


if __name__ == "__main__":
    unittest.main()
