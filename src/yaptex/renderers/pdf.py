"""renderer for pdf"""

import os
import platform
import io
import html
import base64
from contextlib import contextmanager

from xhtml2pdf import pisa
from xhtml2pdf.tags import pisaTagPDFTOC
import ziamath

from ..errors import RenderingError
from ..log import log_debug
from . import Renderer, RendererConfig, _WritingParser
from .html import HtmlRenderer, HTML_ENCODING
from ..structures import Metadata

# TODO: converting parser, name is treated as id attribute

# ! monkey patch !
# TODO: add patch for macos
if platform.system() == "Windows":
    print("monkey patching")
    from xhtml2pdf.files import pisaFileObject
    pisaFileObject.getNamedFile = lambda self: self.uri

@contextmanager
def disable_ziamath_svg2():
    prev = ziamath.config.svg2
    ziamath.config.svg2 = False
    try:
        yield
    finally:
        ziamath.config.svg2 = prev

class _AncorAddingParser(_WritingParser):
    def handle_starttag(self, tag, attrs):
        if "id" in (dattrs := dict(attrs)):
            self.write(f"<a name=\"{html.escape(dattrs["id"], quote=True)}\"></a>\n")
        super().handle_starttag(tag, attrs)

    def handle_data(self, data):
        data = data.replace("↩︎", "<-") # footnotes are cooked
        super().handle_data(data)

class _MathRenderParser(_WritingParser):
    def __init__(self, output):
        super().__init__(output, convert_charrefs=False)
        self.depth = 0
        self.buffer = []
        self.math_blocks = []

    def handle_starttag(self, tag, attrs):
        if tag == "math":
            self.depth += 1
        
        if self.depth > 0:
            attr_str = "".join(f" {k}=\"{html.escape(v, quote=True)}\"" for k, v in attrs)
            self.buffer.append(f"<{tag}{attr_str}>")
        else:
            super().handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if self.depth > 0:
            self.buffer.append(f"</{tag}>")
            if tag == "math":
                self.depth -= 1
                if self.depth == 0:

                    with disable_ziamath_svg2():
                        svg_data = ziamath.Math("".join(self.buffer), size=16).svg()
                    
                    data = base64.b64encode(svg_data.encode("utf-8")).decode("ascii")
                    self.write(f"<img src=\"data:image/svg+xml;base64,{data}\">")
                    self.buffer = []
        else:
            super().handle_endtag(tag)

    def handle_startendtag(self, tag, attrs):
        if self.depth > 0:
            attr_str = "".join(f" {k}=\"{html.escape(v, quote=True)}\"" for k, v in attrs)
            self.buffer.append(f"<{tag}{attr_str}/>")
        else:
            super().handle_startendtag(tag, attrs)
        

    def handle_data(self, data):
        if self.depth > 0:
            self.buffer.append(html.escape(data))
        else:
            super().handle_data(data)

    def handle_entityref(self, name):
        if self.depth > 0:
            self.buffer.append(f"&{name};")
        else:
            super().handle_entityref(name)

    def handle_charref(self, name):
        if self.depth > 0:
            self.buffer.append(f"&#{name};")
        else:
            super().handle_charref(name)

class PdfRenderer(Renderer):
    """renderer for pdf"""

    @staticmethod
    def parse_config(data) -> RendererConfig:
        return RendererConfig()

    identifier = "pdf"
    depends_on = HtmlRenderer

    # this needs preparation
    def render(self, filepath: str, output_dir: str, config: RendererConfig, metadata: Metadata):
        pdf_filepath = os.path.join(output_dir, "index.pdf")
        with open(pdf_filepath, mode="wb") as pdf_file, open(filepath, mode="r", encoding=HTML_ENCODING) as html_file:
            filedir = os.path.dirname(filepath)

            def link_callback(uri, basepath):
                if uri.startswith("data:"):
                    return uri

                assert not os.path.isabs(uri)

                def dir_of_file(path):
                    # macos platform fuckery
                    if os.path.isdir(path):
                        return path
                    return os.path.dirname(path)
                
                if os.path.isabs(basepath):
                    result = os.path.join(dir_of_file(basepath), uri)
                else:
                    result = os.path.join(dir_of_file(os.path.join(filedir, basepath)), uri)
                                
                self.log_debug(f"resolve (basepath: '{os.path.relpath(basepath)}'):\n   '{uri}'\n    ↓\n   '{os.path.relpath(result)}'")
                return result

            with io.StringIO() as buffer:
                # TODO: stupid, not streaming
                ancor = _AncorAddingParser(buffer)
                math = _MathRenderParser(ancor)
                for line in html_file:
                    math.feed(line)
                # finally use the buffer
                buffer.seek(0)
                pisa_status = pisa.CreatePDF(buffer.read(), path=filepath, dest=pdf_file, link_callback=link_callback, encoding=HTML_ENCODING)

        if pisa_status.err:
            raise RenderingError("pisa error")

        return pdf_filepath
