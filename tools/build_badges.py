#!/usr/bin/env python3
"""Build the README badges: one SVG per result and one per source repository.

`badges/<ID>.svg` says what the registry currently holds for one Palomar ID:
`registered v<N>` for the newest active version, or `withdrawn` once every
version has been taken down. A badge for a version that a newer one replaced
would say "superseded", but a README badge names a result rather than a
version, and a result's badge always follows its newest active version, so no
ID-level badge ever says it.

`badges/repo/<owner>/<repo>.svg` is the same answer for a source repository:
the entry badge when the repository has one active result, `N entries` when it
has several, and `withdrawn` when every result registered from it has been
withdrawn. A result's repository is its stable registration identity, which
cannot change between versions: a renamed or moved repository registers a new
result, so each name keeps its own badge counting exactly the results
registered under that name. The repository is case-folded, as GitHub's is.

The SVG is static, self-contained and drawn here: no script, no external
reference and no third-party service. The layout is the familiar two-part
shields.io "flat" badge. Verdana advance widths are tabulated for exactly the
characters a badge can contain, and `textLength` pins the drawn width, so a
reader with a different font sees the same geometry.
"""

from __future__ import annotations

import pathlib
import re
from collections import defaultdict
from collections.abc import Iterable, Mapping
from html import escape
from typing import Any

import build_registration_lookups
import patch_surfaces

BADGE_PREFIX = "badges"
REPOSITORY_BADGE_PREFIX = f"{BADGE_PREFIX}/repo"
PALOMAR_ID_RE = re.compile(r"PALOMAR-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{6}")
LABEL = "Palomar"
# The site's own palette (PalomarWeb `assets/style.css`): `--muted` for the
# label, the link blue of the mark in `favicon.svg` for a registration, and
# `--warning` for a withdrawal. White text clears WCAG AA on all three.
LABEL_COLOR = "#555"
REGISTERED_COLOR = "#0000cc"
WITHDRAWN_COLOR = "#8b0000"
# Verdana at 11px, the face and size shields.io measures with. Only these
# characters can appear: the label, the three message forms, and digits.
VERDANA_11 = {
    " ": 3.87, "0": 7.0, "1": 7.0, "2": 7.0, "3": 7.0, "4": 7.0, "5": 7.0,
    "6": 7.0, "7": 7.0, "8": 7.0, "9": 7.0, "P": 7.32, "a": 6.66, "d": 6.85,
    "e": 6.63, "g": 6.85, "h": 6.96, "i": 3.01, "l": 3.01, "m": 10.7,
    "n": 6.96, "o": 6.68, "r": 4.69, "s": 5.73, "t": 4.33, "v": 6.51,
    "w": 8.99,
}
PADDING = 10


def _width(text: str) -> int:
    try:
        return round(sum(VERDANA_11[character] for character in text))
    except KeyError as error:
        raise ValueError(f"a badge cannot draw {text!r}") from error


def svg(message: str, color: str) -> bytes:
    """One two-part badge reading `Palomar | <message>`."""
    label_text = _width(LABEL)
    message_text = _width(message)
    left = label_text + PADDING
    right = message_text + PADDING
    total = left + right
    title = escape(f"{LABEL}: {message}")
    label = escape(LABEL)
    body = escape(message)
    # Text is drawn at ten times its size and scaled down, as shields does, so
    # that half-pixel centres stay exact in integer coordinates.
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total}" height="20" '
        f'role="img" aria-label="{title}">'
        f"<title>{title}</title>"
        '<linearGradient id="s" x2="0" y2="100%">'
        '<stop offset="0" stop-color="#bbb" stop-opacity=".1"/>'
        '<stop offset="1" stop-opacity=".1"/></linearGradient>'
        f'<clipPath id="r"><rect width="{total}" height="20" rx="3" fill="#fff"/></clipPath>'
        '<g clip-path="url(#r)">'
        f'<rect width="{left}" height="20" fill="{LABEL_COLOR}"/>'
        f'<rect x="{left}" width="{right}" height="20" fill="{color}"/>'
        f'<rect width="{total}" height="20" fill="url(#s)"/></g>'
        '<g fill="#fff" text-anchor="middle" '
        'font-family="Verdana,Geneva,DejaVu Sans,sans-serif" '
        'text-rendering="geometricPrecision" font-size="110">'
        f'<text aria-hidden="true" x="{left * 5}" y="150" fill="#010101" '
        f'fill-opacity=".3" transform="scale(.1)" textLength="{label_text * 10}">{label}</text>'
        f'<text x="{left * 5}" y="140" transform="scale(.1)" '
        f'textLength="{label_text * 10}">{label}</text>'
        f'<text aria-hidden="true" x="{left * 10 + right * 5}" y="150" fill="#010101" '
        f'fill-opacity=".3" transform="scale(.1)" textLength="{message_text * 10}">{body}</text>'
        f'<text x="{left * 10 + right * 5}" y="140" transform="scale(.1)" '
        f'textLength="{message_text * 10}">{body}</text>'
        "</g></svg>\n"
    ).encode("utf-8")


