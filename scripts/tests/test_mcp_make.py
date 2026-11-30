# SPDX-License-Identifier: MPL-2.0
"""Exercise the real makefile's MCP dependencies without touching the live DB."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import subprocess
import sys
import time
import unittest


MAKEFILE = Path(__file__).resolve().parents[1] / 'makefile'


class MCPMakeTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.scripts = self.root / 'scripts'
        self.scripts.mkdir()
        (self.root / 'src').mkdir() # Empty Rust input discovery for the fixture.
        self.tables = [self.root / 'translatedTexts/ReadersVersion' / filename for filename in (
            'OET-LV_OT_word_table.tsv', 'OET-LV_NT_word_table.tsv', 'OET-LV_OT_lemma_table.tsv')]
        self.builder = self.root / 'mcp/scripts/build_db.py'
        self.lexical = self.root / 'mcp/src/oet_mcp_server/lexical.py'
        self.database = self.lexical.parent / 'data/oet_corpus.db'
        self.vref_stamp = self.root / 'exportedFiles/.vref_sentinel'
        self.usfm_stamp = self.root / 'exportedFiles/cleanedUSFM/.sentinel'
        self.connector_input = self.scripts / 'connector.input'
        old = time.time() - 60
        inputs = self.tables + [self.builder, self.lexical, self.connector_input,
            self.root / 'rv.ESFM', self.root / 'lv.ESFM', self.root / 'tagged-ot.tsv',
            self.scripts / 'tags.input'] + [self.scripts / name for name in (
            'convert_OET-LV-RV_ESFM_to_USFM.py', 'convert_OET-LV-RV_USFM_to_VREF.py',
            'convert_OET-LV-RV_USFM_to_VPL.py', 'oet_exports.py')]
        for path in inputs:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('initial\n')
            os.utime(path, (old, old))
        for path in (self.vref_stamp, self.usfm_stamp, self.root / 'copy-complete.stamp',
                     self.root / 'translatedTexts/ReadersVersion/.connected_sentinel',
                     self.root / 'translatedTexts/ReadersVersion/.word_tables_sentinel'):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
            os.utime(path, (old + 10, old + 10))
        driver = self.root / 'driver.py'
        driver.write_text('''from pathlib import Path
import json,sys,time
root=Path.cwd().parent
name=Path(sys.argv[1]).name
with (root/'calls.jsonl').open('a') as log: log.write(json.dumps(name)+'\\n')
if name=='build_db.py':
    assert not (root/'connecting').exists(), 'MCP ran before connection finished'
    if (root/'fail').exists(): raise SystemExit(2)
    target=Path(sys.argv[sys.argv.index('--output')+1])
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps({str(p.relative_to(root)):p.read_text()
        for p in [root/'rv.ESFM',root/'lv.ESFM',*sorted((root/'translatedTexts/ReadersVersion').glob('*.tsv'))]}))
elif name=='connect_OET-RV_words_via_OET-LV.py' and (root/'reconnect').exists():
    (root/'connecting').touch()
    time.sleep(0.03)
    (root/'rv.ESFM').write_text('new connection\\n')
    (root/'connecting').unlink()
elif name=='tag-ot-table':
    (root/'translatedTexts/ReadersVersion/OET-LV_OT_word_table.tsv').write_text('new tags\\n')
    (root/'tagged-ot.tsv').write_text('new tags\\n')
''')
        producer = self.scripts / 'producer.makefile'
        # Keep the production dependency graph; replace cross-repository copy
        # recipes with harmless completions in this temporary fixture.
        producer.write_text(f'../tagged-ot.tsv: tags.input\n\t@{sys.executable} {driver} tag-ot-table\n'
                            '../copy-complete.stamp:\n\t@touch $@\n'
                            '../translatedTexts/ReadersVersion/.word_tables_sentinel:\n\t@touch $@\n')
        self.args = ['make', '-f', str(MAKEFILE), '-f', str(producer), 'MCP', '../exportedFiles/.vref_sentinel',
            'MCP_DIR=../mcp', 'LV_ESFM=../lv.ESFM', 'RV_ESFM=../rv.ESFM',
            'CONNECTOR_PY=connector.input', 'connector_DC_inputs=', 'BOS_mapping_data=',
            'expanded_OT_TSV_tables=../tagged-ot.tsv', 'expanded_NT_wordtable=',
            'final_LV_OT_word_tables=', 'final_RV_OT_word_tables=',
            'LV_OT_word_tables_sentinel=../copy-complete.stamp',
            'BTranslit=', 'GreekTranslit=', f'SBE_RUST_DIR={self.root}',
            f'BTRANSLIT_RUST_DIR={self.root}', f'UVrun={sys.executable} {driver}']

    def run_make(self, jobs=1, success=True):
        result = subprocess.run([*self.args, f'-j{jobs}'], cwd=self.scripts,
                                text=True, capture_output=True, timeout=30)
        if success:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
        return [json.loads(line) for line in (self.root / 'calls.jsonl').read_text().splitlines()]

    def test_each_word_table_rebuilds_only_mcp_and_unchanged_inputs_do_nothing(self):
        self.assertEqual(self.run_make(), ['build_db.py'])
        stamps = (self.usfm_stamp.stat().st_mtime_ns, self.vref_stamp.stat().st_mtime_ns)
        calls = self.run_make(jobs=4)
        self.assertEqual(calls, ['build_db.py'])
        for index, table in enumerate(self.tables):
            with self.subTest(table=table.name):
                table.write_text(f'changed table {index}\n')
                calls = self.run_make(jobs=4)
                self.assertEqual(calls, ['build_db.py'] * (index + 2))
                self.assertEqual(self.run_make(), calls)
                self.assertEqual(json.loads(self.database.read_text())[str(table.relative_to(self.root))],
                                 table.read_text())
        self.assertEqual((self.usfm_stamp.stat().st_mtime_ns, self.vref_stamp.stat().st_mtime_ns), stamps)

    def test_builder_schema_and_deleted_database_are_independent_of_exports(self):
        calls = self.run_make()
        for path in (self.builder, self.lexical):
            path.write_text('updated code\n')
            calls = self.run_make()
            self.assertTrue(all(name == 'build_db.py' for name in calls))
        self.assertEqual(len(calls), 3)
        self.database.unlink()
        self.assertEqual(self.run_make(), ['build_db.py'] * 4)
        exporter = self.scripts / 'convert_OET-LV-RV_USFM_to_VREF.py'
        exporter.write_text('updated exporter\n')
        self.assertEqual(self.run_make(jobs=4)[-2:],
                         ['convert_OET-LV-RV_USFM_to_VREF.py', 'convert_OET-LV-RV_USFM_to_VPL.py'])
        self.assertEqual(self.run_make().count('build_db.py'), 4)

    def test_parallel_mcp_waits_for_the_connector_and_sees_new_links(self):
        self.run_make()
        (self.root / 'reconnect').touch()
        self.connector_input.write_text('updated connector\n')
        calls = self.run_make(jobs=4)
        self.assertEqual(calls[-2:], ['connect_OET-RV_words_via_OET-LV.py', 'build_db.py'])
        self.assertEqual(json.loads(self.database.read_text())['rv.ESFM'], 'new connection\n')

    def test_parallel_mcp_observes_word_tables_written_by_another_recipe(self):
        self.run_make()
        self.scripts.joinpath('tags.input').write_text('new tags\n')
        self.assertEqual(self.run_make(jobs=4)[-2:], ['tag-ot-table', 'build_db.py'])
        self.assertEqual(json.loads(self.database.read_text())[str(self.tables[0].relative_to(self.root))],
                         'new tags\n')
        self.assertEqual(self.run_make().count('build_db.py'), 2)

    def test_failed_rebuild_keeps_old_database_and_is_retried(self):
        self.run_make()
        original = self.database.read_bytes()
        self.tables[0].write_text('changed table\n')
        (self.root / 'fail').touch()
        self.run_make(success=False)
        self.assertEqual(self.database.read_bytes(), original)
        (self.root / 'fail').unlink()
        self.assertEqual(self.run_make().count('build_db.py'), 3)
        self.assertNotEqual(self.database.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
