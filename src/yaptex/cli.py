"""provide cli fucntionality"""

import argparse
import sys
import os
from importlib.metadata import version
import dataclasses
from pprint import pprint

from . import renderer_types
from .engine import BuildEngine, Metadata
from .log import log_info, log_print, log_error, log_debug, color_activate, color_deactivate
from .renderers import Renderer, RendererConfig
from . import fonts
from . import PATH_DIR_RESOURCE

MOTD = """
                                                             ™
▀███▀   ▀██▀                 ███▀▀██▀▀███       ▀███▀   ▀██▀ 
  ███   ▄█                   █▀   ██   ▀█         ███▄  ▄█   
   ███ ▄█   ▄█▀██▄ ▀████████▄     ██      ▄▄█▀██   ▀██▄█▀    
    ████   ██   ██   ██   ▀██     ██     ▄█▀   ██    ███     
     ██     ▄█████   ██    ██     ██     ██▀▀▀▀▀▀  ▄█▀▀██▄   
     ██    ██   ██   ██   ▄██     ██     ██▄    ▄ ▄█   ▀██▄  
   ▄████▄  ▀████▀██▄ ██████▀    ▄████▄    ▀█████▀██▄▄  ▄▄███▄
                     ██                                      
                   ▄████▄                                    
The Markdow Preprocessor

"""

def build_parser():
    """build arg parser"""

    parser = argparse.ArgumentParser()

    # TODO: -Wall -Wextra

    
    parser.add_argument("--version", action="version", version=f"YapTeX {version(__package__)}")
    parser.add_argument("--color", choices=["auto", "off", "force"], default="auto", help="usage of color in log")
    parser.add_argument("input", help="input file (use - for stdin as input)")
    parser.add_argument("-o", "--output", required=True, help="output file (use - for stdout as output)")
    parser.add_argument("--output-dir", default=None, help="output directory")
    parser.add_argument("-D", action="append", help="additional defines", dest="defines")
    parser.add_argument("-W", action="append", help="warnings", dest="warnings")
    parser.add_argument("--verbose", action="store_true", help="yap on error")
    group_rendering = parser.add_argument_group("rendering")
    group_rendering.add_argument("--target")
    group_rendering.add_argument("--rargs", default="", help="renderer args")

    prev_help = parser.print_help

    def help_hook(*args, **kwargs):
        sys.stdout.write(MOTD)
        prev_help(*args, **kwargs)

    parser.print_help = help_hook

    return parser

def _render_target():
    if rargs:
        log_debug(f"rargs:\n{'\n'.join([f'  {k}={v}' for k, v in rargs.items()])}")

    def render_dependencies(renderer: Renderer, file: str) -> str:
        """recursion"""

        if renderer.depends_on:
            file = render_dependencies(renderer.depends_on(), file)
        log_info(f"renderer '{renderer.identifier}'")
        render_output = os.path.join(args.output, renderer.identifier)
        os.makedirs(render_output, exist_ok=True)
        arg_ident = f"{renderer.identifier}{RARG_IDENTIFIER_SEP}"
        return renderer.render(file, render_output, {k.removeprefix(arg_ident): v for k, v in rargs.items() if k.startswith(arg_ident)})

    outfile = render_dependencies(renderer, raw_file)
    log_info(f"output: '{outfile}'")

def _render(raw_file, args, metadata: Metadata):
    """no comment"""

    RARG_IDENTIFIER_SEP = ":"

    renderer = renderer_types[args.target]()
    rargs = {}
    for a in args.rargs.strip().split(";"):
        a = a.strip()
        if a:
            pair = a.split("=")
            assert len(pair) == 2
            rargs[pair[0].strip()] = pair[1].strip()

    # fuckery
    if metadata and metadata.outputs:
        for output in metadata.outputs:
            for f in dataclasses.fields(output):
                print("stupid code running!")
                rargs[f"{renderer.identifier}{RARG_IDENTIFIER_SEP}{f.name}"] = getattr(output, f.name)

    if metadata and metadata.outputs:
        _render_target()
    else:
        raise NotImplementedError

def _build(args) -> Metadata:
    """no comment"""

    output_dir = args.output_dir or os.path.dirname(os.path.abspath(args.output))
    os.makedirs(output_dir, exist_ok=True)

    builder = BuildEngine()

    if args.warnings and "pedantic" in args.warnings:
        builder.configure(pedantic=True)

    try:
        with open(args.output, "w") if args.output != "-" else sys.stdout as output:
            return builder.build(args.input, output=output, output_dir=output_dir,
                          defines=args.defines if args.defines else None)
    except NotImplementedError as e:
        log_error("lazy fuck detection tripped")
        log_error(f"{type(e).__name__}: {str(e)}")
        raise

def _colorize(mode: str):
    if "NO_COLOR" in os.environ and len(os.environ["NO_COLOR"]):
        color_deactivate()
        log_debug("user does not wish for color")
    
    match mode:
        case "auto":
            (color_activate if sys.stdout.isatty() else color_deactivate)()
        case "off":
            color_deactivate()
        case "force":
            color_activate()
        case _:
            assert False, "invalid color mode"

def run():
    """make it move, used for cli"""

    parser = build_parser()

    args = parser.parse_args()

    if args.defines and any("=" not in d for d in args.defines):
        raise NotImplementedError

    _colorize(args.color)

    if args.color != "off":
        log_print("░▀▄▀▒▄▀▄▒█▀▄░▀█▀▒██▀░▀▄▀ ™")
        log_print("░▒█▒░█▀█░█▀▒░▒█▒░█▄▄░█▒█")

    log_info("building...")
    try:
        metadata = _build(args)
    except:
        log_error("build failed")

        if not args.verbose:
            sys.exit(1)
        raise

    assert args.output != "-", "not yet"

    """
    if args.target != "raw":
        log_info("rendering...")
        try:
            _render(raw_file, args, metadata)
        except:
            log_error("rendering failed")

            if not args.verbose:
                sys.exit(1)
            raise
    """
            
    log_info("done")


def build_font_parser():
    """build font arg parser"""
    
    parser = argparse.ArgumentParser()

    subparsers = parser.add_subparsers()
    parser_pull = subparsers.add_parser("pull")
    parser_pull.add_argument("family", help="font family name")
    parser_pull.set_defaults(func=lambda args: fonts.download(args.family))
    parser_pull = subparsers.add_parser("list", aliases=["ls"])
    parser_pull.set_defaults(func=lambda args: print("\n".join(fonts.installed())))

    return parser

def font():
    """font command"""
    parser = build_font_parser()

    args = parser.parse_args()

    if hasattr(args, "func") and args.func:
        args.func(args)
    else:
        parser.print_usage()
