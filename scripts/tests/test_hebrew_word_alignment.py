# SPDX-License-Identifier: MPL-2.0
"""2026-10-22: Hebrew word identities and morpheme ownership survive variants."""
from copy import deepcopy
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from hebrew_word_alignment import matched_word_groups, matched_morphemes, align_morphemes_by_verse, parse_qere_note, with_qere_rows
import convert_ClearMaculaOT_to_our_TSV as converter
import apply_Clear_Macula_OT_glosses as glossing


def mac(ref='GEN_30:11w7', identifier='01Nsp', word='אֶת', morphology='To', kind='w', **values):
    return dict(FGRef=ref,OSHBid=identifier,WordOrMorpheme=word,Morphology=morphology,
                RowType=kind,Lemma='אֵת',Role='O',Nesting='object',EnglishGloss='DOM',ContextualGloss='DOM') | values


def oshb(ref='GEN_30:11w5', identifier='01Nsp', word='אֶת', morphology='To', kind='w', **values):
    return dict(Ref=ref,OSHBid=identifier,NoCantillations=word,Morphology=morphology,
                RowType=kind,MorphemeRowList='1',WordOrMorpheme=word,
                WordGloss='',ContextualWordGloss='',MorphemeGloss='',ContextualMorphemeGloss='') | values


class HebrewAlignmentTests(unittest.TestCase):
    def test_metadata_uses_native_id_after_qere_word_number_shift(self):
        source = [mac('GEN_30:11w6b','01tXkb','תִּקְרָא','Vqw3fs','M',Lemma='קָרָא'),mac()]
        native = [oshb()]
        before = deepcopy((source,native))
        self.assertEqual(matched_word_groups(source,native), {0:[source[1]]})
        self.assertEqual((source,native),before)

    def test_metadata_requires_pointed_spelling_morphology_verse_and_ids(self):
        for changes in (dict(OSHBid='wrong'),dict(WordOrMorpheme='אוֹת'),dict(Morphology='Np'),dict(FGRef='GEN_30:12w7')):
            with self.subTest(changes=changes):
                self.assertEqual(matched_word_groups([mac(**changes)],[oshb()]),{})

    def test_complete_morpheme_group_and_w1_w10_boundary(self):
        parts = [mac('GEN_1:1w10a','01Abca','בְּ','R','m'),mac('GEN_1:1w10b','01Abcb','רֵאשִׁית','Ncfsa','M')]
        native = [oshb('GEN_1:1w1','01Abc','בְּ,רֵאשִׁית','R,Ncfsa',MorphemeRowList='1,2')]
        self.assertEqual(matched_word_groups(parts,native),{0:parts}) # ID verifies actual ownership despite numbering.
        parts[1]['FGRef'] = 'GEN_1:1w11a' # Not the end of w10.
        with self.assertLogs(level='WARNING'):
            self.assertEqual(matched_word_groups(parts,native),{})

    def test_conflicting_or_repeated_ids_abstain(self):
        parts=[mac(),mac('GEN_30:11w8')]
        self.assertEqual(matched_word_groups(parts,[oshb()]),{})
        self.assertEqual(matched_morphemes(parts,[oshb()]),{})

    def test_missing_id_fallback_requires_reciprocal_unique_same_verse_match(self):
        source=[mac(identifier='')]
        native=[oshb()]
        self.assertEqual(matched_morphemes(source,native),{0:0})
        self.assertEqual(matched_morphemes(source,[oshb('GEN_30:12w1')]),{})
        self.assertEqual(matched_morphemes(source,native+[oshb('GEN_30:11w6',identifier='OTHER')]),{})
        self.assertEqual(matched_morphemes(source+[mac('GEN_30:11w8',identifier='')],native),{})
        # A conflicting supplied ID never triggers a spelling-based fallback.
        self.assertEqual(matched_morphemes([mac(identifier='WRONG')],native),{})

    def test_ketiv_never_bypasses_spelling_check(self):
        self.assertEqual(matched_morphemes([mac(word='בָּא',morphology='Vqrmsa')],
                                         [oshb(word='בגד',morphology='Ti',kind='wK')]),{})
        self.assertEqual(align_morphemes_by_verse([mac(word='בָּא',morphology='Vqrmsa')],
                                         [oshb(word='בגד',morphology='Ti',kind='wK')]),{})

    def test_importer_sequence_handles_insertions_and_repetitions_without_offset_guess(self):
        source=[mac('GEN_1:1w1',word='אֶת'),mac('GEN_1:1w2',word='וְ',morphology='C'),mac('GEN_1:1w3',word='אֶת')]
        native=[oshb('GEN_1:1w1',word='אֶת'),oshb('GEN_1:1w2',word='הָ',morphology='Td'),
                oshb('GEN_1:1w3',word='וְ',morphology='C'),oshb('GEN_1:1w4',word='אֶת')]
        self.assertEqual(align_morphemes_by_verse(source,native),{0:0,1:2,2:3})
        self.assertEqual(align_morphemes_by_verse(source[:1],native),{})

    def test_importer_preserves_every_native_column_and_copies_ids(self):
        source=[mac()];del source[0]['OSHBid']
        state=SimpleNamespace(maculaHebrewWordsAndMorphemes=deepcopy(source),our_WLC_rows=[oshb()])
        with patch.object(converter,'state',state),patch.object(converter.BibleOrgSysGlobals,'verbosityLevel',0):
            self.assertTrue(converter.MacHeb_add_OSHB_ids())
        self.assertEqual(state.maculaHebrewWordsAndMorphemes,[source[0] | {'OSHBid':'01Nsp'}])

    def test_gloss_import_handles_first_missing_id_and_does_not_advance_out_of_bounds(self):
        source=[mac(identifier=''),mac('GEN_30:12w1',identifier='')]
        native=[oshb()]
        state=SimpleNamespace(MaculaHebrew_morpheme_rows=source,WLC_morpheme_rows=native)
        with patch.object(glossing,'state',state),patch.object(glossing.BibleOrgSysGlobals,'verbosityLevel',0),self.assertLogs(level='WARNING'):
            self.assertTrue(glossing.fill_known_MaculaHebrew_English_contextual_glosses())
        self.assertEqual(native[0]['WordGloss'],'DOM')
        self.assertEqual(native[0]['Ref'],'GEN_30:11w5')
        self.assertEqual(native[0]['OSHBid'],'01Nsp')


