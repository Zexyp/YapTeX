<!--
-->

# YapTeX
![](https://img.shields.io/badge/quality-ass-brightgreen.svg?style=flat-square)
![](https://img.shields.io/badge/code%20style-freestyle-323232?style=flat-square)
![](https://img.shields.io/github/actions/workflow/status/Zexyp/YapTeX/tests.yml?label=tests&style=flat-square)

**YapTeX** is a **Markdown** and <ins>plain text</ins> <sup>state of the shitpost</sup> preprocessor.\
It's the very *cool* and simply overcomplicated solution.

## Features
- Build targets
    - Markdown
    - HTML
    - PDF
- Cross-platform (**WallHoles**, **Penguins**, and that inconsitent **HalfEatenAppleOS™**!)
- Only pip dependencies
- Macros and variables
- Customization
- Font management

## Usage
Usual markdown headers are not considered as directives.
When using directives the `#` symbol must be the first symbol of the line.
If you want to start your line with directive-like entry, you will have to escape the special char by using a backslash (e.g. `\#`).
Similarly, variables and macros can be escaped.

### CLI
#### Building a document
You can ivoke the installed module simply by running a command in terminal.
```sh
yaptex <input-file>
```

For more info use help flag:
```sh
yaptex -h
```

`rargs` are renderer arguments.
Each of them have identifier of the renderer they belong to as a prefix.
Value is speciefied after an equls sign and you can separate them with a semicolon like so: `id:arg1=value;id:arg2=other`

Example to tell html renderer to use *Roboto* as font family for body of the output document.
```sh
yaptex <input-file> --target html --rargs "html:font_family=Roboto"
```

> [!NOTE]
> **HTML** renderer is used as a middle step when targeting **PDF**.

#### Fonts
You can download more fonts from **Google Fonts** using the following command.
```sh
yaptex-font pull <font-family>
```

To see all installed fonts use:
```sh
yaptex-font list
```

### Basic Directives
#### `#include "<filepath>"`


Includes another file.
```md
#include "some/other/file.md"
```

---


#### `#embed "<filepath>"`


Includes another file raw without processing it.
```md
#embed "some/other/file.txt"
```

---

#### `#region "<name>"`


Creates a section. Sections are converted into headers with regard to depth.
You of course must end it.
```md
#region "Hello"
Wolrd
#endregion
```

If you want to dynamically select the current depth of a title you can use `-#`
```md
-# Hello
```

---

#### `#pagebreak`


Insert page breaking feature.
```md
#pagebreak
```

---


### Macros
#### `#define <NAME>[(<ARG>...)]`


Using this directive you can create macros.
```md
#define MACRO Hello World!
```


```md
#define HELLO(%NAME) Hello %NAME!
```

---

#### Using macros

To evaluate a macro (expand it) use `?`.
```md
?MACRO
```

You can also pass in arguments to make it even more dynamic!
```md
#define GREET(NAME; LASTNAME) Hello %NAME %LASTNAME!

?GREET(Bingus; Dingus)
```

For multiline ones escape the new line.
```md
#define GIB_LIST \
- A\
- B\
- C

?GIB_LIST
```

Other directives can be consumed by macro.
```md
#set NUMBER 1
#define NUMBER_ME(%TEXT) %TEXT %NUMBER\
#inc NUMBER

?NUMBER_ME(Banana)
```

You can also remove defines.
```md
#undef HELLO
```

#### Special macros

You can use some special predefined variables.
- `__FILE__`: current file
- `__LINE__`: current line
- `__TIME__`: time of build
- `__DATE__`: date of build
- `__TIMESTAMP__`: timestamp of build
- `sizeof(<Text>)`: gives number of characters that make up a given text


### Variables
#### `#set <VARIABLE> {"<value>",<number>}`


Sets a custom variable
```md
#set NUMERIC_VAR 0
#set NUMERIC_VAR=0
#set NUMERIC_VAR = 0

#set TEXT_VAR "text"
#set TEXT_VAR="text"
#set TEXT_VAR = "text"
```

---


#### `#inc <VARIABLE> [by]`


Increments a given variable by specified amount (default is 1).
```md
#inc HELLO_VAR 1
```

---


#### `#dec <VARIABLE> [by]`


Decrements a given variable by specified amount (default is 1).
```md
#dec HELLO_VAR 1
```

---

#### Using Variables
Varibles can be placed anywhere using the `%` symbol as a prefix.
```md
%HELLO
```

There are multiple variable formatting options while pasting. You can access them by prefixing the prefix symbol.
- Basic
    - `l`: convert to lower case
    - `u`: convert to upper case
    - `t`: convert to title case
- Files
    - `bn`: filepath basename
    - `dn`: filepath dirname
- Special
    - `html`: html escape given value
    - `slug`: slufify
    - `esc`: escape special characters (eg. `"`)


```md
%{HELLO:l} -> c:/users/fafa/je "cyp"?.txt
%{HELLO:u} -> C:/USERS/FAFA/JE "CYP"?.TXT
%{HELLO:t} -> C:/Users/Fafa/Je "Cyp"?.Txt

%{HELLO:bn} -> je "cYp"?.txt
%{HELLO:dn} -> C:/Users/faFa

%{HELLO:html} -> C:/Users/faFa/je &quot;cYp&quot;?.txt
%{HELLO:slug} -> cusersfafaje-cyptxt
%{HELLO:esc}  -> C:/Users/faFa/je \"cYp\"?.txt
```


## Advanced Directives
### `#copy "<what>" "<where>"`


Copies a given file into directory that is relative to output directory. Mostly used for asset management.
```md
#copy "images/memisek.jpg" "assets"
```

---

### `#if <VARIABLE>`

Includes content if variable is defined and isn't empty (or not zero). Also needs to be ended like other block directives.
```md
#if HELLO
HELLO set
#elif BYE
BYE set
#else
I have no idea what's going on...
#endif
```

---


### `#ifdef <DEFINE>`


Includes content if defined and not empty (or not zero).
Needs end directive like other block directives.
```md
#ifdef HELLO
HELLO set
#elifdef BYE
BYE set
#else
I have no idea what's going on...
#endif
```

Also `#ifndef` and `#elifndef` can be used with inverted evaluation.
Some boolean operator can be used.
```md
#ifdef HELLO && BYE
What's going on
#endif

#ifndef HELLO || BYE
Nothing is defined :(
#endif
```

---

### `#warning "<message>"`


Prints a message while building.
```md
#warning "We are doing number of cool things..."
```

---


### `#error "<message>"`


Prints a message and stops the build.
```md
#error "Whoops..."
```

---


## List of available rargs

> ![IMPORTANT]
> Rendering pipeline is currently being reworked...

### html
- `html:font_family`
- `html:font_family_code`
- `html:code_style`

### md
- `md:flavor` or `md:dialect` or `md:variant`

## Installation
***TODO:** installation*


### Dependencies
#### xhtml2pdf
##### Linux
You may need to install some dependencies
```sh
sudo apt install pkg-config libcairo2-dev
sudo apt install python3-dev
```

### Extension
You can build the [**Yapper**](yapper/README.md) extension VSIX file for **Visual Studio Code** using the default commands.
```sh
npm install
```
```sh
npx vsce package
```

## Develop
***TODO:** add tags on syntax changes*


### Scripts
Run all scripts from project directory.
- `apply` - installs all requirements, builds and installs package as editable
- `build-readme` - generates `README.md` from docs
- `run-tests` - invokes `unittest` and `pylint`

### Tests
To run tests use `unittest` from project directory.
```sh
python -m unittest
```

If you're feeling fancy try `pylint` (also from project directory).
```sh
pylint src/yaptex/**/*.py
```

### Code Style
Notes based on pylint yap:
- If the *docstring* is not needed fill it with some yap (best is to use something thematic).
- "Too few public methods" indicates that the file or mechanism might be too clean. There is no point in making it more stupid.
- Pylint is non-deterministic.


---

> [!WARNING]
> Using YapTeX may result in:
> - High blood pressure
> - Existential crises
> - Nightmares

*This document was built using YapTeX*
