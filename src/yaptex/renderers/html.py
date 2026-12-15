"""renderer for html"""

import os
import shutil
import re
from dataclasses import dataclass
import html
import base64

import pygments
from pygments.lexers import get_lexer_by_name, get_lexer_for_filename
from pygments.formatters import HtmlFormatter
from markdown_it import MarkdownIt
from mdit_py_plugins.footnote import footnote_plugin
from mdit_py_plugins.dollarmath import dollarmath_plugin
import latex2mathml.converter
import mermaidx

from . import Renderer, RendererConfig
from .. import PATH_DIR_RESOURCE
from .. import fonts
from ..utils import is_file_of_dir
from ..structures import Metadata

HTML_ENCODING = "utf8"

# TODO: blockquote [!TYPE]

def _to_mathml(latex: str, block: bool) -> str:
    mathml = latex2mathml.converter.convert(latex)
    if block:
        mathml = mathml.replace('display="inline"', 'display="block"', 1) # slop
    return mathml

@dataclass
class HtmlRendererConfig(RendererConfig):
    code_style: str = None
    font_family: str = None
    font_family_mono: str = None

class HtmlRenderer(Renderer):
    """renderer for html"""

    identifier = "html"

    @staticmethod
    def parse_config(data) -> RendererConfig:
        config = HtmlRendererConfig()
        config.code_style = data.get("code_style")
        config.font_family = data.get("font_family")
        config.font_family_mono = data.get("font_family_mono")
        return config

    # html does not need post processing
    def render(self, file: str, output_dir: str, config: RendererConfig, metadata: Metadata):
        assert os.path.isfile(file)

        styleshim = None
        def highlight(content, lang, attrs) -> str:
            # TODO: raw attributes
            if not lang:
                self.log_debug("empty lang")
                return None

            nonlocal styleshim

            try:
                lexer = get_lexer_by_name(lang)
            except pygments.util.ClassNotFound:
                try:
                    lexer = get_lexer_for_filename(f"*.{lang}")
                except pygments.util.ClassNotFound:
                    self.log_warning(f"lexer for '{lang}' not found")
                    return None
            # https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html
            #["default", "bw", "sas", "staroffice", "xcode", "monokai", "lightbulb", "github-dark", "rrt"]

            formatter_style = config.code_style or "default"
            formatter = HtmlFormatter(style=formatter_style)
            if not styleshim:
                styleshim = formatter.get_style_defs(".highlight")

            return pygments.highlight(content, lexer, formatter).strip()

        md = MarkdownIt("commonmark", {"linkify": True})

        md.enable(["linkify", "table"])
        md.options.highlight = highlight

        # plugins
        md.use(footnote_plugin)
        md.use(dollarmath_plugin)

        # TODO: math classes
        
        def render_math_inline(thiz, tokens, idx, options, env):
            token = tokens[idx]
            try:
                return _to_mathml(token.content, block=False)
            except Exception as e:
                self.log_error(f"{type(e).__name__}: {str(e)}")
                return f'<code class="math-error">{html.escape(token.content)}</code>'
    
    
        def render_math_block(thiz, tokens, idx, options, env):
            token = tokens[idx]
            try:
                return f'<div class="math-block">{_to_mathml(token.content, block=True)}</div>\n'
            except Exception as e:
                self.log_error(f"{type(e).__name__}: {str(e)}")
                return f'<pre class="math-error"><code>{html.escape(token.content)}</code></pre>\n'

        default_fence = md.renderer.rules["fence"]
        def render_mermaid(thiz, tokens, idx, options, env):
            token = tokens[idx]
            if token.info.strip() == "mermaid":
                svg_data = mermaidx.render(token.content).svg()
                data = base64.b64encode(svg_data.encode("utf-8")).decode("ascii")
                return f'<p><img src="data:image/svg+xml;base64,{data}" alt="Mermaid Diagram" /></p>\n'
    
            if default_fence:
                return default_fence(tokens, idx, options, env)
            assert False, "i don't want to render it..."
            return f"<pre><code>{html.escape(token.content)}</code></pre>\n"

        md.add_render_rule("math_inline", render_math_inline)
        md.add_render_rule("math_block", render_math_block)
        md.add_render_rule("fence", render_mermaid)

        with open(file, mode='r', encoding="utf8") as source:
            content = md.render(source.read())

        html_file = os.path.join(output_dir, "index.html")

        font_family = config.font_family or "Bitter"
        font_family_mono = config.font_family_mono or "JetBrains Mono"
        # by default xhtml2pdf is useless because it can't even render some basic characters
        shutil.copytree(os.path.join(PATH_DIR_RESOURCE, "font", font_family), os.path.join(output_dir, "font", font_family), dirs_exist_ok=True)
        shutil.copytree(os.path.join(PATH_DIR_RESOURCE, "font", font_family_mono), os.path.join(output_dir, "font", font_family_mono), dirs_exist_ok=True)

        content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    {f"<meta name=\"author\" content=\"{html.escape(metadata.author, quote=True)}\">" if metadata and metadata.author else ""}
    <title>{metadata.title if metadata and metadata.title else "Document \\(o_o)/"}</title>
    <link rel="stylesheet" href="font/{font_family}/style.css">
    <link rel="stylesheet" href="font/{font_family_mono}/style.css">
    <style>
    body {{
        font-family: \"{font_family}\";
        font-size: 12pt;
    }}
    pre, code {{
        font-family: \"{font_family_mono}\";
    }}
    h1, h2, h3, h4, h5, h6 {{
        break-after: avoid;
        page-break-after: avoid;
        -pdf-keep-with-next: true; /* xhtml2pdf is dumb */
    }}
    figure, pre code {{
        -pdf-keep-with-next: true; /* xhtml2pdf is extra dumb */
    }}
{styleshim if styleshim else ""}
    </style>
</head>
<body>
{content}
</body>
</html>
"""

        # copy additional resources
        # this should be recursive one day
        import lxml.html
        import urllib.parse
        tree = lxml.html.fromstring(content)
        def is_url(link):
            parsed = urllib.parse.urlparse(link)
            return bool(parsed.scheme and parsed.netloc)
        referenced_paths = [link for link in tree.xpath('//img[@src]/@src') if not is_url(link)]

        # TODO: decide behaviour (relative, assets)
        # this is keep relative strategy
        for path in referenced_paths:
            if path.startswith("data"):
                self.log_debug(f"skip data")
                continue

            self.log_debug(f"referenced path '{path}'")

            if os.path.isabs(path):
                self.log_warning(f"suppressed absolute path! ('{path}')")
                continue

            ref_rel_path = os.path.join(os.path.dirname(file), path)
            if not os.path.isfile(ref_rel_path):
                self.log_warning(f"file not found! ('{ref_rel_path}')")
                continue

            dest = os.path.join(output_dir, path)
            if not os.path.abspath(dest).startswith(os.path.abspath(output_dir)):
                self.log_warning(f"illegal path! ('{path}')")
                continue

            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copy(ref_rel_path, dest)

        with open(html_file, mode='w', encoding=HTML_ENCODING) as html_stream:
            html_stream.write(content)
        return html_file
