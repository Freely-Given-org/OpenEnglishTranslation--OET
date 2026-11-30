# SPDX-License-Identifier: MPL-2.0
"""Release versions stay manual; fingerprints and make ordering follow resources."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location('lv_versions', SCRIPTS/'write_OET-LV_version.py')
versions = importlib.util.module_from_spec(spec)
spec.loader.exec_module(versions)


class ResourceVersionTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.folder = self.root/'derivedTexts/auto_edited_OT_ESFM'
        self.folder.mkdir(parents=True)
        for name in versions.TABLES['OT']:
            (self.folder/name).write_text('Ref\tGloss\nGEN_1:1w1\tbeginning\n')
        self.book = self.folder/'OET-LV_GEN.ESFM'
        self.book.write_text('\\id GEN\n\\rem ESFM file created 2026-10-30 10:00 by extractor v1.0\n'
                            '\\rem Source: OSHB\n\\c 1\n\\v 1 beginning¦1\n')

    def metadata(self, version='v0.2.0'):
        return versions.resource_metadata(self.root, 'OT', version)

    def test_manual_version_and_meaningful_content_fingerprint_are_independent(self):
        original = self.metadata()
        self.book.write_text(self.book.read_text().replace('2026-10-30 10:00', '2026-11-05 11:00')
                             .replace('extractor v1.0', 'extractor v2.0'))
        self.assertEqual(self.metadata(), original)
        self.book.write_text(self.book.read_text().replace('beginning¦1', 'start¦1'))
        changed = self.metadata()
        self.assertEqual(changed['version'], 'v0.2.0')
        self.assertNotEqual(changed['content']['sha256'], original['content']['sha256'])
        release = self.metadata('v0.2.1')
        self.assertEqual(release['content'], changed['content'])
        self.assertEqual(release['version'], 'v0.2.1')
        self.book.write_text(self.book.read_text().replace('Source: OSHB', 'Source: revised OSHB'))
        self.assertNotEqual(self.metadata()['content']['sha256'], changed['content']['sha256'])

    def test_stable_metadata_ignores_caches_and_tracks_tables_and_scripts(self):
        target = self.folder/'version.json'
        original = self.metadata()
        self.assertTrue(versions.write_metadata(target, original))
        timestamp = target.stat().st_mtime_ns
        (self.folder/'.sentinel').touch()
        (self.folder/'build_report.json').write_text('{"time": "irrelevant"}')
        self.assertFalse(versions.write_metadata(target, self.metadata()))
        self.assertEqual(target.stat().st_mtime_ns, timestamp)
        script = self.root/'scripts/extract_glossed_OSHB_OT_to_ESFM.py'
        script.parent.mkdir()
        script.write_text("PROGRAM_VERSION = '2.0'\n")
        inputs_changed = self.metadata()
        self.assertEqual(inputs_changed['content'], original['content'])
        self.assertNotEqual(inputs_changed['build_inputs'], original['build_inputs'])
        self.assertTrue(versions.write_metadata(target, inputs_changed))
        (self.folder/versions.TABLES['OT'][0]).write_text('changed word link data\n')
        self.assertNotEqual(self.metadata()['content'], original['content'])

    def test_missing_resource_and_invalid_release_do_not_overwrite_manifest(self):
        target = self.folder/'version.json'
        versions.write_metadata(target, self.metadata())
        before = target.read_bytes()
        with self.assertRaises(ValueError):
            self.metadata('today')
        (self.folder/versions.TABLES['OT'][0]).unlink()
        with self.assertRaises(FileNotFoundError):
            self.metadata()
        self.assertEqual(target.read_bytes(), before)

    def test_source_snapshot_identifies_local_edits_and_selected_export(self):
        folder = self.root/'sourceExports'
        folder.mkdir()
        snapshot = folder/'word.v3.csv'
        snapshot.write_text('original data\n')
        (folder/'word.csv').symlink_to(snapshot.name)
        original = versions.source_revision(self.root, ['sourceExports/word.csv'])
        self.assertEqual(original['input_file_count'], 1)
        self.assertEqual(original['selected_snapshots'], {'sourceExports/word.csv': 'word.v3.csv'})
        snapshot.write_text('locally edited data\n')
        updated = versions.source_revision(self.root, ['sourceExports/word.csv'])
        self.assertNotEqual(updated['input_sha256'], original['input_sha256'])


class ResourceVersionMakeTests(unittest.TestCase):
    def test_parallel_make_versions_completed_groups_and_preserves_unchanged_files(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            scripts = root/'scripts'
            scripts.mkdir()
            (root/'src').mkdir() # Empty fixture Rust source discovery.
            for name in ('write_OET-LV_version.py', 'oet_esfm_output.py'):
                shutil.copy2(SCRIPTS/name, scripts/name)
            for name in ('ot.input','nt.input','DC/LAO_latin_glosses.tsv',
                         'ScriptedOTUpdates/restoreNames.commandTable.tsv',
                         'ScriptedVLTUpdates/OTNames.commandTable.tsv',
                         'ScriptedVLTUpdates/NTNames.commandTable.tsv'):
                path = scripts/name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('initial\n')
            (scripts/'DC/source_manifest.json').write_text('{"files": []}')
            (scripts/'fixture.py').write_text('''from pathlib import Path
import time
root=Path(__file__).resolve().parent.parent
def produce(group):
    folder=root/'derivedTexts'/dict(OT='auto_edited_OT_ESFM',NT='auto_edited_VLT_ESFM',DC='auto_edited_DC_ESFM',names='')[group]
    source=root/'scripts'/('ot.input' if group=='OT' else 'nt.input')
    text=source.read_text()
    if 'FAIL' in text: raise SystemExit(2)
    time.sleep(0.02)
    folder.mkdir(parents=True,exist_ok=True)
    files={'OET-LV_names_table.tsv':text} if group=='names' else {
        'OET-LV_'+dict(OT='GEN',NT='MRK',DC='LAO')[group]+'.ESFM':'\\\\id '+dict(OT='GEN',NT='MRK',DC='LAO')[group]+'\\n'+text,
        'OET-LV_'+group+'_word_table.tsv':text}
    if group=='OT':
        files.update({'OET-LV_OT_morpheme_table.tsv':text,'OET-LV_OT_lemma_table.tsv':text})
    for name,data in files.items():
        path=folder/name
        if not path.exists() or path.read_text()!=data: path.write_text(data)
''')
            editor = scripts/'editor'
            editor.write_text('#!'+sys.executable+'\nimport sys\nfrom fixture import produce\n'
                             'if sys.argv[1]=="--version": print("ScriptedBibleEditor 0.8.3")\n'
                             'else: produce("OT" if "OTUpdates" in sys.argv[1] else "NT")\n')
            editor.chmod(0o755)
            (scripts/'build_OET-LV_DC.py').write_text('import sys\nfrom fixture import produce\n'
                'if sys.argv[1]=="build": produce("DC")\n')
            (scripts/'create_OET-LV_TSV_name_table.py').write_text('from fixture import produce\nproduce("names")\n')
            args = ['make', '-f', str(SCRIPTS/'makefile'), '-j4', 'LV_OT', 'LV_NT', 'LV_DC', 'LV_versions',
                    'ESFM_OT_BOOKS=GEN', 'ESFM_NT_BOOKS=MRK', 'LV_OT_HTML=', 'LV_NT_HTML=',
                    'Clear_Bible_NT_lowfat_TSV=', 'intermediate_LV_OT_ESFM=', 'intermediate_LV_NT_ESFM=',
                    'expanded_NT_wordtable=', 'final_LV_OT_word_tables=', 'scripted_DC_updates=',
                    'scripted_OT_updates=ot.input', 'scripted_NT_updates=nt.input',
                    'BTranslit=', 'HebrewTranslit=', 'GreekTranslit=', f'SBE={editor}',
                    f'SBE_RUST_DIR={root}', f'BTRANSLIT_RUST_DIR={root}',
                    f'UVrun={sys.executable}', f'DC_PYTHON={sys.executable}', f'VERSION_PYTHON={sys.executable}']
            def run(*extra):
                result = subprocess.run(args+list(extra), cwd=scripts, capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
            def manifests():
                return {group: root/'derivedTexts'/folder/'version.json' for group,folder in versions.FOLDERS.items()}
            run()
            paths = manifests()
            first = {group: json.loads(path.read_text()) for group,path in paths.items()}
            self.assertTrue(all(data['version']=='v0.2.0' for data in first.values()))
            self.assertIn('OET-LV_LAO.ESFM', first['DC']['content']['files'])
            timestamps = {group:path.stat().st_mtime_ns for group,path in paths.items()}
            run()
            self.assertEqual(timestamps, {group:path.stat().st_mtime_ns for group,path in paths.items()})
            (scripts/'ot.input').write_text('updated text\n')
            run()
            changed = json.loads(paths['OT'].read_text())
            self.assertEqual(changed['version'], 'v0.2.0')
            self.assertNotEqual(changed['content'], first['OT']['content'])
            run('LV_OT_VERSION=v0.2.1')
            self.assertEqual(json.loads(paths['OT'].read_text())['version'], 'v0.2.1')
            self.assertEqual(json.loads(paths['OT'].read_text())['content'], changed['content'])
            paths['NT'].unlink()
            run('LV_OT_VERSION=v0.2.1')
            self.assertEqual(json.loads(paths['NT'].read_text()), first['NT'])
            before = paths['OT'].read_bytes()
            (scripts/'ot.input').write_text('FAIL\n')
            failed = subprocess.run(args+['LV_OT_VERSION=v0.3.0'], cwd=scripts, capture_output=True, timeout=30)
            self.assertNotEqual(failed.returncode, 0)
            self.assertEqual(paths['OT'].read_bytes(), before)


if __name__ == '__main__':
    unittest.main()
