import unittest
from unittest.mock import patch, call
import io
import os

from yaptex.renderers import MdRenderer
from yaptex.renderers.md.stages import MathStage, StyleStripStage, ImageStage, Stage, stages_run

from . import RESOURCE_DIR, YapTeXTestCase

class TestRenderers(YapTeXTestCase):
    def _run_stages_throwaway(self, stages, text):
        out = io.StringIO()
        stages_run(stages, io.StringIO(text), out)
        return out.getvalue()

    def test_md_stage_math(self):
        expected = [
            ('ax^2 + bx + c = 0',                             False),
            ('\nx = \\frac{-b \\pm \\sqrt{b^2 - 4ac}}{2a}\n', True),
            ('\\sum',                                         False),
            ('asd',                                           False),
            ('\nfake block\n',                                False),
            ('\\sum',                                         True),
            ('\n\\sum\n',                                     True),
        ]

        source = os.path.join(RESOURCE_DIR, "source/math.md")

        with patch.object(MathStage, "render_formula") as mck:
            stage = MathStage()
            with open(source, "r") as fin, io.StringIO() as fout:
                stages_run([stage], fin, fout)

            calls = [call(t, d) for t, d in expected]
            assert mck.call_args_list == calls

    def test_md_stage_style(self):
        text = "a\n<style>\nb\n</style>\nc\n"
        self.assertEqual(self._run_stages_throwaway([StyleStripStage()], text), "a\nc\n")

    class ImageRecorderStage(ImageStage):
        def __init__(self, mapping=None):
            self.mapping = mapping or {}
            self.calls = []

        def process_image(self, url, alt, id):
            self.calls.append((url, alt, id))
            return self.mapping.get(url, url)

    def test_md_stage_image_html(self):
        stage = TestRenderers.ImageRecorderStage({"a.png": "new.png"})
        out = stage.feed('<img src="a.png" alt="cat" id="x">\n')
        self.assertEqual(out, '<img src="new.png" alt="cat" id="x">\n')
        self.assertEqual(stage.calls, [("a.png", "cat", "x")])

    def test_md_stage_image_md(self):
        stage = TestRenderers.ImageRecorderStage()
        out = stage.feed("![cat](a.png)\n")
        self.assertEqual(out, "![cat](a.png)\n")
        self.assertEqual(stage.calls, [("a.png", "cat", None)])

    def test_md_stages_empty(self):
        self.assertEqual(self._run_stages_throwaway([], "text"), "text")

    def test_md_stages(self):
        self.assertEqual(self._run_stages_throwaway([Stage()], "text"), "text")