# 2026-11-30: OSHB keeps each qere only as a variant note after its ketiv.
TENT_NOTE = "אהל/ה: (x-qere) 'אָֽהֳל/וֹ֙': lemma=168 n=0.1.0 morph=HNcmsc/Sp3ms id=01Gdj אָֽהֳל/וֹ֙"
NOT_NOTE = "לא: (x-qere) 'ל֥/וֹ': lemma=l morph=HR/Sp3ms id=023Mv ל֥/וֹ"


def tent_morphemes():
    """GEN 13:3: ketiv אהלה and qere אָהֳלוֹ are the same word, ‘his tent’."""
    return [oshb('GEN_13:3w11','01W71','שָׁם','D',Strongs='8033'),
            oshb('GEN_13:3w12a','0188Ea','אהל','Ncmsc','mK',Strongs='168'),
            oshb('GEN_13:3w12b','0188Eb','ה','Sp3ms','MK',Strongs=''),
            oshb('GEN_13:3','','','','variant note',WordOrMorpheme=TENT_NOTE),
            oshb('GEN_13:3w13','01fkU','בֵּין','R',Strongs='996')]


def tent_macula():
    return [mac('GEN_13:3w11','','שָׁ֤ם','D'),
            mac('GEN_13:3w13a','','אָֽהֳל','Ncmsc','m',EnglishGloss='tent_of',ContextualGloss='tent_of'),
            mac('GEN_13:3w13b','','וֹ֙','Sp3ms','M',EnglishGloss='his',ContextualGloss='his'),
            mac('GEN_13:3w14','','בֵּין','R')]


