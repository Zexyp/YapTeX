"""renderer for md"""

import base64
import mimetypes
import os
import re
import shutil
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional
from functools import lru_cache

import ziamath

from ... import utils
from ...log import log_debug, log_error, log_warning

FLAVORS = ["github", "iga", "none"]
MATH_ALT = "meth"  # TODO consider actual formula

# TODO: save paths

# Regexes are compiled once at import time.
LINE_RE = re.compile(r"[^\n]*\n|[^\n]+")
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$") # commonmark fuckery in action
MATH_RE = re.compile(
    r"(`[^`\n]+`)"                        # fake news
    r"|(?<!\\)\$\$(.+?)(?<!\\)\$\$"       # block
    r"|(?<!\\)\$([^$\n]+?)(?<!\\)\$",     # inline
    re.DOTALL,
)
# TODO: revisit these regexes
MD_IMG_RE = re.compile(r"!\[([^\]]*)\]\(\s*([^)\s]+)(\s+[^)]*)?\)")
HTML_IMG_RE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
HTML_ATTR_RE = re.compile(r"""\b(src|alt|id)\s*=\s*(["'])(.*?)\2""", re.IGNORECASE)
HTML_SRC_RE = re.compile(r"""(\bsrc\s*=\s*)(["'])(.*?)\2""", re.IGNORECASE)
DATA_URI_RE = re.compile(r"^data:(?P<mime>[^;,]+);base64,(?P<data>.+)$", re.DOTALL)
SCHEME_RE = re.compile(r"^[a-z][a-z0-9+.-]*:", re.IGNORECASE)

@lru_cache(maxsize=None)
def latex_to_data_uri(latex: str, display: bool = False) -> str:
    svg = ziamath.Latex(latex.strip(), inline=not display).svg()
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def get_fence_marker(line: str) -> Optional[str]:
    m = FENCE_RE.match(line)
    if not m:
        return None
    marker, info = m.group(1), m.group(2)
    if marker[0] == "`" and "`" in info: # if rest is code, screw it
        return None
    return marker


def is_fence_close(line: str, marker: str) -> bool:
    s = line.strip()
    return len(s) >= len(marker) and set(s) == {marker[0]}


def split_open(line: str):
    """Splits a line at the first $$ that is not part of a complete span.
    Returns (head, tail). tail is None when the line opens no display block.
    
    aka this is slop and we hope it works..."""
    pos = 0
    for m in MATH_RE.finditer(line):
        idx = line.find("$$", pos, m.start())
        if idx != -1:
            return line[:idx], line[idx:]
        pos = m.end()
    idx = line.find("$$", pos)
    if idx != -1:
        return line[:idx], line[idx:]
    return line, None


class Stage(ABC):
    def feed(self, line: str) -> str:
        return line

    def flush(self) -> str:
        return ""


class MathStage(Stage):
    def __init__(self):
        self.fence: Optional[str] = None
        self.block: Optional[list[str]] = None

    def render_formula(self, latex: str, display: bool) -> Optional[str]:
        try:
            return latex_to_data_uri(latex, display)
        except Exception as e:  # unsupported LaTeX falls back to source text
            log_error(f"formula rendering failed ({type(e).__name__}: {str(e)})")
            return f"`{latex}`"

    def replace_math(self, text: str) -> str:
        def repl(m: re.Match) -> str:
            if m.group(1) is not None: # fake news
                return m.group(1)

            log_debug(f"replacing math in '{text.strip()}'")
            
            if m.group(2) is not None: # block
                uri = self.render_formula(m.group(2), True)
                return f"\n\n![{MATH_ALT}]({uri})\n\n"

            # inline
            uri = self.render_formula(m.group(3), False)
            return f"![{MATH_ALT}]({uri})"

        result = MATH_RE.sub(repl, text)
        return result

    def feed(self, line: str) -> str:
        # check fence state
        if self.fence is not None:
            if is_fence_close(line, self.fence):
                self.fence = None
            return line

        # we're in a block
        if self.block is not None:
            idx = line.find("$$")
            if idx == -1: # not yet
                self.block.append(line)
                return ""
            
            # block closed, anything after closure is processed again
            self.block.append(line[:idx + 2])
            text = "".join(self.block)
            self.block = None
            return self.replace_math(text) + self.feed(line[idx + 2:])

        # we're not in block
        marker = get_fence_marker(line)
        if marker is not None:
            self.fence = marker
            return line

        # check trailing
        head, tail = split_open(line)
        if tail is None:
            return self.replace_math(line)
        self.block = [tail]
        return self.replace_math(head)

    def flush(self) -> str:
        if self.block is None:
            return ""
        
        text = "".join(self.block) # unterminated block emitted
        self.block = None
        return text


