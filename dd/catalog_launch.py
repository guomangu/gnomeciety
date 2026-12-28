"""Resolve a local desktop entry. No client arguments or shell expansion."""
import os
import re

from gi.repository import Gio, GLib

_SHELLS = frozenset(("sh", "bash", "dash", "zsh", "fish", "ksh", "csh", "tcsh",
                     "ash", "mksh", "pwsh", "xonsh", "nu"))
_RESERVED = frozenset("'\\><~|&;$*?#()`")


def _check(ok):
    if not ok:
        raise ValueError("UNSUPPORTED_APP")


def _tokens(line):
    # Gio already decoded the desktop file's first level of escaping.
    _check(line and not any(c in line for c in "\r\n\0"))
    pos = 0
    while pos < len(line):
        if line[pos] == " ":
            pos += 1
            continue
        quoted = line[pos] == '"'
        pos += int(quoted)
        word = []
        while pos < len(line) and line[pos] != ('"' if quoted else " "):
            ch = line[pos]
            if not quoted:
                _check(ch not in _RESERVED and ch not in '"\t')
            elif ch == "\\":
                pos += 1
                _check(pos < len(line) and line[pos] in '"`$\\')
                ch = line[pos]
            else:
                _check(ch not in "`$")
            word.append(ch)
            pos += 1
        if quoted:
            _check(pos < len(line))
            pos += 1
            _check(pos == len(line) or line[pos] == " ")
        yield "".join(word), quoted


def _arguments(entry):
    tokens = iter(_tokens(entry.get_string("Exec")))
    program, _ = next(tokens, ("", False))
    _check(program and "=" not in program and "%" not in program
           and ("/" not in program or os.path.isabs(program)))
    argv = [program]
    file_code = False
    for word, quoted in tokens:
        if quoted:
            _check("%" not in word.replace("%%", ""))
        if word in ("%F", "%U", "%f", "%u"):
            _check(not file_code)
            file_code = True
            continue
        if word == "%i":
            icon = entry.get_string("Icon")
            if icon:
                argv.extend(["--icon", icon])
            continue

        def expand(match):
            nonlocal file_code
            code = match.group()
            if code in ("%f", "%u"):
                _check(not file_code)
                file_code = True
                return ""
            if code == "%c":
                return entry.get_name()
            if code == "%k":
                return entry.get_filename()
            if code in ("%d", "%D", "%n", "%N", "%v", "%m"):
                return ""
            _check(code == "%%")
            return "%"

        arg = re.sub(r"%.?", expand, word)
        if arg or not word:
            argv.append(arg)
    # Reject explicit shell wrappers, including env and flatpak --command=sh.
    for arg in argv:
        _check(os.path.basename(arg.removeprefix("--command=")) not in _SHELLS)
    if os.path.basename(program) == "env":
        _check(not any(a.startswith(("-S", "--split-string")) for a in argv[1:]))
    return argv


def resolve(app_id: str) -> tuple[list[str], str | None]:
    if (not isinstance(app_id, str) or len(app_id) > 256
            or not app_id.isprintable() or "/" in app_id or not app_id.endswith(".desktop")):
        raise ValueError("APP_NOT_FOUND")
    try:
        entry = Gio.DesktopAppInfo.new(app_id)
        if not entry or entry.get_is_hidden() or not entry.should_show():
            raise ValueError("APP_NOT_FOUND")
        _check(entry.get_string("Type") == "Application" and not entry.get_boolean("Terminal"))
        cwd = entry.get_string("Path") or None
        _check(not cwd or (os.path.isabs(cwd) and os.path.isdir(cwd)))
        return _arguments(entry), cwd
    except TypeError:  # PyGObject maps a NULL constructor result to TypeError.
        raise ValueError("APP_NOT_FOUND") from None
    except GLib.Error:
        raise ValueError("UNSUPPORTED_APP") from None
