"""Contains dataclass structures"""

from dataclasses import dataclass
from typing import Callable

from .renderers import RendererConfig
from . import renderer_types

@dataclass
class Macro:
    """Representation of macro"""

    params: list[str] = None
    body: str = None
    action: Callable[[list[str], 'BuildEngine'], str] = None
    file: str = NotImplemented

    @staticmethod
    def from_str(text: str) -> tuple[str, 'Macro']:
        parts = text.split("=", 1)
        m = Macro()
        if len(parts) > 1:
            m.body = parts[1]
        return (parts[0], m)

@dataclass
class Target:
    identifier: str = None
    format: str = None
    defines: list[str] = None
    renderer_config: RendererConfig = None

    @staticmethod
    def parse_multiple(root_data: dict) -> list['Target'] | None:
        keys = (
            "target", "targets", # site
            "output", # r markdown
            "outputs", # hugo - primaryl fuck that (those are list)
            #"format", # quarto - mby fuck that as well
        )
        match len(matched := (root_data.keys() & keys)):
            case 0:
                return None
            case 1:
                pass
            case _:
                assert False, f"expected exactly one of {keys} in dict"

        da_targets = root_data[list(matched)[0]]
        result = []
        for target_key, target_data in da_targets.items():
            target_key = target_key.lower()

            targ = Target()

            if target_key.endswith("_document"):
                targ.format = target_key.removesuffix("_document").lower()
                assert targ.format not in da_targets.keys()
                targ.identifier = targ.format
            else:
                targ.identifier = target_key

            if target_data == "default":
                result.append(targ)
                continue

            assert target_data is not None, "a bit too vague"

            targ.identifier = target_data.get("identifier", targ.identifier)
            if "format" in target_data:
                assert not targ.format
                targ.format = target_data["format"]

            if targ.format:
                targ.renderer_config = renderer_types[targ.format].parse_config(target_data)

            if "defines" in target_data:
                targ.defines = []
                for d in target_data.get("defines"):
                    targ.defines.append(d)
            
            result.append(targ)
        return result