class StyleStripStage(Stage):
    def __init__(self):
        self.in_style = False

    def feed(self, line: str) -> str:
        # we do not care about the style at this time of the development
        tag = line.strip().lower()
        if tag == "<style>":
            self.in_style = True
            return ""
        if tag == "</style>":
            self.in_style = False
            return ""
        return "" if self.in_style else line


class ImageStage(Stage):
    @abstractmethod
    def process_image(self, url: str, alt: Optional[str], id: Optional[str]) -> str:
        return url

    def feed(self, line: str) -> str:
        if "![" in line:
            line = MD_IMG_RE.sub(self.md_repl, line)
        if "<img" in line.lower():
            line = HTML_IMG_RE.sub(self.html_repl, line)
        return line

    def md_repl(self, m: re.Match) -> str:
        alt, url, title = m.group(1), m.group(2), m.group(3) or ""
        log_debug(f"replacing md image '{url}'")
        new = self.process_image(url, alt, None)
        return f"![{alt}]({new}{title})"

    def html_repl(self, m: re.Match) -> str:
        tag = m.group(0)
        attrs = {name.lower(): value for name, _, value in HTML_ATTR_RE.findall(tag)}
        src = attrs.get("src")
        if not src:
            return tag
        log_debug(f"replacing html image '{src}'")
        new = self.process_image(src, attrs.get("alt"), attrs.get("id"))
        if new == src:
            return tag
        return HTML_SRC_RE.sub(lambda s: f"{s.group(1)}{s.group(2)}{new}{s.group(2)}", tag, count=1)


class FileImageStage(ImageStage):
    def __init__(self, src_dir: str, dest_dir: str):
        self.src_dir = src_dir
        self.dest_dir = dest_dir
        self.copied = set()

    def process_image(self, url, alt, id):
        if url.startswith("data:"):
            return url
        assert not os.path.isabs(url)
        if SCHEME_RE.match(url): # remote URLs are left alone
            return url
        if url in self.copied:
            return url

        # keep relative path strategy
        file_src = os.path.join(self.src_dir, url)
        if not os.path.isfile(file_src): # lazy soft fallback
            log_warning(f"image '{file_src}' not found")
            return url
        file_dst = os.path.join(self.dest_dir, url)
        assert utils.is_file_of_dir(file_dst, self.dest_dir)

        os.makedirs(os.path.dirname(file_dst), exist_ok=True)
        shutil.copy(file_src, file_dst)
        self.copied.add(url)
        return url


class DataUriStage(ImageStage):
    def __init__(self, dest_dir: str, base_dir: str):
        self.dest_dir = dest_dir
        self.base_dir = base_dir
        self.written = {}
        self.occupied = set()

    def process_image(self, url, alt, id):
        if not url.startswith("data:"):
            return url
        cached = self.written.get(url)
        if cached is not None:
            return cached

        m = DATA_URI_RE.match(url)
        assert m, "malformed data URI"
        mime = m.group("mime")
        raw = base64.b64decode(m.group("data"))

        ext = mimetypes.guess_extension(mime) or ".bin"
        basename = utils.slugify(alt or id or str(uuid.uuid4())) or "image"

        os.makedirs(self.dest_dir, exist_ok=True)
        i = 1
        path = os.path.join(self.dest_dir, f"{basename}{ext}")
        rp = os.path.relpath(path, self.base_dir)
        while rp in self.occupied:
            path = os.path.join(self.dest_dir, f"{basename}{i}{ext}")
            rp = os.path.relpath(path, self.base_dir)
            i += 1

        log_debug(f"writing '{path}'")
        with open(path, "wb") as f:
            f.write(raw)

        self.occupied.add(rp)
        self.written[url] = rp
        return rp


# iterable af
def stage_pipe(stages, idx, text):
    if idx == len(stages):
        if text:
            yield text
        return
    
    for line in LINE_RE.findall(text):
        yield from stage_pipe(stages, idx + 1, stages[idx].feed(line))


def stages_run(stages, fin, fout):
    log_debug(f"running stages:\n{"\n".join(f" -> {type(s).__name__}" for s in stages)}")
    for line in fin:
        fout.writelines(stage_pipe(stages, 0, line))
    
    # flush in order so tails get get passed correctly 
    for i, stage in enumerate(stages):
        fout.writelines(stage_pipe(stages, i + 1, stage.flush()))
