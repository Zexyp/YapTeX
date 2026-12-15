"""Contains dataclass structures"""

from dataclasses import dataclass
from typing import Callable
from datetime import datetime
from typing import TYPE_CHECKING
from abc import ABC

if TYPE_CHECKING:
    from .engine import BuildEngine

@dataclass
class Macro:
    """Representation of macro"""

    params: list[str] = None
    body: str = None
    action: Callable[[list[str], 'BuildEngine'], str] = None
    location: tuple[str, int] = None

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
    renderer_config: 'RendererConfig' = None
    copy: dict[str, str] = None

    @staticmethod
    def parse_multiple(root_data: dict) -> list['Target'] | None:
        from . import renderer_types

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
        da_targets_keys = (k.lower() for k in da_targets.keys())
        result = []
        for target_key, target_data in da_targets.items():
            target_key = target_key.lower()

            targ = Target()

            # _document will be stripped if possible
            if target_key.endswith("_document"):
                targ.format = target_key.removesuffix("_document").lower()
            
            if targ.format and targ.format not in da_targets_keys:
                targ.identifier = targ.format
            else:
                targ.identifier = target_key

            if targ.identifier in renderer_types:
                targ.format = targ.identifier

            if target_data == "default":
                result.append(targ)
                continue

            assert target_data is not None, "a bit too vague"

            targ.identifier = target_data.get("identifier", targ.identifier)
            if "format" in target_data:
                targ.format = target_data["format"]

            if targ.format:
                targ.renderer_config = renderer_types[targ.format].parse_config(target_data)

            if "defines" in target_data:
                targ.defines = []
                for d in target_data.get("defines"):
                    targ.defines.append(d)

            print("peak laziness running")
            match copy_value := target_data.get("copy"):
                case dict():
                    targ.copy = copy_value
                case str():
                    targ.copy = {f"index.{targ.format}": copy_value}
            
            result.append(targ)
        return result

@dataclass
class Metadata:
    version: str = None
    title: str = None
    author: str = None
    subject: str = None
    keywords: str = None
    description: str = None
    template: str = None
    # numbering bs
    targets: list[Target] = None
    params: dict[str, str] = NotImplemented
    stylelist: list[str] = None

@dataclass
class RendererConfig(ABC):
    """rargs definition"""
    pass