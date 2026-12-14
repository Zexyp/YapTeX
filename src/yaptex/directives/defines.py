"""define and undefine"""

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..engine import BuildEngine


from . import Directive
from ..structures import Macro
from ..utils import REGEX_IDENTIFIER, REGEX_MACRO_ARG_SEPARATOR, REGEX_MACRO_LINE_CONTINUE, MACRO_ARG_SEPARATOR, ESCAPE_CHAR, MACRO_LINE_CONTINUE

class DefineDirective(Directive):
    """macros, yaaay"""

    trigger_on = ["define"]

    # TODO: add elipsis (variable args)
    def handle(self, line, engine: 'BuildEngine'):
        pattern = rf'^define\s+({REGEX_IDENTIFIER})(\(\s*{REGEX_IDENTIFIER}\s*(?:{REGEX_MACRO_ARG_SEPARATOR}\s*{REGEX_IDENTIFIER}\s*)*\))?(?:\s*(.*?)({REGEX_MACRO_LINE_CONTINUE})?)?$'
        m = re.match(pattern, line)
        engine.assert_match(m)

        macro_name = m.group(1)
        macro_params = m.group(2)

        body_line = m.group(3)
        continue_next_line = m.group(4) is not None

        if macro_name in engine.macros:
            engine.assert_that(False, "redefinition")

        mac = Macro()
        mac.params = None
        mac.body = body_line
        mac.location = (engine.current_file, engine.current_file_line_number)

        if macro_params:
            mac.params = [x.strip() for x in macro_params.strip("()").split(MACRO_ARG_SEPARATOR)]

        def eat_macro():
            for body_line in engine.consume():
                body_line = body_line.rstrip()
                # consume line continuation
                if continue_next_line := body_line.endswith(MACRO_LINE_CONTINUE):
                    body_line = body_line.removesuffix(MACRO_LINE_CONTINUE)

                # allow leading spaces
                # FIXME: handle better, edge cases are evil
                if body_line.startswith(ESCAPE_CHAR):
                    body_line = body_line.removeprefix(ESCAPE_CHAR)
                else:
                    body_line = body_line.lstrip()

                mac.body += f"\n{body_line}"

                # escape the pain
                if not continue_next_line:
                    break
            else:
                engine.assert_that(False, "unended macro")

        if continue_next_line:
            eat_macro()

        engine.macros[macro_name] = mac


class UndefineDirective(Directive):
    """when you had enough of that"""
    trigger_on = ["undef"]

    def handle(self, line, engine):
        m = re.match(rf'^undef\s+({REGEX_IDENTIFIER})$', line)
        engine.assert_match(m)

        macro_name = m.group(1)

        if macro_name not in engine.macros:
            engine.assert_that(False, f"'{macro_name}' is not defined")

        del engine.macros[macro_name]