class QereTests(unittest.TestCase):
    def test_parse_qere_note_words_lemmas_and_language(self):
        self.assertEqual(parse_qere_note("אם: (x-qere)"), [])
        two = parse_qere_note("ב/גד: (x-qere) 'בָּ֣א': lemma=935 morph=HVqrmsa id=01Q3H בָּ֣א "
                              "'גָ֑ד': lemma=1409 n=1 morph=HNcmsa id=01gKG גָ֑ד")
        self.assertEqual([(q['parts'],q['lemmas'],q['morphology'],q['id']) for q in two],
                         [(['בָּ֣א'],['935'],['Vqrmsa'],'01Q3H'),(['גָ֑ד'],['1409'],['Ncmsa'],'01gKG')])
        spaced, = parse_qere_note("ו/יישם: (x-qere) 'וַ/יּוּשַׂ֤ם': lemma=c/7760 a morph=HC/VHw3ms id=01SiU וַ/יּוּשַׂ֤ם")
        self.assertEqual((spaced['lemmas'],spaced['language']), (['c','7760a'],'H'))

    def test_qere_rows_replace_ketiv_and_map_back_only_for_same_word(self):
        rows = tent_morphemes()
        targets, origin = with_qere_rows(rows)
        self.assertEqual([t['OSHBid'] for t in targets], ['01W71','01Gdja','01Gdjb','','01fkU'])
        self.assertEqual([t['RowType'] for t in targets[1:3]], ['m','M'])
        self.assertEqual(origin, [0,1,2,3,4])
        different = tent_morphemes()[:1] + [oshb('GEN_13:3w12','0188E','לא','Tn','wK',Strongs='3808'),
                    oshb('GEN_13:3','','','','variant note',WordOrMorpheme=NOT_NOTE)]
        targets, origin = with_qere_rows(different)
        self.assertEqual([t['OSHBid'] for t in targets], ['01W71','023Mva','023Mvb',''])
        self.assertEqual(origin, [0,None,None,2])

    def test_macula_qere_receives_qere_ids_and_ketiv_receives_glosses(self):
        state = SimpleNamespace(maculaHebrewWordsAndMorphemes=tent_macula(), our_WLC_rows=tent_morphemes())
        with patch.object(converter,'state',state),patch.object(converter.BibleOrgSysGlobals,'verbosityLevel',0):
            self.assertTrue(converter.MacHeb_add_OSHB_ids())
        self.assertEqual([r['OSHBid'] for r in state.maculaHebrewWordsAndMorphemes],
                         ['01W71','01Gdja','01Gdjb','01fkU'])
        native = tent_morphemes()
        state = SimpleNamespace(MaculaHebrew_morpheme_rows=state.maculaHebrewWordsAndMorphemes, WLC_morpheme_rows=native)
        with patch.object(glossing,'state',state),patch.object(glossing.BibleOrgSysGlobals,'verbosityLevel',0):
            self.assertTrue(glossing.fill_known_MaculaHebrew_English_contextual_glosses())
        self.assertEqual([(r['MorphemeGloss'],r['OSHBid']) for r in native[1:3]],
                         [('tent_of','0188Ea'),('his','0188Eb')])

    def test_different_qere_word_gives_ketiv_nothing(self):
        native = [oshb('EXO_21:8w6','023Xy','לא','Tn','wK',Strongs='3808'),
                  oshb('EXO_21:8','','','','variant note',WordOrMorpheme=NOT_NOTE)]
        source = [mac('EXO_21:8w7a','023Mva','ל֥','R','m',EnglishGloss='to',ContextualGloss='to'),
                  mac('EXO_21:8w7b','023Mvb','וֹ','Sp3ms','M',EnglishGloss='him',ContextualGloss='him')]
        state = SimpleNamespace(MaculaHebrew_morpheme_rows=source, WLC_morpheme_rows=native)
        with patch.object(glossing,'state',state),patch.object(glossing.BibleOrgSysGlobals,'verbosityLevel',0):
            glossing.fill_known_MaculaHebrew_English_contextual_glosses()
        self.assertEqual((native[0]['WordGloss'],native[0]['MorphemeGloss']), ('',''))

    def test_word_table_ketiv_receives_qere_word_group(self):
        words = [oshb('GEN_13:3w12','0188E','אהל,ה','Ncmsc,Sp3ms','K',Strongs='168,',MorphemeRowList='7,8'),
                 oshb('GEN_13:3','','','','variant note',Word=TENT_NOTE)]
        parts = [mac('GEN_13:3w13a','01Gdja','אָֽהֳל','Ncmsc','m',Role='O'),
                 mac('GEN_13:3w13b','01Gdjb','וֹ֙','Sp3ms','M',Role='O')]
        targets, origin = with_qere_rows(words, words=True)
        matches = matched_word_groups(parts, targets)
        self.assertEqual({origin[n]:p for n,p in matches.items()}, {0:parts})

    def test_same_lexeme_rows_for_syntax_but_not_for_glosses(self):
        # EXO 32:19: ketiv ‘his hand’ (singular), qere ‘his hands’ (dual).
        hands = "מ/יד/ו: (x-qere) 'מִ/יָּדָי/ו֙': lemma=m/3027 n=0.1.0 morph=HR/Ncbdc/Sp3ms id=02Qza מִ/יָּדָי/ו֙"
        words = [oshb('EXO_32:19w14','02ggm','מ,יד,ו','R,Ncbsc,Sp3ms','K',Strongs='m,3027,',MorphemeRowList='1,2,3'),
                 oshb('EXO_32:19','','','','variant note',Word=hands)]
        self.assertEqual(with_qere_rows(words, words=True)[1], [None, 1])
        self.assertEqual(with_qere_rows(words, words=True, same_lexeme_only=True)[1], [0, 1])
        # A different lexeme (לֹא ‘not’ written, לוֹ ‘to him’ read) gets neither.
        words = [oshb('EXO_21:8w6','023Xy','לא','Tn','K',Strongs='3808'),
                 oshb('EXO_21:8','','','','variant note',Word=NOT_NOTE)]
        self.assertEqual(with_qere_rows(words, words=True, same_lexeme_only=True)[1], [None, 1])

if __name__ == '__main__':
    unittest.main()
