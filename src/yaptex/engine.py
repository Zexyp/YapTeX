"""home of main machinery"""

# TODO: import logging
from io import TextIOWrapper, StringIO
from typing import Callable, Generator
from collections import OrderedDict
from datetime import datetime
import html
import sys
import os
import re
from dataclasses import dataclass
import pprint

import yaml

from . import utils, renderer_types
from .utils import str_escape, REGEX_ESCAPE_CHAR, FRONTMATTER_SEPARATOR, REGEX_VARIABLE_CHAR, VARIABLE_FORMAT_SEPARATOR, VARIABLE_CHAR, REGEX_MACRO_CHAR, MACRO_CHAR, ESCAPE_CHAR, DIRECTIVE_CHAR, REGEX_IDENTIFIER, MACRO_ARG_SEPARATOR, DYNHEADER_CHAR
from .log import log_debug, log_warning, log_error, log_directive, log_info
from .structures import Macro, Target, Metadata
from .errors import YapTeXError, BuildError, BuildFileNotFoundError, MalformedError
from .directives import *
from .renderers import Renderer, RendererConfig

# cfg order: file, cmd

PER_LINE_VERBOSITY = False

_variable_pattern = rf'{REGEX_VARIABLE_CHAR}(?:({REGEX_IDENTIFIER})|{{({REGEX_IDENTIFIER})(?:{VARIABLE_FORMAT_SEPARATOR}([a-z]+))?}})'
_macro_pattern = rf'(?<![\w/.-]){REGEX_MACRO_CHAR}({REGEX_IDENTIFIER})(\(\s*.+\s*({MACRO_ARG_SEPARATOR}\s*.+\s*)*\))?'
#                   ^ experimental bs

