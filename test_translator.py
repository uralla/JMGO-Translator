"""Regression checks; run with .venv-modern/bin/python -m unittest -v."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import dictionary
from overlay import render

class DictionaryTests(unittest.TestCase):
    def test_short_values(self):
        for source,target in {"低":"Низ.","中":"Сред.","高":"Выс.","关闭":"Выкл.","开启":"Вкл."}.items():
            self.assertEqual(dictionary.ui_translate(source,"ru")[0],target)

    def test_real_ocr_output(self):
        for text, expected in {
            "平滑渐变｜":"Сглаж. градиентов",
            "♥低":"Низ.",
            "关闭":"Выкл.",
            "OK 键确认｜长按 目键撤销操作｜② 键返回":"OK: выбор · Меню (удерж.): отмена · Назад",
        }.items():
            self.assertEqual(dictionary.ui_translate(text,"ru")[0],expected)
        self.assertEqual(dictionary.display_label("♥低","Низ."),"✓ Низ.")
        self.assertEqual(dictionary.display_label("中","Сред."),"Сред.")
        self.assertTrue(dictionary.automatic_candidate("平滑渐变｜",.3))
        self.assertFalse(dictionary.automatic_candidate("♥低",.3))
        self.assertFalse(dictionary.automatic_candidate("Default Profile",.5))
        self.assertTrue(dictionary.details("平滑渐变｜","ru")["help"])

    def test_alias_and_reference(self):
        self.assertEqual(dictionary.ui_translate("运动补偿","ru")[0],"MEMC")
        self.assertEqual(dictionary.ui_translate("ＭＥＭＣ","ru")[0],"MEMC")
        self.assertEqual(dictionary.ui_translate("自动棉校","ru")[0],"Авт. трапеция")
        for lang in ("ru","en"):
            info=dictionary.details("运动补偿",lang)
            self.assertTrue(info["help"])
            self.assertTrue(info["tip"])
            self.assertNotEqual(info["short"],info["full"])

    def test_user_override(self):
        old=dict(dictionary.USER)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                with patch.object(dictionary,"USER_PATH",Path(tmp)/"dictionary.user.json"):
                    dictionary.save_user("运动补偿","ru","Тест","Полный тест","Описание","Совет")
                    self.assertEqual(dictionary.ui_translate("运动补偿","ru")[0],"Тест")
                    self.assertEqual(dictionary.details("MEMC","ru")["help"],"Описание")
                    self.assertTrue(dictionary.USER_PATH.is_file())
        finally:
            dictionary.USER.clear()
            dictionary.USER.update(old)

class OverlayTests(unittest.TestCase):
    def test_short_label_hit(self):
        frame=Image.new("RGB",(1920,1080),(32,34,40))
        rows=[{"x":.15,"y":.3,"w":.02,"h":.04,"text":"低"},
              {"x":.30,"y":.3,"w":.02,"h":.04,"text":"中"},
              {"x":.45,"y":.3,"w":.02,"h":.04,"text":"高"}]
        items=[(r,dictionary.ui_translate(r["text"],"ru")[0],r["text"]) for r in rows]
        result,hits=render(frame,items,rows)
        self.assertEqual(result.size,frame.size)
        self.assertEqual({source for _,source,_ in hits},{"低","中","高"})

if __name__=="__main__":
    unittest.main()
