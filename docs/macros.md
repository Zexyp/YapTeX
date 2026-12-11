-# Using macros

To evaluate a macro (expand it) use `?`.
```md
\?MACRO
```

You can also pass in arguments to make it even more dynamic!
```md
\#define GREET(NAME; LASTNAME) Hello \%NAME \%LASTNAME!

\?GREET(Bingus; Dingus)
```

For multiline ones escape the new line.
```md
\#define GIB_LIST \
- A\
- B\
- C

\?GIB_LIST
```

Other directives can be consumed by macro.
```md
\#set NUMBER 1
\#define NUMBER_ME(\%TEXT) \%TEXT \%NUMBER\
\#inc NUMBER

\?NUMBER_ME(Banana)
```

You can also remove defines.
```md
\#undef HELLO
```

#region "Special macros"

You can use some special predefined variables.
- `__FILE__`: current file
- `__LINE__`: current line
- `__TIME__`: time of build
- `__DATE__`: date of build
- `__TIMESTAMP__`: timestamp of build
- `sizeof(<Text>)`: gives number of characters that make up a given text

#endregion