def entry_message(active_versions: Iterable[int]) -> tuple[str, str]:
    """What one result's badge says, given the versions being served."""
    versions = [int(version) for version in active_versions]
    if any(version < 1 for version in versions):
        raise ValueError("a badge version must be positive")
    if not versions:
        return "withdrawn", WITHDRAWN_COLOR
    return f"registered v{max(versions)}", REGISTERED_COLOR


def repository_message(
    results: int, only: Iterable[int] | None = None
) -> tuple[str, str]:
    """What a repository's badge says.

    `results` is how many of its results are active; with exactly one, `only`
    is that result's active versions, and the badge is that result's badge.
    """
    if results == 1:
        if only is None:
            raise ValueError("a one-result repository badge needs that result's versions")
        return entry_message(only)
    if results == 0:
        return "withdrawn", WITHDRAWN_COLOR
    if results < 0:
        raise ValueError("a repository cannot hold a negative number of results")
    return f"{results} entries", REGISTERED_COLOR


def entry_path(identifier: str) -> str:
    if PALOMAR_ID_RE.fullmatch(identifier) is None:
        raise ValueError("badge identifier is malformed")
    return f"{BADGE_PREFIX}/{identifier}.svg"


def repository_path(repository: str) -> str:
    """Beside the repository lookup, with the same validated grammar."""
    lookup = build_registration_lookups.repository_path(repository)
    owner_and_name = lookup[len(build_registration_lookups.REPOSITORY_PREFIX) + 1 : -len(".json")]
    return f"{REPOSITORY_BADGE_PREFIX}/{owner_and_name}.svg"


def _write(output: pathlib.Path, relative: str, content: bytes) -> None:
    target = output / relative
    if not target.resolve().is_relative_to(output.resolve()):
        raise ValueError(f"refusing to write a badge outside its output: {relative}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)


def write_entry(output: pathlib.Path, identifier: str, active_versions: Iterable[int]) -> None:
    _write(output, entry_path(identifier), svg(*entry_message(active_versions)))


def write_repository(
    output: pathlib.Path,
    repository: str,
    results: int,
    only: Iterable[int] | None = None,
) -> None:
    _write(output, repository_path(repository), svg(*repository_message(results, only)))


def build(
    output: pathlib.Path,
    results: Iterable[Mapping[str, Any]],
    active_versions: Mapping[str, Iterable[int]],
) -> None:
    """Every badge, from every result the database holds.

    Seeded from every result, withdrawn ones included, so a badge already in
    somebody's README says "withdrawn" rather than breaking.
    """
    by_repository: dict[str, dict[str, list[int]]] = defaultdict(dict)
    for result in results:
        identifier = str(result.get("id"))
        identity = result.get("identity")
        repository = identity.get("source_repository") if isinstance(identity, Mapping) else None
        if not isinstance(repository, str):
            raise ValueError(f"{identifier}: registration identity is malformed")
        versions = [int(version) for version in active_versions.get(identifier, [])]
        write_entry(output, identifier, versions)
        members = by_repository[repository]
        if versions:
            members[identifier] = versions
    for repository, members in sorted(by_repository.items()):
        only = next(iter(members.values())) if len(members) == 1 else None
        write_repository(output, repository, len(members), only)


def patch(
    output: pathlib.Path,
    prior: pathlib.Path,
    touched: Iterable[tuple[str, str, Iterable[int]]],
) -> None:
    """Rewrite the badges of the results an accepted release touched.

    `touched` is `(id, repository, active versions)` for each. The repository
    lookup this release has already patched (or, if it did not need to, the
    served one) says how many results the repository holds; when that is one,
    it is necessarily a touched result, because an accepted release adds and
    never withdraws.
    """
    by_repository: dict[str, dict[str, list[int]]] = defaultdict(dict)
    for identifier, repository, versions in touched:
        listed = [int(version) for version in versions]
        write_entry(output, identifier, listed)
        by_repository[repository][identifier] = listed
    for repository, members in sorted(by_repository.items()):
        relative = build_registration_lookups.repository_path(repository)
        source = output if (output / relative).is_file() else prior
        total, rows = build_registration_lookups._prior_repository(source, repository)
        only = None
        if total == 1:
            identifier = str(rows[0]["id"])
            if identifier not in members:
                raise patch_surfaces.Rebuild(
                    f"{relative} names a result this release did not touch"
                )
            only = members[identifier]
        write_repository(output, repository, total, only)