class BuildEngine:
    """main machinery"""
    def __init__(self) -> None:
        self.path_dir_output: str = "./out"
        self.path_dir_source: str = None
        self.path_dir_resource: str = os.path.join(os.path.dirname(__file__), "res")

        self.directives: list[Directive] = [
            PragmaDirective(),
            IncludeDirective(),

            RegionDirective(),
            EndRegionDirective(),
            PageBreakDirective(),

            SetDirective(),
            IncrementDirective(),
            DecrementDirective(),

            DefineDirective(),
            UndefineDirective(),

            IfDirective(),
            IfDefDirective(),

            WarningDirective(),
            ErrorDirective(),

            CopyDirective(),

            LineDirective(),
            EmbedDirective(),

            QrDirective(),
        ]
        self.directives_map: OrderedDict[str, Directive] = None
        def build_directives_map():
            self.directives_map = OrderedDict()

            for directive in self.directives:
                for key in directive.trigger_on:
                    assert key not in self.directives_map, f"overlapping directives '{key}'"
                    self.directives_map[key] = directive

            self.directives_map = OrderedDict(sorted(self.directives_map.items(), key=lambda item:  item[0], reverse=True))
        build_directives_map()

        self.fileset: set[str] = set()
        self.filestack: list[str] = []
        self.sectionstack: list[str] = []
        
        dtnow = datetime.now()
        self.macros: dict[str, Macro] = {
            "sizeof": Macro(params=[None], body=None, action=lambda args, engine: str(len(args[0]))),
            #"calc": Macro(params=[None], body=None, action=lambda args, engine: raise NotImplementedError),
            "__FILE__": Macro(body=None, action=lambda args, engine: (engine.current_file_alias or engine.current_file or "")),
            "__LINE__": Macro(body=None, action=lambda args, engine: str(engine.current_file_line_number)),
            "__TIME__": Macro(body=None, action=lambda args, engine: str(dtnow.time())),
            "__DATE__": Macro(body=None, action=lambda args, engine: str(dtnow.date())),
            "__TIMESTAMP__": Macro(body=None, action=lambda args, engine: str(dtnow.timestamp())),
            "__HLEVEL__": Macro(body=None, action=lambda args, engine: str(engine.last_heading_level)),
        }
        
        self.variables: dict[str, str] = {}

        self.output: TextIOWrapper = None
        self.input: TextIOWrapper = None

        self.current_file: str = None
        self.current_file_line_number: int = None
        self.current_file_alias: str | None = None

        self.pedantic = False

        self.format_modifiers: dict[str, Callable[[str], str]] = {
            "html": html.escape,
            "slug": utils.slugify,
            "esc": str_escape,
            "bn": os.path.basename,
            "dn": os.path.dirname,
            "l": str.lower,
            "u": str.upper,
            "t": str.title,
            # TODO: padr (>), padl(<), padc(^), -
        }

        self.metadata: Metadata = None

        self.variable_ignore: list[str] = []
        self.heading_counters: list[int] = [None] * 6
        self.heading_level_offset: int = 0

        self.last_heading_level = 0

        self.target_chooser: Callable[[BuildEngine], None] = None

    def configure(self,
                  pedantic: bool = None,
                  warnings: set[str] = None):
        """sigh"""
        if pedantic is not None:
            self.pedantic = pedantic
        if warnings is not None:
            raise NotImplementedError("wip")

    # build a file
    def build(self, source_file: str, output: TextIOWrapper, output_dir: str,
              defines: list[str] = None,
              target_chooser: Callable[['BuildEngine'], None] = None) -> Metadata:
        """build file and do some outputing"""
        if output == sys.stdout:
            output.reconfigure(encoding="utf-8")

        if defines:
            self.log_debug("using supplied defines: " + ", ".join([f"'{v}'" for v in defines]))
            for d in defines:
                k, m = Macro.from_str(d)
                self.macros[k] = m

        if not os.path.isdir(output_dir):
            raise BuildFileNotFoundError(f"not a dir '{output_dir}'")

        self.path_dir_source = os.path.dirname(source_file) if os.path.isfile(source_file) else os.getcwd()
        self.path_dir_output = output_dir

        self.target_chooser = target_chooser

        try:
            self.output = output
            self.process_file(source_file)
            self.output = None
        except YapTeXError as ex:
            self.log_file_error(f"{ex}")
            raise

        if len(self.filestack) > 0:
            self.log_warning("wtf?!")

        return self.metadata

    # handle all stuff on line
    def process_line(self, line) -> str:
        """just processes a line"""

        assert line is not None

        self.log_line("processing line: " + repr(line))

        if line.startswith(DIRECTIVE_CHAR) and not re.match(r'^#+ ', line):
            return self.handle_directive(line)
        
        # directive char escaping
        if line.startswith(f"{ESCAPE_CHAR}{DIRECTIVE_CHAR}"):
            line = line.removeprefix(ESCAPE_CHAR)

        line = self.handle_variables(line, self.variables)
        line = self.handle_macros(line)

        # dynamic headering, dynheader
        if re.match(rf'^{DYNHEADER_CHAR}(#+) ', line):
            self.log_debug("dynheader")
            line = len(self.sectionstack) * "#" + line.removeprefix("-")
        
        # dynheader escaping
        if re.match(rf'^{REGEX_ESCAPE_CHAR}{DYNHEADER_CHAR}(#+) ', line):
            line = line.removeprefix(ESCAPE_CHAR)

        # header correction
        if m := re.match(r'^(#+)\s(.*)', line):
            line = self.handle_heading(line,
                level=len(m.group(1)),
                heading=m.group(2))

        return line

    def handle_heading(self, line, level, heading):
        # should capture first header found
        if self.metadata and self.metadata.title is None:
            self.metadata.title = heading

        # level warn
        if level - self.last_heading_level > 1:
            self.pedantic_log_file("heading level skipped")

        self.last_heading_level = level

        # offset
        if self.heading_level_offset:
            print("heading offset appy")
            # recalc level + modify heading
            level += self.heading_level_offset
            print(level)
            line = "#" * level + f" {heading}\n"
        
        assert level <= 6, "too deep"

        # counters
        # zero out subs
        for i, e in list(enumerate(self.heading_counters))[level:]:
            if e is not None:
                self.heading_counters[i] = 0

        if self.heading_counters[level-1] is not None:
            self.heading_counters[level-1] += 1
        
        if self.heading_counters[level-1] is not None:
            numbers = ".".join([str(n) for n in self.heading_counters[:level] if n is not None])
            if numbers:
                line = "#" * level + f" {numbers}&nbsp;&nbsp;&nbsp;<strong>{heading}</strong>\n"

        return line

    # execute a directive
    def handle_directive(self, line):
        """is magical"""
        m = re.match("^#([a-z]+)", line)
        if m:
            directive_key = m.group(1)
            if directive_key not in self.directives_map:
                self.pedantic_log_file(f"unknown directive '{directive_key}'")
                return line
            self.log_directive(line.removesuffix("\n"))
            directive = self.directives_map[directive_key]
            directive.handle(line.removeprefix(DIRECTIVE_CHAR), self)
            return ""
        
        else:
            self.pedantic_log_file("unreadable directive")

        return line

    # processes readable stream
    def process_stream(self, readable: TextIOWrapper):
        """works on stream"""

        # save state
        prev_input = self.input
        prev_heading_level_offset = self.heading_level_offset

        self.input = readable

        first_line = True

        # page header
        reading_page_header = None # states: None = don't care; True = start was found, now reading; False = read ended
        page_header_string = ""
        fire_target_chooser = True

        last_line = None
        for line in self.consume():
            last_line = line

            # first line header start handling
            if first_line:
                first_line = False

                if line.startswith(FRONTMATTER_SEPARATOR):
                    self.log_debug("page header started")
                    reading_page_header = True
                    continue # skip this line

            # header eating
            if reading_page_header == True:
                if line.startswith(FRONTMATTER_SEPARATOR):
                    reading_page_header = False
                    self.log_debug("page header ended")
                    
                    self.handle_frontmatter(page_header_string)
                    continue # skip this line
                page_header_string += line # eat
                continue

            if fire_target_chooser and self.target_chooser:
                fire_target_chooser = False
                self.target_chooser(self)

            self.feed(line)
        
        if last_line is not None and not last_line.endswith("\n"):
            self.pedantic_log_file("no new line at the end of file")

        self._stream_boundary_reset()

        # restore state
        self.heading_level_offset = prev_heading_level_offset
        self.input = prev_input

    # opens a file and processes it
    def process_file(self, filepath):
        """processes stream of give file path"""

        self.log_debug(f"processing '{filepath}'")

        initial_sections_count = len(self.sectionstack)

        if filepath == "-":
            sys.stdin.reconfigure(encoding='utf8')
            stream = sys.stdin
        else:
            assert os.path.isfile(filepath), f"file '{filepath}' does not exist"
            stream = open(filepath, mode='r', encoding="utf8")

        with stream as file:
            last_file = self.current_file
            last_line = self.current_file_line_number

            self.current_file = filepath
            #self.current_file_line_number (is set in process stream)
            self.filestack.append(filepath)

            self.process_stream(file)

            self.current_file = last_file
            self.current_file_line_number = last_line
            self.filestack.pop()
            self.fileset.add(filepath)

        if len(self.sectionstack) != initial_sections_count:
            self.log_warning(f"unended sections: {", ".join(f"'{s}'" for s in self.sectionstack)}")

    # reads a line from current file
    def consume(self) -> Generator[str, None, None]:
        """\"nom nom\", *consumes line cutely*"""
        
        self.current_file_line_number = 0
        # TODO: multiline fetch
        while line := self.input.readline():
            self.current_file_line_number += 1
            self.log_line("reading: " + repr(line))
            yield line

        self.current_file_line_number = None
        return None

    # adds line to be processed
    def feed(self, line: str):
        """*gulps cutely*, places a line to ouptut"""
        self.log_line("feeding: " + repr(line))

        assert line is not None
        line = self.process_line(line)
        assert line is not None
        self.log_line("writing: " + repr(line))
        self.output.write(line)

    # adds raw
    def feed_raw(self, line: str):
        """shoving mechanism"""
        assert line is not None
        self.log_line("writing raw: " + repr(line))
        self.output.write(line)

    # replaces variables with their values
    def handle_variables(self, body: str, vrbls: dict[str, str]) -> str:
        """put vars"""
        self.log_line("body for variables handling: " + repr(body))
        
        if not vrbls or not body:
            return body

        def place_variable(match):
            variable_name = match.group(1) or match.group(2)

            # ignore case
            if variable_name in self.variable_ignore:
                self.log_debug("variable '{variable_name}' ignored")
                return match.group()
            
            modifier = match.group(3)

            self.log_debug(f"handle variable '{variable_name}'{f" (format: {modifier})" if modifier else ""}")

            if variable_name not in vrbls:
                raise BuildError(f"variable '{variable_name}' is not defined")

            value = vrbls[variable_name]

            if modifier:
                self.assert_that(modifier in self.format_modifiers, f"unknown format modifier '{modifier}'")
                value = self.format_modifiers[modifier](value)

            return value

        # for now all modifiers are lowercase
        # fixme: merge subs
        result = re.sub(rf'(?<!{REGEX_ESCAPE_CHAR})' + _variable_pattern, place_variable, body)
        
        # escaping variable
        result = re.sub(rf'{REGEX_ESCAPE_CHAR}({_variable_pattern})', r'\1', result)

        return result

    # handles macros on line
    def handle_macros(self, line) -> str:
        """put macros"""
        self.log_line("line for macros handling: " + repr(line))

        if not line:
            return line

        # fully handles a macro
        def place_macro(macro_name: str, macro_args: str):
            self.log_debug(f"handle macro '{macro_name}{macro_args if macro_args else ''}'")

            if not macro_name in self.macros:
                raise BuildError(f"macro '{macro_name}' not defined")

            m = self.macros[macro_name]
            body = m.body
            action = m.action

            try:
                assert bool(m.params) == bool(macro_args)

                args = [x.strip() for x in macro_args.removeprefix("(").removesuffix(")").split(MACRO_ARG_SEPARATOR)] if macro_args else None

                if args is not None and m.params is not None:
                    self.assert_that(len(args) == len(m.params), "invalid number of arguments given")

                # dynamic content fuckery
                if action: # call to action
                    assert body is None, "unusable body"
                    body = action(args, self)
                elif body is not None and m.params:
                    # clean and split args
                    to_pop = self.push_variable_ignore(list(self.variables.keys()))
                    body = self.handle_variables(body, dict(zip(m.params, args)))
                    self.pop_variable_ignore(to_pop)

                assert body is not None, f"macro '{macro_name}' is hella sus"

                processed = ""
                for body_line in body.splitlines(keepends=True):
                    processed += self.process_line(body_line)

                return processed
                
            except:
                self.log_file_error(f"during '{macro_name}' macro expansion an error occurred")
                raise

        # TODO: kwargs
        # fixme: merge subs
        result = re.sub(rf'(?<!{REGEX_ESCAPE_CHAR})' + _macro_pattern, lambda m: place_macro(m.group(1), m.group(2)), line)
        # file context not possible due to relative paths
        
        # escaping macros
        result = re.sub(rf'{REGEX_ESCAPE_CHAR}({_macro_pattern})', r'\1', result)

        return result

    def handle_frontmatter(self, page_header: str):
        assert not self.metadata, "wtf dog"
        
        self.log_debug("parsing frontmatter")

        yaml_data = yaml.safe_load(page_header)
        self.metadata = Metadata()
        self.metadata.title = yaml_data.get("title")
        self.metadata.author = yaml_data.get("author")
        
        self.metadata.targets = Target.parse_multiple(yaml_data)
        if self.metadata.targets:
            self.log_debug("targets:\n" + pprint.pformat(self.metadata.targets))

    def activate_target(self, target: Target):
        self.log_debug(f"active target: {pprint.pformat(target)}")
        if target.defines:
            self.log_debug("using target defines: " + ", ".join([f"'{v}'" for v in target.defines]))
            for d in target.defines:
                k, m = Macro.from_str(d)
                self.macros[k] = m

    # TODO: retarded
    def push_variable_ignore(self, ignore: list[str]) -> int:
        self.variable_ignore.extend(ignore)
        return len(ignore)

    def pop_variable_ignore(self, count: int) -> list[str]:
        result = self.variable_ignore[-count:]
        self.variable_ignore = self.variable_ignore[:-count]
        return result

    # asserts

    def assert_match(self, m):
        """custom assert thingy"""
        if not m:
            raise MalformedError("malformed")

    def assert_file(self, file):
        """custom assert thingy"""
        if not os.path.isfile(file):
            raise BuildFileNotFoundError(f"file '{file}' does not exist")

    def assert_directory(self, directory):
        """custom assert thingy"""
        if not os.path.isdir(directory):
            raise BuildFileNotFoundError(f"directory '{directory}' does not exist")

    def assert_that(self, condition, msg=""):
        """custom assert thingy"""
        if not condition:
            raise BuildError(msg)

    # logging methods

    def _format_file_position(self):
        return f"{self.current_file}:{self.current_file_line_number}"

    def _format_file_msg(self, msg):
        return f"- {self._format_file_position()}: {msg}"

    def log_debug(self, msg: str):
        """engine log"""
        log_debug(f"[eng] {msg}")

    def log_line(self, msg: str):
        """high debug thingy"""
        if PER_LINE_VERBOSITY:
            self.log_debug(f"l: {msg}")

    def log_directive(self, msg: str):
        """engine log"""
        log_directive(f"[eng] {msg}")

    def log_info(self, msg: str):
        """engine log"""
        log_info(f"[eng] {msg}")

    def log_error(self, msg: str):
        """engine log"""
        log_error(f"[eng] {msg}")

    def log_warning(self, msg: str):
        """engine log"""
        log_warning(f"[eng] {msg}")

    def log_file_error(self, msg: str):
        """engine log"""
        self.log_error(self._format_file_msg(msg))

    def log_file_warning(self, msg: str):
        """engine log"""
        self.log_warning(self._format_file_msg(msg))

    def pedantic_log(self, msg: str):
        """engine log"""
        if self.pedantic:
            self.log_warning(f"ped: {msg}")

    def pedantic_log_file(self, msg: str):
        """engine log"""
        self.pedantic_log(self._format_file_msg(msg))

    def _stream_boundary_reset(self):
        pass
