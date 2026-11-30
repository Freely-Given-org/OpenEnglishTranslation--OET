# SPDX-License-Identifier: MPL-2.0
"""Parallel make must preserve timestamps and run each multi-book stage once."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys
import unittest

MAKEFILE = Path(__file__).resolve().parents[1] / 'makefile'


class ESFMMakeTests(unittest.TestCase):
    def test_stamps_unchanged_sources_and_missing_books(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            scripts = root / 'scripts'
            scripts.mkdir()
            (root / 'src').mkdir()
            for name in ('source.tsv', 'rules.tsv', 'extract_glossed_OSHB_OT_to_ESFM.py', 'extract_VLT_NT_to_ESFM.py', 'oet_esfm_output.py', 'ot_gloss_fallbacks.py'):
                (scripts/name).touch()
            driver = root / 'driver.py'
            driver.write_text('''#!'''+sys.executable+'''
from pathlib import Path
import json,sys
root=Path.cwd().parent
arg=sys.argv[1]
extract=arg.endswith('.py')
segment='OT' if ('OSHB' in arg or 'OTUpdates' in arg) else 'NT'
with (root/'calls.jsonl').open('a') as log: log.write(json.dumps([segment,'extract' if extract else 'edit'])+'\\n')
folder=root/('intermediateTexts/modified_source_glossed_OSHB_ESFM' if extract and segment=='OT' else
             'intermediateTexts/modified_source_VLT_ESFM' if extract else
             'derivedTexts/auto_edited_OT_ESFM' if segment=='OT' else 'derivedTexts/auto_edited_VLT_ESFM')
folder.mkdir(parents=True,exist_ok=True)
for book in (('GEN','EXO') if segment=='OT' else ('MAT','MRK')):
    path=folder/(book+'_gloss.ESFM' if extract else 'OET-LV_'+book+'.ESFM')
    content='body '+book+(' changed' if 'CHANGE_BODY' in Path('source.tsv').read_text() else '')+'\\n'
    if not path.exists() or path.read_text()!=content: path.write_text(content)
if extract and segment=='NT':
    path=folder/'OET-LV_NT_word_table.10columns.tsv'
    if not path.exists(): path.write_text('words\\n')
''')
            driver.chmod(0o755)
            books=[root/'derivedTexts'/folder/f'OET-LV_{book}.ESFM'
                   for folder,pair in [('auto_edited_OT_ESFM',('GEN','EXO')),('auto_edited_VLT_ESFM',('MAT','MRK'))] for book in pair]
            targets=[str(p.relative_to(root)) for p in books]
            consumer=scripts/'consumer.makefile'
            consumer.write_text('consumer.stamp: '+' '.join(f'../{p}' for p in targets)
                                +'\n\t@echo rebuilt >> consumer-runs.txt\n\t@touch $@\n')
            args=['make','-f',str(MAKEFILE),'-f',str(consumer),'-j4','consumer.stamp',
                  'ESFM_OT_BOOKS=GEN EXO','ESFM_NT_BOOKS=MAT MRK',
                  'expanded_OT_TSV_tables=source.tsv','expanded_NT_wordtable=','Clear_Bible_MaculaHebrew_OT_TSV=',
                  *[f'{name}=source.tsv' for name in ('CNTR_book_table','CNTR_collation_table','CNTR_word_table','CNTR_lemma_table')],
                  'scripted_OT_updates=rules.tsv','scripted_NT_updates=rules.tsv','BTranslit=','HebrewTranslit=','GreekTranslit=',
                  f'SBE={driver}', f'SBE_RUST_DIR={root}',f'BTRANSLIT_RUST_DIR={root}', f'UVrun={sys.executable} {driver}']
            def run():
                result=subprocess.run(args,cwd=scripts,text=True,capture_output=True,timeout=30)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
                return [json.loads(line) for line in (root/'calls.jsonl').read_text().splitlines()]
            calls=run()
            self.assertCountEqual(calls, [['OT','extract'],['NT','extract'],['OT','edit'],['NT','edit']])
            timestamps=[p.stat().st_mtime_ns for p in books]
            self.assertEqual(run(),calls)
            self.assertEqual((scripts/'consumer-runs.txt').read_text().splitlines(),['rebuilt'])
            # A source change with identical rendered text runs the extractors once,
            # then their completion stamps prevent a repeated extraction next time.
            (scripts/'source.tsv').write_text('updated input, same book text')
            calls=run()
            self.assertEqual(calls.count(['OT','extract']),2)
            self.assertEqual(calls.count(['NT','extract']),2)
            self.assertEqual(run(),calls)
            self.assertEqual([p.stat().st_mtime_ns for p in books],timestamps)
            self.assertEqual((scripts/'consumer-runs.txt').read_text().splitlines(),['rebuilt'])
            # Actual text changes must reach the edited books in the same make run.
            before=len(calls)
            (scripts/'source.tsv').write_text('CHANGE_BODY')
            calls=run()
            self.assertCountEqual(calls[before:],[['OT','extract'],['NT','extract'],['OT','edit'],['NT','edit']])
            self.assertTrue(all(' changed' in p.read_text() for p in books))
            self.assertEqual(run(),calls)
            self.assertEqual((scripts/'consumer-runs.txt').read_text().splitlines(),['rebuilt','rebuilt'])
            # Recover missing final books together in one invocation per segment.
            for p in books: p.unlink()
            before=len(calls)
            calls=run()
            self.assertCountEqual(calls[before:],[['OT','edit'],['NT','edit']])
            self.assertTrue(all(p.is_file() for p in books))
            # Recover missing intermediate books and the independently consumed NT table.
            for relative in ('modified_source_glossed_OSHB_ESFM/GEN_gloss.ESFM',
                             'modified_source_glossed_OSHB_ESFM/EXO_gloss.ESFM',
                             'modified_source_VLT_ESFM/MAT_gloss.ESFM',
                             'modified_source_VLT_ESFM/MRK_gloss.ESFM',
                             'modified_source_VLT_ESFM/OET-LV_NT_word_table.10columns.tsv'):
                (root/'intermediateTexts'/relative).unlink()
            before=len(calls)
            calls=run()
            self.assertCountEqual(calls[before:],[['OT','extract'],['NT','extract'],['OT','edit'],['NT','edit']])
            self.assertEqual(run(),calls)


if __name__ == '__main__':
    unittest.main()
