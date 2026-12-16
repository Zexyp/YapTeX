"""provide cli fucntionality"""

import argparse
import sys
import os
from importlib.metadata import version
import dataclasses
from pprint import pprint
import shutil

from . import renderer_types
from .engine import BuildEngine
from .structures import Metadata, Target
from .log import log_info, log_print, log_error, log_debug, color_activate, color_deactivate, log_warning
from .renderers import Renderer, RendererConfig
from . import fonts
from . import PATH_DIR_RESOURCE
from .utils import slugify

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
    parser.set_defaults(debug=True)
    group_rendering = parser.add_argument_group("rendering")
    group_rendering.add_argument("--target")
    group_rendering.add_argument("--rargs", default="", help="renderer args")

    prev_help = parser.print_help

    def help_hook(*args, **kwargs):
        sys.stdout.write(MOTD)
        prev_help(*args, **kwargs)

    parser.print_help = help_hook

    return parser

def _render_target(please_render_file, data_is_from, rargsarg, metadata: Metadata, target: Target):
    assert target

    RARG_IDENTIFIER_SEP = ":"

    renderer = renderer_types[target.format]()

    rargs = {}
    for a in rargsarg.strip().split(";"):
        a = a.strip()
        if a:
            pair = a.split("=")
            assert len(pair) == 2
            rargs[pair[0].strip()] = pair[1].strip()

    if rargs:
        log_debug(f"rargs:\n{'\n'.join([f'  {k}={v}' for k, v in rargs.items()])}")

    target_output_dir = f".yaptex-cache/{slugify(target.identifier)}"
    shutil.rmtree(target_output_dir, ignore_errors=True)

    def render_dependencies(renderer: Renderer, source_file: str, config: RendererConfig, output_d: str = None) -> str:
        """recursion"""

        if renderer.depends_on:
            dep_conf = renderer.depends_on.parse_config({})
            log_debug(f"rendering dependecy from {source_file}")
            source_file = render_dependencies(renderer.depends_on(), source_file, dep_conf)
        
        log_info(f"renderer '{renderer.identifier}'")
        
        render_output = output_d or os.path.join(target_output_dir, "intermediate", renderer.identifier)
        os.makedirs(render_output, exist_ok=True)
        
        rarg_ident = f"{renderer.identifier}{RARG_IDENTIFIER_SEP}"
        filtered_rargs = {k.removeprefix(rarg_ident): v for k, v in rargs.items() if k.startswith(rarg_ident)}
        
        return renderer.render(source_file, render_output, config or renderer.parse_config({}), metadata)

    outfile = render_dependencies(renderer, please_render_file, target.renderer_config, output_d=target_output_dir)

    realoutfile = outfile
    if target.copy:
        # copy out
        for copy_src, copy_dest in target.copy.items():
            # format bs
            assert copy_src.endswith("/") == copy_dest.endswith("/"), "directory x file mismatch"

            assert not os.path.isabs(copy_src)
            realsrc = os.path.join(target_output_dir, copy_src)
            realput = os.path.join(os.path.dirname(data_is_from), copy_dest)

            if not os.path.exists(realsrc):
                continue

            assert not os.path.isdir(realsrc) or copy_src.endswith("/"), "i enforce this"

            if os.path.isdir(realsrc):
                shutil.copytree(realsrc, realput, dirs_exist_ok=True)
            else:
                shutil.copy(realsrc, realput)
    
    log_info(f"output: '{realoutfile}'")

def _build(args) -> tuple[Metadata, Target]:
    """no comment"""

    output_dir = args.output_dir or os.path.dirname(os.path.abspath(args.output))
    os.makedirs(output_dir, exist_ok=True)

    builder = BuildEngine()

    if args.warnings and "pedantic" in args.warnings:
        builder.configure(pedantic=True)

    target = None
    def chooser(engine: BuildEngine):
        nonlocal target

        if not args.target:
            log_debug("no target")
            return
        
        if engine.metadata and engine.metadata.targets:
            if engine.metadata.version is not None and engine.metadata.version != version(__package__):
                log_warning(f"document was made with a different version in mind (current: {version(__package__)}, document: {engine.metadata.version})")

            targs = [t for t in engine.metadata.targets if t.identifier == args.target]
            assert len(targs) == 1, "target unavailable"
            target = targs[0]
            engine.activate_target(targs[0])
            return

        assert args.target in renderer_types, "target unavailable"
        targ = Target()
        targ.identifier = args.target
        targ.format = args.target
        target = targ
        engine.activate_target(targ)

    try:
        with open(args.output, "w") if args.output != "-" else sys.stdout as output:
            metadata = builder.build(args.input, output=output, output_dir=output_dir,
                          defines=args.defines if args.defines else None,
                          target_chooser=chooser)
            return (metadata, target)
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

    _colorize(args.color)

    if args.color != "off":
        log_print("░▀▄▀▒▄▀▄▒█▀▄░▀█▀▒██▀░▀▄▀ ™")
        log_print("░▒█▒░█▀█░█▀▒░▒█▒░█▄▄░█▒█")

    log_info("building...")
    try:
        metadata, target = _build(args)
    except Exception as e:
        log_error(f"build failed ({type(e).__name__}: {str(e)})")

        if not args.debug:
            sys.exit(1)
        raise

    assert args.output != "-", "not yet"

    if args.target:
        log_info("rendering...")
        try:
            _render_target(args.output, data_is_from=args.input, rargsarg=args.rargs, metadata=metadata, target=target)
        except:
            log_error("rendering failed")

            if not args.debug:
                sys.exit(1)
            raise
            
    log_info("done")


def build_font_parser():
    """build font arg parser"""
    
    parser = argparse.ArgumentParser()

    subparsers = parser.add_subparsers()
    parser_pull = subparsers.add_parser("pull")
    parser_pull.add_argument("family", help="font family name")
    parser_pull.set_defaults(func=lambda args: fonts.download(args.family))
    parser_list = subparsers.add_parser("list", aliases=["ls"])
    parser_list.set_defaults(func=lambda args: print("\n".join(fonts.installed())))

    return parser

def font():
    """font command"""
    parser = build_font_parser()

    args = parser.parse_args()

    if hasattr(args, "func") and args.func:
        args.func(args)
    else:
        parser.print_usage()
