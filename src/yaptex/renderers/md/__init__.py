"""renderer for md"""

import os
from html.parser import HTMLParser
from pprint import pprint
from dataclasses import dataclass

from .. import Renderer, RendererConfig
from ...structures import Metadata
from .stages import *

ASSETS_DIR = "assets"
FLAVORS = [
    "github",
    "iga",
    "none"
]

# TODO: relatice link paths: final, refresh 

@dataclass
class MdRendererConfig(RendererConfig):
    flavor: str = None


class MdRenderer(Renderer):
    """renderer for md"""

    identifier = "md"

    @staticmethod
    def parse_config(data) -> RendererConfig:
        cfg = MdRendererConfig()
        cfg.flavor = data.get("flavor") or data.get("dialect") or data.get("variant")

        # normalize
        cfg.flavor = "github" if cfg.flavor in ("markdown_github", "gh", "gfm") else cfg.flavor

        if cfg.flavor:
            assert "+" not in cfg.flavor, "feature flags not currently supported"
            assert cfg.flavor in FLAVORS, "unsupported flavor"

        return cfg

    # https://gist.github.com/vimtaai/99f8c89e7d3d02a362117284684baa0f
    # https://github.github.com/gfm/
    # https://docs.gitlab.com/user/markdown/
    def render(self, file: str, output_dir: str, config: RendererConfig, metadata: Metadata):
        flavor = config.flavor or "none"
        self.log_debug(f"flavor: {flavor}")

        dest = os.path.join(output_dir, "index.md")
        src_dir = os.path.dirname(os.path.abspath(file))
        assets_dir = os.path.join(output_dir, ASSETS_DIR)

        # Every flavor shares the same single pass; only the stages differ.
        stages = [FileImageStage(src_dir, output_dir)]
        match flavor:
            case "none":
                pass
            case "github":
                stages += [StyleStripStage(), DataUriStage(assets_dir, output_dir)]
            case "iga":
                stages += [StyleStripStage(), MathStage(), DataUriStage(assets_dir, output_dir)]
            case _:
                assert False, "unknown flavor"

        with open(file, mode="r", encoding="utf-8") as fin, open(dest, mode="w", encoding="utf-8") as fout:
            stages_run(stages, fin, fout)
        return dest
