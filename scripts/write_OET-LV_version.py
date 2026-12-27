#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Write stable, manually versioned OET-LV resource manifests.

CHANGELOG:
    2026-11-05 Record release versions, content fingerprints and local build inputs.
    2026-11-30 Fingerprint the sources actually read: Macula Hebrew nodes, Macula Greek SBLGNT,
               the current CNTR lemma export, and the Theographic verse data.
    2026-12-28 Find the third-party sources in ExternalPrograms/ (moved from Forked/).
"""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import tomllib

from oet_esfm_output import content_without_build_remarks

PROGRAM_VERSION = '1.0.2'
FOLDERS = {'OT': 'auto_edited_OT_ESFM', 'NT': 'auto_edited_VLT_ESFM',
           'DC': 'auto_edited_DC_ESFM', 'names': ''}
TABLES = {
    'OT': ['OET-LV_OT_word_table.tsv', 'OET-LV_OT_morpheme_table.tsv', 'OET-LV_OT_lemma_table.tsv'],
    'NT': ['OET-LV_NT_word_table.tsv'], 'DC': ['OET-LV_DC_word_table.tsv'],
    'names': ['OET-LV_names_table.tsv'],
}
SCRIPTS = {
    'OT': ['convert_OSHB_XML_to_TSV.py', 'prepare_OSHB_for_glossing.py',
           'convert_ClearMaculaOT_to_our_TSV.py', 'apply_Clear_Macula_OT_glosses.py',
           'add_tags_to_OT_word_table.py', 'extract_glossed_OSHB_OT_to_ESFM.py',
           'hebrew_gloss_order.py', 'hebrew_word_alignment.py', 'word_sequence_alignment.py',
           'ot_gloss_fallbacks.py', 'theographic.py', 'oet_esfm_output.py'],
    'NT': ['extract_VLT_NT_to_ESFM.py', 'convert_BibTags_USFM_to_TSV.py',
           'convert_ClearMaculaNT_to_TSV.py', 'add_tags_to_NT_word_table.py',
           'greek_word_alignment.py', 'word_sequence_alignment.py', 'theographic.py', 'oet_esfm_output.py'],
    'DC': ['build_OET-LV_DC.py'], 'names': ['create_OET-LV_TSV_name_table.py'],
}
# The files the build scripts actually read (keep in step with the makefile).
THEOGRAPHIC_VERSES = 'outsideSources/TheographicBibleData/derivedFiles/normalised_Verses.json'
# Other people's repositories are kept outside FreelyGiven/ (but local paths don't belong in the published manifests).
EXTERNAL_PROGRAMS_PARENT = Path('/mnt/SSDs/Programming/')
SOURCE_REPOS = {
    'OT': {'ExternalPrograms/OS-morphhb': ['wlc/*.xml'], 'ExternalPrograms/macula-hebrew': ['WLC/nodes/*.xml'],
           'Bible_speaker_identification': [THEOGRAPHIC_VERSES]},
    'NT': {'CNTR-GNT': ['sourceExports/lemma_202602090922.csv', 'sourceExports/book.csv',
                        'sourceExports/collation.csv', 'sourceExports/word.csv'],
           'ExternalPrograms/macula-greek': ['SBLGNT/lowfat/*.xml'], 'ExternalPrograms/bibletags-usfm': ['usfm/ugnt/*.usfm'],
           'Bible_speaker_identification': [THEOGRAPHIC_VERSES]},
    'DC': {}, 'names': {},
}


def file_sha256(path, *, esfm_content=False):
    if esfm_content:
        text = content_without_build_remarks(path.read_bytes().decode('utf-8'))
        return hashlib.sha256(text.encode('utf-8')).hexdigest()
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def file_record(path):
    """Identify local inputs without importing/executing build scripts."""
    if not path.is_file():
        return {'available': False}
    record = {'sha256': file_sha256(path)}
    if path.suffix == '.py':
        for statement in ast.parse(path.read_text(encoding='utf-8-sig')).body:
            if isinstance(statement, ast.Assign) and any(
                    isinstance(t, ast.Name) and t.id == 'PROGRAM_VERSION' for t in statement.targets):
                if isinstance(statement.value, ast.Constant) and isinstance(statement.value.value, str):
                    record['version'] = statement.value.value
    return record


def fingerprint(files):
    return hashlib.sha256(json.dumps(files, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()


def source_revision(path, patterns):
    """Identify the selected bytes, even in edited checkouts or source archives."""
    files = {p.relative_to(path).as_posix(): file_sha256(p)
             for pattern in patterns for p in sorted(path.glob(pattern)) if p.is_file()}
    result = {'patterns': patterns, 'input_file_count': len(files),
              'input_sha256': fingerprint(files) if files else None}
    # Some CNTR exports are symlinks to explicitly versioned snapshots.
    selected = {name: (path/name).resolve().name for name in files if (path/name).is_symlink()}
    if selected:
        result['selected_snapshots'] = selected
    try:
        toplevel, revision = subprocess.run(['git', '-C', str(path), 'rev-parse', '--show-toplevel', 'HEAD'],
                                  capture_output=True, text=True, check=True).stdout.splitlines()
        if Path(toplevel).resolve() == path.resolve():
            result['checkout_commit'] = revision
    except (OSError, subprocess.CalledProcessError):
        pass # A plain source directory can still have an exact content fingerprint.
    return result


def source_repo_path(root, name):
    return (EXTERNAL_PROGRAMS_PARENT if name.startswith('ExternalPrograms/') else root.parent)/name


def build_inputs(root, group, editor):
    scripts = root/'scripts'
    result = {'scripts': {name: file_record(scripts/name) for name in SCRIPTS[group]},
              'source_repositories': {name: source_revision(source_repo_path(root, name), patterns)
                                      for name, patterns in SOURCE_REPOS[group].items()}}
    tools = {}
    for name, relative, section in (
        ('BibleOrgSys', 'BibleOrgSys/pyproject.toml', 'project'),
        ('BibleTransliterations', 'BibleTransliterations/Rust/Cargo.toml', 'package'),
    ):
        if group == 'DC' and name == 'BibleOrgSys':
            continue
        path = root.parent/relative
        if path.is_file():
            with path.open('rb') as stream:
                tools[name] = {'version': tomllib.load(stream)[section]['version'],
                               'version_source': relative}
    if group != 'names' and editor is not None:
        version = subprocess.run([str(editor.resolve()), '--version'], check=True,
                                 capture_output=True, text=True).stdout.strip()
        tools['ScriptedBibleEditor'] = {'version': version.rsplit(' ', 1)[-1], 'sha256': file_sha256(editor)}
    result['tools'] = tools
    if group == 'names':
        inputs = [scripts/'ScriptedOTUpdates/restoreNames.commandTable.tsv',
                  scripts/'ScriptedVLTUpdates/OTNames.commandTable.tsv',
                  scripts/'ScriptedVLTUpdates/NTNames.commandTable.tsv',
                  root.parent/'BibleTransliterations/sourceTables/Hebrew.tsv',
                  root.parent/'BibleTransliterations/sourceTables/Greek.tsv',
                  root/'derivedTexts/auto_edited_DC_ESFM/OET-LV_DC_word_table.tsv']
    else:
        folder = scripts/('ScriptedOTUpdates' if group == 'OT' else
                          'ScriptedVLTUpdates' if group == 'NT' else 'ScriptedDCUpdates')
        inputs = sorted(folder.glob('*.tsv')) + sorted(folder.glob('*.toml'))
        inputs.append(root.parent/'BibleTransliterations/sourceTables/Hebrew.tsv' if group == 'OT'
                      else root.parent/'BibleTransliterations/sourceTables/Greek.tsv')
        if group == 'NT':
            inputs.append(root.parent/'BibleTransliterations/sourceTables/Hebrew.tsv')
        if group in ('OT', 'NT'):
            inputs.append(root.parent/'Bible_speaker_identification/outsideSources/TheographicBibleData/derivedFiles/normalised_Verses.json')
        if group == 'OT':
            inputs.append(scripts/'ourWLCHebrewGlosses.txt')
        if group == 'DC':
            inputs.extend(scripts/name for name in ('DC/source_manifest.json', 'DC/gloss_overrides.tsv',
                                                  'DC/proper_name_aliases.tsv', 'DC/LAO_latin_glosses.tsv'))
            manifest = scripts/'DC/source_manifest.json'
            if manifest.is_file():
                result['source_manifest'] = json.loads(manifest.read_text())
            report = root/'derivedTexts/auto_edited_DC_ESFM/build_report.json'
            if report.is_file():
                data = json.loads(report.read_text())
                result['recorded_dc_build'] = {key: data[key] for key in
                    ('source_manifest_sha256', 'transliteration', 'spelling') if key in data}
    result['files'] = {Path(os.path.relpath(p, root)).as_posix(): file_record(p) for p in sorted(inputs)}
    return result


def resource_metadata(root, group, version, editor=None):
    if not re.fullmatch(r'v\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?', version):
        raise ValueError(f'Expected a release version such as v0.2.0, got {version!r}')
    folder = root/'derivedTexts'/FOLDERS[group]
    required = [folder/name for name in TABLES[group]]
    for path in required:
        if not path.is_file():
            raise FileNotFoundError(f'Build the {group} resource before versioning it: missing {path}')
    books = sorted(folder.glob('OET-LV_???.ESFM')) if group != 'names' else []
    if group != 'names' and not books:
        raise ValueError(f'No generated {group} ESFM books in {folder}')
    files = {p.name: file_sha256(p, esfm_content=p.suffix == '.ESFM')
             for p in sorted(books + required)}
    # Include filenames as well as contents: additions/removals/renames change the digest.
    return {
        'schema_version': 1, 'resource': 'OET-LV', 'group': group, 'version': version,
        'version_policy': 'manual release; independent of the content fingerprint',
        'content': {'sha256': fingerprint(files), 'files': files,
                    'normalisation': 'ESFM generated creation/editor header remarks excluded; all other bytes retained'},
        'build_inputs': build_inputs(root, group, editor),
        'metadata_generator_version': PROGRAM_VERSION,
    }


def write_metadata(path, metadata):
    data = (json.dumps(metadata, ensure_ascii=False, indent=2)+'\n').encode('utf-8')
    if path.is_file() and path.read_bytes() == data:
        return False
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.version-', suffix='.tmp', delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(data)
        temporary.chmod(0o644)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', choices=FOLDERS)
    parser.add_argument('--resource-version', required=True)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--editor', type=Path, help='Actual ScriptedBibleEditor binary used by make')
    args = parser.parse_args()
    metadata = resource_metadata(args.root.resolve(), args.group, args.resource_version, args.editor)
    path = args.root/'derivedTexts'/FOLDERS[args.group]/'version.json'
    changed = write_metadata(path, metadata)
    print(f'{"Wrote" if changed else "Unchanged"} {path}: {args.resource_version}')


if __name__ == '__main__':
    main()
