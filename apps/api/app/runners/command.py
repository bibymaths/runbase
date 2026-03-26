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
    """Render a command template string into a split argument list.

    Uses Python's :class:`string.Template` with ``safe_substitute``
    to replace ``${variable}`` placeholders from the combined inputs
    and built-in variables (``workdir``).

    Parameters
    ----------
    template:
        A shell-style command string with ``${var}`` placeholders.
        Example: ``"python -m mytool --input ${input_file} --output ${workdir}/result.txt"``
    inputs:
        Dictionary of user-provided input variables to substitute.
    workdir:
        The working directory path; available as ``${workdir}`` in the template.

    Returns
    -------
    list[str]
        The command split via :func:`shlex.split`.

    Raises
    ------
    CommandRenderError
        If unresolved ``${…}`` placeholders remain after substitution.
    """
    variables = {**inputs, "workdir": str(workdir)}

    tmpl = Template(template)
    rendered = tmpl.safe_substitute(variables)

    # Check for unresolved placeholders (${...} that weren't substituted)
    remaining = Template.pattern.findall(rendered)
    # Template.pattern groups: (escaped, named, braced, invalid)
    unresolved = []
    for match in remaining:
        _, named, braced, _ = match
        name = named or braced
        if name:
            unresolved.append(name)

    if unresolved:
        raise CommandRenderError(
            f"Unresolved template variables: {', '.join(sorted(set(unresolved)))}"
        )

    return shlex.split(rendered)
