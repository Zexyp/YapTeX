<!--
#define DECLARE_DIRECTIVE(NAME) #region "%{NAME:esc}"
#define DECLARE_END_DIRECTIVE #endregion\
---\

#define TODO(MSG) ***TODO:** %MSG*\
#warning "TODO: %{MSG:esc}"
-->

#region "YapTeX"
#include "badges.md"

**YapTeX** is a **Markdown** and <ins>plain text</ins> <sup>state of the shitpost</sup> preprocessor.\
It's the very *cool* and simply overcomplicated solution.

#region "Features"
- Build targets
    - Markdown
    - HTML
    - PDF
- Cross-platform (**WallHoles**, **Penguins**, and that inconsitent **HalfEatenAppleOS™**!)
- Only pip dependencies
- Macros and variables
- Customization
- Font management
#endregion

#region "Usage"
Usual markdown headers are not considered as directives.
When using directives the `#` symbol must be the first symbol of the line.
If you want to start your line with directive-like entry, you will have to escape the special char by using a backslash (e.g. `\#`).
Similarly, variables and macros can be escaped.

#include "cli.md"

#region "Basic Directives"
#include "directives/inclusion.md"
#include "directives/region.md"
#include "directives/pagebreak.md"
#endregion

#region "Macros"
#include "directives/define.md"
#include "macros.md"
#endregion

#region "Variables"
#include "directives/varops.md"
#include "variables.md"
#endregion

#region "Advanced Directives"
#include "directives/copy.md"
#include "directives/ifs.md"
#include "directives/messages.md"
#endregion

#include "rargs.md"

#include "installation.md"
#include "develop.md"

#endregion

---

> [!WARNING]
> Using YapTeX may result in:
> - High blood pressure
> - Existential crises
> - Nightmares

*This document was built using YapTeX*
