#region "Using Variables"
Varibles can be placed anywhere using the `%` symbol as a prefix.
```md
\%HELLO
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

#set HELLO "C:/Users/faFa/je \"cYp\"?.txt"

```md
\%{HELLO:l} -> %{HELLO:l}
\%{HELLO:u} -> %{HELLO:u}
\%{HELLO:t} -> %{HELLO:t}

\%{HELLO:bn} -> %{HELLO:bn}
\%{HELLO:dn} -> %{HELLO:dn}

\%{HELLO:html} -> %{HELLO:html}
\%{HELLO:slug} -> %{HELLO:slug}
\%{HELLO:esc}  -> %{HELLO:esc}
```

#endregion
#endregion
