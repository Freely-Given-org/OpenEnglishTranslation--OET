# SPDX-License-Identifier: MPL-2.0
"""2026-10-31: preserve books when only generated build remarks have changed."""
from pathlib import Path
import re


# Match only the complete machine-generated remark formats, in the header.
# Keep source/licence remarks, ESFM format versions and word-table declarations.
BUILD_REMARK = re.compile(
    r'\\rem (?:ESFM|USFM) file (?:(?:originally )?created '
    r'[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2} by \S+ v\S+'
    r'|edited by ScriptedBibleEditor v\S+ using .+)')


def content_without_build_remarks(text: str) -> str:
    """Keep every other byte of decoded text, including line endings."""
    lines = []
    in_header = True
    for line in text.splitlines(keepends=True):
        if line.startswith(('\\c ', '\\v ')):
            in_header = False
        if in_header and BUILD_REMARK.fullmatch(line.rstrip('\r\n')):
            continue
        lines.append(line)
    return ''.join(lines)


def write_esfm_if_changed(path: Path, text: str) -> bool:
    """Write a new/changed book; leave an equivalent existing file untouched."""
    try:
        previous = path.read_bytes().decode('utf-8')
    except FileNotFoundError:
        previous = None
    if previous is not None and content_without_build_remarks(previous) == content_without_build_remarks(text):
        return False
    path.write_bytes(text.encode('utf-8'))
    return True
