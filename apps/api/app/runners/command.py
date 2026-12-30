"""Command rendering utility for job execution."""

from __future__ import annotations

import shlex
from pathlib import Path
from string import Template


class CommandRenderError(Exception):
    """Raised when a command template cannot be fully resolved."""


def render_command_template(
    template: str,
    inputs: dict,
    workdir: Path,
) -> list[str]:
    """Render a command template into an argument list, without a shell.

    The template is split with :func:`shlex.split` first, then each word's
    ``${name}`` placeholders are filled in from ``inputs`` and ``workdir``. So
    an input's value always stays inside its word: spaces, quotes, ``--``
    options or ``$(...)`` in a value cannot split it or add arguments.

    Parameters
    ----------
    template:
        A shell-style command string with ``${var}`` placeholders.
        Example: ``"python -m mytool --input ${input_file} --output ${workdir}/result.txt"``
    inputs:
        Dictionary of user-provided input variables to substitute.
    workdir:
        The working directory path; available as ``${workdir}`` in the template.

    Raises
    ------
    CommandRenderError
        If the template names a placeholder that has no value.
    """
    variables = {key: str(value) for key, value in {**inputs, "workdir": workdir}.items()}
    try:
        words = shlex.split(template)
    except ValueError as exc:
        raise CommandRenderError(f"The command template cannot be split: {exc}") from None

    unresolved: set[str] = set()
    for word in words:
        for _, named, braced, _ in Template.pattern.findall(word):
            name = named or braced
            if name and name not in variables:
                unresolved.add(name)
    if unresolved:
        raise CommandRenderError(f"Unresolved template variables: {', '.join(sorted(unresolved))}")

    # One pass per word: a value that looks like a placeholder stays as it is.
    return [Template(word).safe_substitute(variables) for word in words]


def inputs_as_options(inputs: dict) -> list[str]:
    """A job's inputs as command-line options: ``--name value``; ``True`` is a bare
    flag; ``False`` and ``None`` are left out; a list repeats the option."""
    args: list[str] = []
    for name, value in inputs.items():
        option = f"--{name}"
        if value is None or value is False:
            continue
        if value is True:
            args.append(option)
        elif isinstance(value, list):
            for item in value:
                args += [option, str(item)]
        else:
            args += [option, str(value)]
    return args
