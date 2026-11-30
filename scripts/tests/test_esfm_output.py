# SPDX-License-Identifier: MPL-2.0
"""Generated metadata alone must not rewrite an existing ESFM book."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import unittest
from unittest.mock import patch

from oet_esfm_output import write_esfm_if_changed
import extract_glossed_OSHB_OT_to_ESFM as ot
import extract_VLT_NT_to_ESFM as nt

BOOK = ('\\id GEN\n\\rem ESFM v0.6 GEN\n\\rem WORDTABLE words.tsv\n'
        '\\rem Source: original licence\n'
        '\\rem ESFM file created 2020-01-01 12:00 by extractor v1.0\n'
        '\\rem ESFM file edited by ScriptedBibleEditor v0.8.2 using ScriptedOTUpdates\n'
        '\\h Genesis\n\\c 1\n\\v 1 bread¦1\n')


def mark_old(path):
    os.utime(path, ns=(1_000_000_000, 1_000_000_000))
    return path.stat().st_mtime_ns


class ESFMOutputTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.folder / 'GEN.ESFM'

    def test_metadata_only_preserves_exact_bytes_and_timestamp(self):
        self.assertTrue(write_esfm_if_changed(self.path, BOOK))
        timestamp = mark_old(self.path)
        revised = BOOK.replace('2020-01-01 12:00', '2030-12-31 23:59').replace('v1.0', 'v2.0').replace('v0.8.2', 'v0.9.0').replace('file created', 'file originally created')
        self.assertFalse(write_esfm_if_changed(self.path, revised))
        self.assertEqual(self.path.read_bytes(), BOOK.encode())
        self.assertEqual(self.path.stat().st_mtime_ns, timestamp)
        changed = revised.replace('bread¦1', 'food¦1')
        self.assertTrue(write_esfm_if_changed(self.path, changed))
        self.assertEqual(self.path.read_bytes(), changed.encode())
        self.assertFalse(write_esfm_if_changed(self.path, changed))

    def test_all_other_content_and_line_endings_remain_significant(self):
        for revised in (BOOK.replace('original licence', 'new licence'), BOOK.replace('words.tsv', 'new.tsv'),
                        BOOK.replace('v0.6 GEN', 'v0.7 GEN'), BOOK.replace('Genesis', 'New heading'),
                        BOOK.replace('bread¦1', 'bread¦2'), BOOK.rstrip('\n'), BOOK.replace('\n', '\r\n'),
                        BOOK + '\\rem ESFM file created 2020-01-01 12:00 by extractor v1.0\n',
                        BOOK.replace('\\h Genesis', '\\rem A genuine editorial note\n\\h Genesis')):
            with self.subTest(revised=revised):
                self.path.write_bytes(BOOK.encode())
                self.assertTrue(write_esfm_if_changed(self.path, revised))
                self.assertEqual(self.path.read_bytes(), revised.encode())

    def test_nt_writer_skips_unchanged_book_and_restores_missing_book(self):
        path = self.folder / 'GEN_gloss.ESFM'
        with patch.object(nt, 'VLT_GLOSS_ESFM_OUTPUT_FOLDERPATH', self.folder), patch.object(nt, 'BOS_BOOK_ID_MAP', {1:'GEN'}), patch.object(nt, 'vPrint'):
            self.assertTrue(nt.write_gloss_esfm_book(1, BOOK.rstrip('\n')))
            timestamp = mark_old(path)
            self.assertFalse(nt.write_gloss_esfm_book(1, BOOK.replace('2020-01-01', '2030-01-01').rstrip('\n')))
            self.assertEqual(path.stat().st_mtime_ns, timestamp)
            path.unlink()
            self.assertTrue(nt.write_gloss_esfm_book(1, BOOK.rstrip('\n')))

    def test_ot_writer_preserves_both_book_boundary_and_final_book(self):
        rows = [dict(Ref='GEN_1:1w1'), dict(Ref='EXO_1:1w1')]
        with patch.object(ot, 'OT_ESFM_OUTPUT_FOLDERPATH', self.folder), patch.object(ot, 'source_word_tsv_rows', rows), \
             patch.object(ot, 'get_verse_rows', side_effect=lambda rows,n:[rows[n]]), \
             patch.object(ot, 'get_gloss_word_index_list', return_value=[0]), \
             patch.object(ot, 'preform_row_gloss', return_value='bread¦1'), \
             patch.object(ot, 'vPrint'), patch.object(ot.BibleOrgSysGlobals, 'USFMCharacterMarkers', []), \
             patch.multiple(ot, saved_gloss='', saved_capitalisation='', saved_punctuation='', just_had_insert=False):
            self.assertTrue(ot.export_literal_English_gloss_esfm())
            paths = [self.folder / f'{book}_gloss.ESFM' for book in ('GEN','EXO')]
            contents = [path.read_bytes() for path in paths]
            timestamps = [mark_old(path) for path in paths]
            with patch.object(ot, 'PROGRAM_NAME_VERSION', 'extract_glossed_OSHB_OT_to_ESFM v999.0'):
                self.assertTrue(ot.export_literal_English_gloss_esfm())
            self.assertEqual([path.read_bytes() for path in paths], contents)
            self.assertEqual([path.stat().st_mtime_ns for path in paths], timestamps)


if __name__ == '__main__':
    unittest.main()
