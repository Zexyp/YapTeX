"""we need to init some stuff here"""
import os

PATH_DIR_RESOURCE = os.path.join(os.path.dirname(__file__), "res")
assert os.path.isdir(PATH_DIR_RESOURCE), "resources dir missing"

# TODO: string formatter aliases
# TODO: filter piping (step1|step2)
# TODO: style directive process handling
# TODO: macro variable substitution is fundementally broken when #if is used
# TODO: unify assertions
# TODO: unify usage of variables in regexes

# debug thingy
from .log import log_error
if any(any(f.startswith("__") and f.endswith("__.py") and f not in ("__init__.py", "__main__.py") for f in files) for _, _, files in os.walk(os.path.dirname(__file__))):
    log_error("holy crap, fake module found")
    raise ImportError

# la glue code
from .renderers import *

renderer_types: dict[str, Renderer] = {}

def add_renderer_type(rend: type[Renderer]):
    """syncronizes identiefier in renderer_types dict"""
    assert rend.identifier not in renderer_types
    renderer_types[rend.identifier] = rend

# quite messy
if MdRenderer: add_renderer_type(MdRenderer)
if HtmlRenderer: add_renderer_type(HtmlRenderer)
if PdfRenderer: add_renderer_type(PdfRenderer)
