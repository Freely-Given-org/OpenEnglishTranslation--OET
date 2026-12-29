#!/usr/bin/env -S uv run
# -\*- coding: utf-8 -\*-
# SPDX-License-Identifier: MPL-2.0
#
# extract_glossed_OSHB_OT_to_ESFM.py
#
# Script handling extract_glossed_OSHB_OT_to_ESFM functions
#
# Copyright (C) 2022-2026 Robert Hunt
# Author: Robert Hunt <Freely.Given.org+BOS@gmail.com>
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""
Script extracting the OSHB USFM files
    directly out of the TSV table and with our modifications
    in order to produce the OET-LV OT ESFM files.

Favors the literal glosses over the contextual ones.


main() -> None
loadSourceWordGlossTable() -> bool
    Load the AllGlosses word TSV file using DictReader.
export_literal_English_gloss_esfm() -> bool
    Use the GlossOrder field to export the English gloss.
get_verse_rows(given_source_rows: List[dict], row_index: int) -> List[list]
    row_index should be the index of the first row for the particular verse
    Returns a list of rows for the verse
check_verse_rows(given_verse_row_list: List[dict], stop_on_error:bool=False) -> None
    Given a set of verse rows, check that all GlossOrder fields are unique if they exist
get_gloss_word_index_list(given_verse_row_list: List[dict]) -> List[int]
    Goes through the verse rows in gloss word order and produces a list of row indexes.
preform_row_gloss(consecutive:bool, given_verse_row: Dict[str,str]) -> str: #, last_given_verse_row: Dict[str,str]=None, last_glossWord:str=None) -> str
    Returns the gloss to display for this word row (may be nothing if we have a current GlossInsert)
        or the left-over preformatted GlossWord (if any)
    The calling function has to decide what to do with it.
    Note: because words and morphemes can be reordered,
            we might now have a word between two morphemes
            or two morphemes between another two morphemes.


CHANGELOG:
    2026-12-17 Write \\usfm 3.1 header (was 3.0)
    2026-10-31 Preserve unchanged ESFM contents and timestamps, including build remarks.
    2026-10-22 Buffer complete subject phrases after verb prefixes and capitalise after gloss repairs.
    2025-01-19 Check the glosses a bit more (especially having no superfluous periods which cause a line break in the OET-LV)
                    plus remove double 'of', e.g., house_of of_Dan -> house_of Dan
    2025-01-21 Start to handle GlossInsert fields
    2025-03-03 Added /nb line after chapter numbers
    2025-03-08 Added 'OSHB' prefix to most notes
    2025-03-09 Changed to give WordGloss priority (for single morpheme words) rather than ContextualWordGloss (which is more interpreted)
    2025-03-10 Don't allow _~_ (allows word insert) to have a word number attached to it
    2025-03-11 Changed back to contextual word glosses because the word glosses were too long and wordy, e.g., 'on/upon/above/on_account_of'
    2025-03-14 Properly handle added words like '[the]' and '[is]' (coming from Macula Hebrew glosses, etc.)
    ####2025-06-24 Remove superfluous final spaces from OSHB footnotes (why were they there???) Fixed upstream
    2025-06-29 Fixed a couple of systematic glossing errors ('todrink' and 'forhelp')
    2026-03-19 Did the minimum to get the updated Macula Hebrew data to work
    ####2026-04-01 Added /ie at end of introduction (as although it's optional in USFM, it's part of the ESFM spec)
                    Reversed 2026-09-16 because we have no introductory text at all so it doesn't really make sense
    2026-05-08 Upgraded to bos_books_codes_py
    2026-05-24 Change 'behold' glosses 'there!','here!' to 'THERE','HERE' (rather than just deleting the exclamation marks)
    2026-10-21 Prefer English alternatives to (cmp), recover missing word glosses from matched Macula readings,
                    and prevent duplicated leannoth in Psalm 88:1
    2026-11-18 Don't give the articles and copulas that the English needed (in '\\add +...\\add*' spans,
                    e.g., '\\add +the\\add*') the word number of the Hebrew word
    2026-11-18 Use the '=' code (not '+', which is for articles) for added copulas, e.g., '\\add =was\\add*_over¦14'
    2026-11-30 Insert a buffered subject before the stem of a verb that has pronoun suffixes, e.g., 'and= the king =he_struck=him'
                    and put an infinitive's subject suffix first (GlossInsert '<'), e.g., 'after returned÷he' -> 'after he÷returned'
    2026-12-08 Write ESFM v0.7 header (spec now allows '+'-joined word numbers)
    2026-12-30 Use our own \\toc3 abbreviations instead of the USFM book codes
"""
from gettext import gettext as _
from typing import Dict, List, Tuple
from pathlib import Path
from csv import DictReader
from collections import defaultdict
from datetime import datetime
from oet_esfm_output import write_esfm_if_changed
import re
import logging

import BibleOrgSysGlobals
from BibleOrgSysGlobals import fnPrint, vPrint, dPrint
import bos_books_codes_py
from ot_gloss_fallbacks import fix_known_gloss_duplication, recover_missing_word_glosses, select_gloss


LAST_MODIFIED_DATE = '2026-12-30' # by RJH
SHORT_PROGRAM_NAME = "extract_glossed_OSHB_OT_to_ESFM"
PROGRAM_NAME = "Extract glossed OSHB OT ESFM files"
PROGRAM_VERSION = '1.0.14'
PROGRAM_NAME_VERSION = f'{SHORT_PROGRAM_NAME} v{PROGRAM_VERSION}'

DEBUGGING_THIS_MODULE = False


INTERMEDIATE_FOLDER = Path( '../intermediateTexts/' )
# TSV_SOURCE_MORPHEME_TABLE_FILEPATH = INTERMEDIATE_FOLDER.joinpath( 'glossed_OSHB/all_glosses.morphemes.tsv' )
TSV_SOURCE_WORD_TABLE_FILEPATH = INTERMEDIATE_FOLDER.joinpath( 'glossed_OSHB/all_glosses.words.tsv' )
MACULA_MORPHEME_TABLE_FILEPATH = INTERMEDIATE_FOLDER.joinpath( 'Clear.Bible_derived_Macula_data/Clear.Bible_MaculaHebrew.OT.morphemes.abbrev.tsv' )
OT_ESFM_OUTPUT_FOLDERPATH = INTERMEDIATE_FOLDER.joinpath( 'modified_source_glossed_OSHB_ESFM/' )

TAB = '\t'
# These go in the \toc3 lines, so they follow the names as they end up in the finished OET-LV
#   (ScriptedBibleEditor only changes the full names, so it doesn't alter these)
BOOK_ABBREVIATION_MAP = {
    'GEN': 'Gen', 'EXO': 'Exo', 'LEV': 'Lev', 'NUM': 'Num', 'DEU': 'Deu',
    'JOS': 'Yəhōsh', 'JDG': 'Jdg', 'RUT': 'Rūt', 'SA1': '1Shə', 'SA2': '2Shə',
    'KI1': '1Ki', 'KI2': '2Ki', 'CH1': '1Ch', 'CH2': '2Ch', 'EZR': 'Ezr', 'NEH': 'Nəḩ', 'EST': 'Eşt',
    'JOB': 'Iyy', 'PSA': 'Psa', 'PRO': 'Prv', 'ECC': 'Qoh', 'SNG': 'Sng',
    'ISA': 'Yəsh', 'JER': 'Yir', 'LAM': 'Lam', 'EZE': 'Yəḩez', 'DAN': 'Dān',
    'HOS': 'Hōsh', 'JOL': 'Yōʼ', 'AMO': 'Āmō', 'OBA': 'Oⱱad', 'JNA': 'Yōn', 'MIC': 'Mīk',
    'NAH': 'Naḩ', 'HAB': 'Ḩab', 'ZEP': 'Tsəf', 'HAG': 'Ḩag', 'ZEC': 'Zək', 'MAL': 'Mal'}

FOOTNOTE_START = '\\f '
XREF_START = '\\x '


state = None
class State:
    def __init__( self ) -> None:
        """
        Constructor:
        """
        # self.sourceMorphemeTableFilepath = TSV_SOURCE_MORPHEME_TABLE_FILEPATH
        self.sourceWordTableFilepath = TSV_SOURCE_WORD_TABLE_FILEPATH
    # end of extract_glossed_OSHB_OT_to_ESFM.__init__


# NUM_EXPECTED_OSHB_MORPHEME_COLUMNS = 16
# source_morpheme_tsv_rows = []
# source_morpheme_tsv_column_max_length_counts = {}
# source_morpheme_tsv_column_non_blank_counts = {}
# source_morpheme_tsv_column_counts = defaultdict(lambda: defaultdict(int))
# source_morpheme_tsv_column_headers = []

NUM_EXPECTED_OSHB_WORD_COLUMNS = 17
source_word_tsv_rows = []
source_word_tsv_column_max_length_counts = {}
source_word_tsv_column_non_blank_counts = {}
source_word_tsv_column_counts = defaultdict(lambda: defaultdict(int))
source_word_tsv_column_headers = []



def main() -> None:
    """
    """
    BibleOrgSysGlobals.introduceProgram( __name__, PROGRAM_NAME_VERSION, LAST_MODIFIED_DATE )
    global state
    state = State()

    # if loadSourceMorphemeGlossTable():
    if loadSourceWordGlossTable():
        export_literal_English_gloss_esfm()

        # Delete any saved (but now obsolete) OBD Bible pickle files
        for something in INTERMEDIATE_FOLDER.iterdir():
            if something.name.endswith( '.OBD_Bible.pickle' ):
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
                    vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"Deleting obsolete OBD Bible pickle file {something.name}…" )
                something.unlink()

    else: print( f"\nFAILED to load words!\n" )

    # else: print( f"\nFAILED to load morphemes!\n" )
# end of extract_glossed_OSHB_OT_to_ESFM.main


# def loadSourceMorphemeGlossTable() -> bool:
#     """
#     Load the AllGlosses morpheme TSV file using DictReader.
#     """
#     global source_morpheme_tsv_column_headers
#     vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"\nLoading {'UPDATED ' if 'updated' in str(state.sourceMorphemeTableFilepath) else ''}source tsv file from {state.sourceMorphemeTableFilepath}…")
#     vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"  Expecting {NUM_EXPECTED_OSHB_MORPHEME_COLUMNS} columns…")
#     with open(state.sourceMorphemeTableFilepath, 'rt', encoding='utf-8') as tsv_file:
#         tsv_lines = tsv_file.readlines()

#     # Remove any BOM
#     if tsv_lines[0].startswith("\ufeff"):
#         vPrint( 'Quiet', DEBUGGING_THIS_MODULE, "  Handling Byte Order Marker (BOM) at start of source morpheme tsv file…")
#         tsv_lines[0] = tsv_lines[0][1:]

#     # Get the headers before we start
#     source_morpheme_tsv_column_header_line = tsv_lines[0].strip()
#     assert source_morpheme_tsv_column_header_line == 'Ref\tOSHBid\tRowType\tStrongs\tCantillationHierarchy\tMorphology\tWordOrMorpheme\tNoCantillations\tMorphemeGloss\tContextualMorphemeGloss\tWordGloss\tContextualWordGloss\tGlossCapitalisation\tGlossPunctuation\tGlossOrder\tGlossInsert', f"{source_morpheme_tsv_column_header_line=}"
#     source_morpheme_tsv_column_headers = [header for header in source_morpheme_tsv_column_header_line.split('\t')]
#     # print(f"Column headers: ({len(source_morpheme_tsv_column_headers)}): {source_morpheme_tsv_column_headers}")
#     assert len(source_morpheme_tsv_column_headers) == NUM_EXPECTED_OSHB_MORPHEME_COLUMNS, f"Found {len(source_morpheme_tsv_column_headers)} columns! (Expecting {NUM_EXPECTED_OSHB_MORPHEME_COLUMNS})"

#     # Read, check the number of columns, and summarise row contents all in one go
#     dict_reader = DictReader(tsv_lines, delimiter='\t')
#     unique_words = set()
#     num_morphemes, max_morphemes, morpheme_refs_list = 0, 0, []
#     for n, row in enumerate(dict_reader):
#         if len(row) != NUM_EXPECTED_OSHB_MORPHEME_COLUMNS:
#             logging.crtical(f"Line {n} has {len(row)} columns instead of {NUM_EXPECTED_OSHB_MORPHEME_COLUMNS}!!!")
#         source_morpheme_tsv_rows.append(row)
#         unique_words.add(row['NoCantillations'])
#         for key, value in row.items():
#             # source_morpheme_tsv_column_sets[key].add(value)
#             if n==0: # We do it like this (rather than using a defaultdict(int)) so that all fields are entered into the dict in the correct order
#                 source_morpheme_tsv_column_max_length_counts[key] = 0
#                 source_morpheme_tsv_column_non_blank_counts[key] = 0
#             if value:
#                 if len(value) > source_morpheme_tsv_column_max_length_counts[key]:
#                     source_morpheme_tsv_column_max_length_counts[key] = len(value)
#                 source_morpheme_tsv_column_non_blank_counts[key] += 1
#             source_morpheme_tsv_column_counts[key][value] += 1
#             if key == 'RowType':
#                 if value in ('seg','note','variant note','alternative note','exegesis note'):
#                     continue # not of interest here
#                 assert value in ('m','M','mK','Am','AmK','MK','AM','AMK', 'w','wK','Aw','AwK')
#                 if 'm' in value:
#                     if num_morphemes == 0:
#                         saved_morpheme_n = n + 1 # because of header line
#                     num_morphemes += 1
#                 elif 'M' in value:
#                     assert num_morphemes > 0
#                     num_morphemes += 1
#                     if num_morphemes > max_morphemes:
#                         max_morphemes = num_morphemes
#                     if num_morphemes > 4: # Seems to be only one with five morphemes and 738 with four
#                         morpheme_refs_list.append( f'''{num_morphemes}@{saved_morpheme_n}@{tsv_lines[saved_morpheme_n].split(TAB)[0][:-1]}''' ) # Get ref without morpheme letter suffix
#                     num_morphemes = 0
#                 elif 'w' in value:
#                     assert num_morphemes == 0
#     vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"  Loaded {len(source_morpheme_tsv_rows):,} source morpheme tsv data rows.")
#     vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"    Have {len(unique_words):,} unique Hebrew words (without cantillation marks).")
#     vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"      Max morphemes in one word = {max_morphemes} ({len(morpheme_refs_list)}) {morpheme_refs_list}")

#     return len(source_morpheme_tsv_rows) > 0
# # end of extract_glossed_OSHB_OT_to_ESFM.loadSourceMorphemeGlossTable


def loadSourceWordGlossTable() -> bool:
    """
    Load the AllGlosses word TSV file using DictReader.
    """
    global source_morpheme_tsv_column_headers
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
        vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"\nLoading {'UPDATED ' if 'updated' in str(state.sourceWordTableFilepath) else ''}source tsv file from {state.sourceWordTableFilepath}…")
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
        vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"  Expecting {NUM_EXPECTED_OSHB_WORD_COLUMNS} columns…")
    with open(state.sourceWordTableFilepath, 'rt', encoding='utf-8') as tsv_file:
        tsv_lines = tsv_file.readlines()

    # Remove any BOM
    if tsv_lines[0].startswith("\ufeff"):
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, "  Handling Byte Order Marker (BOM) at start of source word tsv file…")
        tsv_lines[0] = tsv_lines[0][1:]

    # Get the headers before we start
    source_word_tsv_column_header_line = tsv_lines[0].strip()
    assert source_word_tsv_column_header_line == 'Ref\tOSHBid\tRowType\tMorphemeRowList\tStrongs\tCantillationHierarchy\tMorphology\tWord\tNoCantillations\tMorphemeGlosses\tContextualMorphemeGlosses\tWordGloss\tContextualWordGloss\tGlossCapitalisation\tGlossPunctuation\tGlossOrder\tGlossInsert', f"{source_word_tsv_column_header_line=}"
    source_word_tsv_column_headers = [header for header in source_word_tsv_column_header_line.split('\t')]
    # print(f"Column headers: ({len(source_word_tsv_column_headers)}): {source_word_tsv_column_headers}")
    assert len(source_word_tsv_column_headers) == NUM_EXPECTED_OSHB_WORD_COLUMNS, f"Found {len(source_word_tsv_column_headers)} columns! (Expecting {NUM_EXPECTED_OSHB_MORPHEME_COLUMNS})"

    # Read, check the number of columns, and summarise row contents all in one go
    dict_reader = DictReader(tsv_lines, delimiter='\t')
    unique_words = set()
    for n, row in enumerate(dict_reader):
        if len(row) != NUM_EXPECTED_OSHB_WORD_COLUMNS:
            logging.critical(f"Line {n} has {len(row)} columns instead of {NUM_EXPECTED_OSHB_WORD_COLUMNS}!!!")
        fix_known_gloss_duplication(row)
        source_word_tsv_rows.append(row)
        unique_words.add(row['NoCantillations'])
        for key, value in row.items():
            # source_word_tsv_column_sets[key].add(value)
            if n==0: # We do it like this (rather than using a defaultdict(int)) so that all fields are entered into the dict in the correct order
                source_word_tsv_column_max_length_counts[key] = 0
                source_word_tsv_column_non_blank_counts[key] = 0
            if value:
                if len(value) > source_word_tsv_column_max_length_counts[key]:
                    source_word_tsv_column_max_length_counts[key] = len(value)
                source_word_tsv_column_non_blank_counts[key] += 1
            source_word_tsv_column_counts[key][value] += 1
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
        vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"  Loaded {len(source_word_tsv_rows):,} source word tsv data rows.")
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
        vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"    Have {len(unique_words):,} unique Hebrew words (without cantillation marks).")

    # Also support existing word tables that predate the importer's fallback.
    if MACULA_MORPHEME_TABLE_FILEPATH.is_file():
        with open(MACULA_MORPHEME_TABLE_FILEPATH, encoding='utf-8-sig', newline='') as macula_file:
            recovered = recover_missing_word_glosses(source_word_tsv_rows, DictReader(macula_file, delimiter='\t'))
        vPrint('Normal', DEBUGGING_THIS_MODULE, f"  Recovered {recovered:,} missing word glosses from Macula readings.")
    else:
        logging.warning("Macula table unavailable for missing-gloss recovery: %s", MACULA_MORPHEME_TABLE_FILEPATH)

    return len(source_word_tsv_rows) > 0
# end of extract_glossed_OSHB_OT_to_ESFM.loadSourceWordGlossTable


illegalWordLinkRegex1 = re.compile( '[0-9]¦' ) # Has digits BEFORE the broken pipe
illegalWordLinkRegex2 = re.compile( '¦[1-9][0-9]{0,5}[a-z]' ) # Has letters immediately AFTER the wordlink number
doubledND, badAddND, badNDAdd = '\\nd \\nd ', '\\add \\nd ', '\\nd*\\add*'
# An article or copula that the English needed, e.g., '\\add +the\\add*' or '\\add =will_be\\add*'
#   Since it doesn't translate the Hebrew word, it mustn't have the Hebrew word number.
addedArticleOrCopulaRegex = re.compile( r'\\add [+=][^\\]*\\add\*' )
mmmCount = wwwwCount = 0
def export_literal_English_gloss_esfm() -> bool:
    """
    Use the GlossOrder field to export the English gloss.
    """
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
        vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"\nExporting ESFM plain text literal English files to {OT_ESFM_OUTPUT_FOLDERPATH}…" )
    final_table_filename = 'OET-LV_OT_word_table.tsv' # Will be made later by associate_LV_people_places.py

    last_BBB = last_verse_id = None
    last_chapter_number = last_verse_number = last_word_number = 0
    num_exported_files = num_written_files = 0
    esfm_text = ""
    for n, row in enumerate(source_word_tsv_rows):
        source_id = row['Ref']
        verse_id = source_id.split('w')[0]
        if verse_id != last_verse_id:
            this_verse_row_list = get_verse_rows(source_word_tsv_rows, n)
            assert this_verse_row_list
            last_verse_id = verse_id

        BBB = verse_id[:3]
        chapter_number = int(verse_id[4:].split(':')[0])
        verse_number = int(verse_id.split(':')[1])
        # word_number = source_id.split('w')[1] if 'w' in source_id else '0'
        if BBB != last_BBB:  # we've started a new book
            if esfm_text:  # write out the book
                esfm_filepath = OT_ESFM_OUTPUT_FOLDERPATH.joinpath( f'{last_BBB}_gloss.ESFM' )
                esfm_text = esfm_text.replace('¶', '¶ ') # Looks nicer maybe
                # Fix any punctuation problems
                esfm_text = esfm_text.replace(',,',',').replace('..','.').replace(';;',';') \
                            .replace(',.','.').replace('.”.”','.”').replace('?”?”','?”')
                # if "Kasda'e" in esfm_text: logging.error( f'''Fixing "Kasda'e" from DAN in {esfm_filepath}''' )
                # esfm_text = esfm_text.replace("Kasda'e", 'Kasda’e') # Where does this come from ???
                assert '  ' not in esfm_text
                # We leave in single quotes for now, e.g., didn't (but proper typographical characters should be used for quotes)
                # assert "'" not in esfm_text, f'''Why do we have single quote in {esfm_filepath}: {esfm_text[esfm_text.index("'")-20:esfm_text.index("'")+22]}'''
                assert '"' not in esfm_text, f'''Why do we have double quote in {esfm_filepath}: {esfm_text[esfm_text.index('"')-20:esfm_text.index('"')+22]}'''
                # assert esfm_text.count('‘') == esfm_text.count('’'), f"{esfm_text.count('‘')} != {esfm_text.count('’')}"
                assert esfm_text.count('“') == esfm_text.count('”'), f"{esfm_text.count('“')} != {esfm_text.count('”')}"
                assert ' ¦' not in esfm_text, f"Can't have word number after space in {esfm_filepath}: {esfm_text[esfm_text.index(' ¦')-20:esfm_text.index(' ¦')+22]}"
                assert '_¦' not in esfm_text, f"Can't have _¦ in {esfm_filepath}: {esfm_text[esfm_text.index('_¦')-20:esfm_text.index('_¦')+22]}"
                assert '~¦' not in esfm_text, f"Can't have ~¦ in {esfm_filepath}: {esfm_text[esfm_text.index('~¦')-20:esfm_text.index('~¦')+22]}"
                written = write_esfm_if_changed(esfm_filepath, f"{esfm_text}\n")
                num_written_files += written
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
                    vPrint( 'Normal', DEBUGGING_THIS_MODULE,
                            f"  Wrote {esfm_filepath.name}" if written else f"  {esfm_filepath.name} is unchanged; file not rewritten." )
                num_exported_files += 1
            USFM_book_code = bos_books_codes_py.bos_book_code_to_usfm_abbrev( BBB ).upper() # USFM requires uppercase book IDs
            English_book_name = bos_books_codes_py.get_english_name_nr( BBB )
            esfm_text = f"""\\id {USFM_book_code}
\\usfm 3.1
\\ide UTF-8
\\rem ESFM v0.7 {BBB}
\\rem WORDTABLE {final_table_filename}
\\rem The parsed Hebrew text used to create this file is Copyright © 2019 by https://hb.openscriptures.org
\\rem Our English glosses are released CC0 by https://Freely-Given.org
\\rem ESFM file created {datetime.now().strftime('%Y-%m-%d %H:%M')} by {PROGRAM_NAME_VERSION}
\\h {English_book_name}
\\toc1 {English_book_name}
\\toc2 {English_book_name}
\\toc3 {BOOK_ABBREVIATION_MAP[BBB]}
\\mt1 {'Songs/Psalms' if English_book_name=='Psalms' else English_book_name}"""
#\\ie"""
            last_BBB = BBB
            last_chapter_number = last_verse_number = last_word_number = 0
        if chapter_number != last_chapter_number:  # we've started a new chapter
            assert chapter_number == last_chapter_number + 1
            esfm_text = f"{esfm_text}\n\\c {chapter_number}\n\\nb"
            last_chapter_number = chapter_number
            last_verse_number = last_word_number = 0
        if verse_number != last_verse_number:  # we've started a new verse
            # assert verse_number == last_verse_number + 1 # Not always true (some verses are empty)
            # print(f"{chapter_number}:{last_verse_number} {verse_word_dict}")
            # Create the USFM verse text
            verse_text = ''
            last_row_gloss = ''
            last_gloss_index = -1
            for gloss_index in get_gloss_word_index_list(this_verse_row_list): # Gets the words in GlossOrder
                this_verse_row = this_verse_row_list[gloss_index]
                # HebrewWord = this_verse_row['Word']
                # NOTE: All glosses here include the word number after the word/morphemes, e.g., 'In¦1=beginning¦1'
                this_row_gloss = preform_row_gloss(gloss_index==(last_gloss_index+1), this_verse_row)
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 4:
                    dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"  preform_row_gloss() returned '{this_row_gloss}'" )
                this_row_gloss = remove_repeated_of(last_row_gloss, this_row_gloss)
                if this_row_gloss:
                    verse_text = f"{verse_text}{'' if not verse_text or this_row_gloss[0] in '.,' or this_row_gloss.startswith(FOOTNOTE_START) or this_row_gloss.startswith(XREF_START) else ' '}{this_row_gloss}"
                assert '  ' not in verse_text, f"ERROR1: Have double spaces (marked ‼‼) in {verse_id} verse text: '{verse_text.replace('  ','‼‼')}'"
                last_gloss_index = gloss_index
                if this_row_gloss: last_row_gloss = this_row_gloss # so we skip over empty glosses (like segs like maqaf)
            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 4:
                dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"{verse_id} '{verse_text}'\n" )

            # Do checks
            assert not just_had_insert and not saved_gloss, f'Unconsumed subject phrase in {verse_id}'
            assert not verse_text.startswith(' '), f"{verse_id} '{verse_text}'"
            if verse_text.endswith(' '):
                logging.warning( f"Unexpected space at end in {verse_id}: '{verse_text}'" )
            assert verse_text.count( '(' ) == verse_text.count( ')' ), f"Parentheses mismatch in {verse_id}: '{verse_text}'"
            for characterMarker in BibleOrgSysGlobals.USFMCharacterMarkers:
                assert verse_text.count( f'\\{characterMarker} ') == verse_text.count( f'\\{characterMarker}*'), f"{characterMarker} marker mismatch in {verse_id}: '{verse_text}'"
            illegalWordLinkRegex1Match = illegalWordLinkRegex1.search( verse_text)
            assert not illegalWordLinkRegex1Match, f"illegalWordLinkRegex1 failed before saving {BBB} with '{verse_text[illegalWordLinkRegex1Match.start()-5:illegalWordLinkRegex1Match.end()+5]}'" # Don't want double-ups of wordlink numbers
            illegalWordLinkRegex2Match = illegalWordLinkRegex2.search( verse_text)
            assert not illegalWordLinkRegex2Match, f"illegalWordLinkRegex2 failed before saving {BBB} with '{verse_text[illegalWordLinkRegex2Match.start()-5:illegalWordLinkRegex2Match.end()+5]}'" # Don't want double-ups of wordlink numbers
            assert doubledND not in verse_text, f"Double \\nd in {verse_id}: '{verse_text}'"
            assert  badAddND not in verse_text, f"\\nd inside \\add start {verse_id}: '{verse_text}'"
            assert  badNDAdd not in verse_text, f"\\nd inside \\add end {verse_id}: '{verse_text}'"
            assert  ' ¦' not in verse_text, f"Word number attached to space {verse_id}: '{verse_text}'"
            esfm_text = f"{esfm_text}\n\\v {verse_number} {verse_text}"
            assert '  ' not in esfm_text, f"ERROR1: Have double spaces in esfm text: '{esfm_text[:200]} … {esfm_text[-200:]}'"

            # for index_set in get_gloss_word_index_list(this_verse_row_list):
            #     print(f"{source_id} {index_set=}")
            #     if len(index_set) == 1: # single words -- the normal and easiest case
            #         this_verse_row = this_verse_row_list[index_set[0]]
            #         HebrewWord = this_verse_row['Word']
            #         this_row_gloss = preform_row_gloss(this_verse_row)
            #         if this_row_gloss:
            #             usfm_text = f'{usfm_text} {this_row_gloss}'
            #         assert '  ' not in usfm_text, f"ERROR1: Have double spaces in usfm text: '{usfm_text[:200]} … {usfm_text[-200:]}'"
            #     else: # we have multiple morphemes
            #         sorted_index_set = sorted(index_set) # Some things we display by Hebrew word order
            #         HebrewWord = '='.join(this_verse_row_list[ix]['Word'] for ix in sorted_index_set)
            #         HebrewWord = f'<b style="color:orange">{HebrewWord}</b>'
            #         preformed_word_string_bits = []
            #         last_verse_row = last_glossWord = None
            #         for ix in index_set:
            #             this_verse_row = this_verse_row_list[ix]
            #             some_result = preform_row_gloss(this_verse_row, last_verse_row, last_glossWord)
            #             # if this_verse_row['GlossInsert']:
            #             #     last_glossWord = some_result
            #             # else:
            #             preformed_word_string_bits.append(some_result)
            #             last_verse_row = this_verse_row
            #             # last_glossInsert = last_verse_row['GlossInsert']
            #         preformed_word_string = 'Z'.join(preformed_word_string_bits)
            #         usfm_text = f'{usfm_text} {preformed_word_string}'
            #         assert '  ' not in usfm_text, f"ERROR2: Have double spaces in usfm text: '{usfm_text[:200]} … {usfm_text[-200:]}'"
            last_verse_number = verse_number
    if esfm_text:  # write out the last book
        esfm_text = esfm_text.replace('¶', '¶ ') # Looks nicer maybe
        # Fix any punctuation problems
        esfm_text = esfm_text.replace(',,',',').replace('..','.').replace(';;',';') \
                    .replace(',.','.').replace('.”.”','.”').replace('?”?”','?”')
        assert '  ' not in esfm_text
        assert 'Miʦrayim/Miʦrayim' not in esfm_text
        # We leave in single quotes for now, e.g., didn't (but proper typographical characters should be used for quotes)
        # assert "'" not in esfm_text, f'''Why do we have single quote in {esfm_filepath}: {esfm_text[esfm_text.index("'")-20:esfm_text.index("'")+22]}'''
        assert '"' not in esfm_text, f'''Why do we have double quote in {esfm_filepath}: {esfm_text[esfm_text.index('"')-20:esfm_text.index('"')+22]}'''
        assert esfm_text.count('‘') == esfm_text.count('’'), f"{esfm_text.count('‘')} != {esfm_text.count('’')}"
        assert esfm_text.count('“') == esfm_text.count('”'), f"{esfm_text.count('“')} != {esfm_text.count('”')}"
        esfm_filepath = OT_ESFM_OUTPUT_FOLDERPATH.joinpath( f'{last_BBB}_gloss.ESFM' )
        written = write_esfm_if_changed(esfm_filepath, f"{esfm_text}\n")
        num_written_files += written
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
            vPrint( 'Normal', DEBUGGING_THIS_MODULE,
                    f"  Wrote {esfm_filepath.name}" if written else f"  {esfm_filepath.name} is unchanged; file not rewritten." )
        num_exported_files += 1

    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
        vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"  {num_exported_files} ESFM books prepared: {num_written_files} written, {num_exported_files-num_written_files} unchanged." )
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
        vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"    {wwwwCount:,} word glosses unknown (wwww)" )
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
        vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"    {mmmCount:,} morpheme glosses unknown (mmm)" )
    return num_exported_files > 0
# end of extract_glossed_OSHB_OT_to_ESFM.export_literal_English_gloss_esfm


def get_verse_rows(given_source_rows: List[dict], row_index: int) -> List[list]:
    """
    row_index should be the index of the first row for the particular verse

    Returns a list of rows for the verse
    """
    # print(f"get_verse_rows({row_index})")
    this_verse_row_list = []
    this_verseID = given_source_rows[row_index]['Ref'].split('w')[0]
    if row_index > 0: assert not given_source_rows[row_index-1]['Ref'].startswith( this_verseID )
    for ix in range(row_index, len(given_source_rows)):
        row = given_source_rows[ix]
        row['n'] = ix+1 # Append the row number to the row dictionary
        if row['Ref'].startswith( this_verseID ): # because it has word numbers
            this_verse_row_list.append(row)
        else: # done
            break
    assert this_verse_row_list
    check_verse_rows(this_verse_row_list, stop_on_error=True)
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 4:
        dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"\n{this_verseID} ({len(this_verse_row_list)}) {this_verse_row_list=}")
    return this_verse_row_list
# end of extract_glossed_OSHB_OT_to_ESFM.get_verse_rows


def check_verse_rows(given_verse_row_list: List[dict], stop_on_error:bool=False) -> None:
    """
    Given a set of verse rows, check that all GlossOrder fields are unique if they exist
    """
    gloss_order_list = []
    gloss_order_set = set()
    for row in given_verse_row_list:
        # if not row['GlossOrder']: # We don't have values yet
        #     return
        gloss_order_set.add(row['GlossOrder'])
        assert row['GlossOrder'] not in gloss_order_list, f"{row['GlossOrder']} duplicated with {gloss_order_list=} in {given_verse_row_list=}"
        gloss_order_list.append(row['GlossOrder'])
    if len(gloss_order_set) < len(given_verse_row_list):
        logging.critical(f"ERROR: Verse rows for {given_verse_row_list[0]['VerseID']} have duplicate GlossOrder fields!")
        for some_row in given_verse_row_list:
            logging.error(f"  {some_row['sourceID']} {some_row['Variant']} {some_row['Align']} '{some_row['Koine']}' '{some_row['GlossWord']}' {some_row['GlossOrder']} Role={some_row['Role']} Syntax={some_row['Syntax']}")
        if stop_on_error: gloss_order_fields_for_verse_are_not_unique
# end of extract_glossed_OSHB_OT_to_ESFM.check_verse_rows


def get_gloss_word_index_list(given_verse_row_list: List[dict]) -> List[int]:
    """
    Goes through the verse rows in gloss word order and produces a list of row indexes.
    """
    # print( f"get_gloss_word_index_list( {given_verse_row_list} )")
    assert given_verse_row_list

    verse_id = given_verse_row_list[0]['Ref'].split('w')[0]

    # Make up the display order list for this new verse
    gloss_order_dict = {}
    for index,this_verse_row in enumerate(given_verse_row_list):
        assert this_verse_row['Ref'].startswith( verse_id )
        # print(f"{this_verse_row['Ref']} {this_verse_row['GlossOrder']=}")
        gloss_order_int = int(this_verse_row['GlossOrder'])
        assert gloss_order_int not in gloss_order_dict, f"ERROR: {verse_id} has multiple GlossOrder={gloss_order_int} entries!"
        gloss_order_dict[gloss_order_int] = index
    base_gloss_display_order_list = [index for (_gloss_order,index) in sorted(gloss_order_dict.items())]
    assert len(base_gloss_display_order_list) == len(given_verse_row_list)
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 4:
        dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"\nget_gloss_word_index_list for {verse_id} is got: ({len(base_gloss_display_order_list)}) {base_gloss_display_order_list}")
    return base_gloss_display_order_list

    # these_words_base_display_index_list, result_list = [], []
    # for index in base_gloss_display_order_list:
    #     if 'm' in given_verse_row_list[index]['Type']:
    #         these_words_base_display_index_list.append(index)
    #     elif 'M' in given_verse_row_list[index]['Type']:
    #         these_words_base_display_index_list.append(index)
    #         result_list.append(these_words_base_display_index_list)
    #         these_words_base_display_index_list = []
    #     elif 'w' in given_verse_row_list[index]['Type']:
    #         assert not these_words_base_display_index_list
    #         result_list.append([index])
    # if these_words_base_display_index_list:
    #     print(f"Why did get_gloss_word_index_list() for {given_verse_row_list[0]['Ref']} ({len(given_verse_row_list)} rows)"
    #           f" have left-over words: ({len(these_words_base_display_index_list)}) {these_words_base_display_index_list}"
    #           f" from glossInserts: {[row['GlossInsert'] for row in given_verse_row_list]}")
    # assert not these_words_base_display_index_list # at end of loop
    # # print(f"get_gloss_word_index_list for {verse_id} is returning: ({len(result_list)}) {result_list}")
    # return result_list
# end of extract_glossed_OSHB_OT_to_ESFM.get_gloss_word_index_list


saved_gloss = saved_capitalisation = saved_punctuation = ''
just_had_insert = False


def remove_repeated_of(previous_gloss: str, gloss: str) -> str:
    """Keep 'king_of of_Babylon' from repeating the English preposition.

    Apply the same cleanup to ordinary output and buffered subject phrases.
    The surviving words retain their original word-number links.
    """
    if (gloss.startswith('of¦') and 'of¦' in previous_gloss
            and not previous_gloss.startswith('of¦')
            and previous_gloss.rstrip('¦0123456789').endswith('_of')):
        remainder = gloss[3:].lstrip('0123456789')
        if not remainder:
            return ''
        assert remainder[0] in '_÷', f'Unexpected of-gloss: {gloss!r}'
        return remainder[1:]
    return gloss


def capitalise_gloss(gloss: str) -> str:
    """Capitalise display text after bracket repairs and ESFM markup conversion."""
    return re.sub(r'^((?:\\add [+=><]?)?[\[(_‘“]*)([a-z])',
                  lambda m: m[1] + m[2].upper(), gloss)


SUBJECT_PRONOUN = re.compile( r'(I|you|you\([a-z]+\)|he|she|it|we|they|my|your|your\([a-z]+\)|his|her|its|our|their)' )

def put_infinitive_subject_first( gloss:str, morphology:str ) -> str:
    """
    An infinitive whose final suffix is its subject (flagged GlossInsert '<')
        reads 'returned,he' in Hebrew order: put the pronoun before the stem ('he,returned').

    Only when the comma-separated morpheme glosses line up with the morphemes,
        and the suffix gloss is a bare pronoun (glossers often already wrote 'when,I,bring_cloud').
    """
    pieces, morphologies = gloss.split(','), morphology.split(',')
    if (len(pieces) == len(morphologies) >= 2 and morphologies[-1].startswith('Sp')
    and SUBJECT_PRONOUN.fullmatch(pieces[-1]) and pieces[-2] and not SUBJECT_PRONOUN.fullmatch(pieces[-2])):
        pieces[-2:] = pieces[-1], pieces[-2]
    return ','.join(pieces)
# end of extract_glossed_OSHB_OT_to_ESFM.put_infinitive_subject_first


def preform_row_gloss(consecutive:bool, given_verse_row: Dict[str,str]) -> str: #, last_given_verse_row: Dict[str,str]=None, last_glossWord:str=None) -> str:
    """
    Returns the gloss to display for this word row (may be nothing if we have a current GlossInsert)
        or the left-over preformatted GlossWord (if any)
    The calling function has to decide what to do with it.

    Note: because words and morphemes can be reordered,
            we might now have a word between two morphemes
            or two morphemes between another two morphemes.
    """
    # DEBUGGING_THIS_MODULE = 99
    global saved_gloss, saved_capitalisation, saved_punctuation, just_had_insert, mmmCount, wwwwCount
    if given_verse_row['GlossInsert'] == '_':
        # Every word in a subject NP can be queued, including words with
        # articles/suffixes. Format each independently so it cannot consume the
        # previously queued subject as though it were the receiving verb.
        pending = saved_gloss, saved_capitalisation, saved_punctuation, just_had_insert
        saved_gloss = saved_capitalisation = saved_punctuation = ''
        just_had_insert = False
        try:
            part = preform_row_gloss(consecutive, dict(given_verse_row, GlossInsert=''))
        finally:
            saved_gloss, saved_capitalisation, saved_punctuation, just_had_insert = pending
        part = remove_repeated_of(saved_gloss + saved_punctuation, part)
        saved_gloss = ' '.join(filter(None, (saved_gloss + saved_punctuation, part)))
        saved_punctuation = ''
        just_had_insert = True
        return ''
    if just_had_insert and given_verse_row['RowType'] == 'seg':
        assert given_verse_row['Morphology'] == 'x-maqqef' and not given_verse_row['GlossPunctuation']
        return ''
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 4:
        dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"preform_row_gloss({given_verse_row['Ref']}.{given_verse_row['MorphemeRowList']},"
                f" mg='{given_verse_row['MorphemeGlosses']}' cmg='{given_verse_row['ContextualMorphemeGlosses']}'"
                f" wg='{given_verse_row['WordGloss']}' cwg='{given_verse_row['ContextualWordGloss']}'"
                f" {consecutive=} {saved_gloss=} {saved_capitalisation=} {saved_punctuation=} {just_had_insert=})…") # {last_glossWord=}
    # if given_verse_row['Ref'].startswith('GEN_3:14'): assert False, "We want to stop here"

    gloss = gloss_punctuation = ''
    if given_verse_row['RowType'] in ('seg','note','variant note','alternative note','exegesis note'):
        if given_verse_row['RowType'] == 'seg': # We will ignore all of these
            src = 'SEG'
            # if given_verse_row['Morphology'] == 'x-sof-pasuq':
            #     gloss = f'{gloss}.'
            # else:
            assert given_verse_row['Morphology'] in ('x-maqqef','x-sof-pasuq','x-pe','x-paseq','x-samekh','x-reversednun'), f"Got seg '{given_verse_row['Morphology']}'"
            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 4:
                dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"Ignoring {given_verse_row['Morphology']} seg!" )
            saved_capitalisation = ''
        elif 'note' in given_verse_row['RowType']:
            src = 'NOTE'
            _BBB, CV = given_verse_row['Ref'].split( '_', 1 )
            assert 'w' not in CV
            C, V = CV.split( ':', 1 )
            note_text = given_verse_row['Word'] #.strip() # Fixed upstream
            assert note_text.strip() == note_text
            note_is_versification_adjustment = note_text.startswith('KJB:')
            gloss = f"\\f + \\fr {C}:{V} \\ft {'' if note_is_versification_adjustment else 'OSHB '}{given_verse_row['RowType'][0].upper() if note_is_versification_adjustment else given_verse_row['RowType'][0]}{given_verse_row['RowType'][1:]}: {note_text}\\f*"
        # if saved_gloss:
        #     assert False, "We want to stop here"
        #     assert not gloss # otherwise we'd be losing it
        #     gloss = saved_gloss

    elif ',' in given_verse_row['MorphemeRowList']: # then the word consists of two or more morphemes
        # We give priority to the contextual word gloss (as the word gloss can be overwhelming with so many options e.g., 'on/upon/above/on_account_of')
        src, gloss = select_gloss(given_verse_row)
        if given_verse_row['GlossInsert'] == '<' and src in ('CMG','MG'):
            gloss = put_infinitive_subject_first( gloss, given_verse_row['Morphology'] )
        if gloss:
            # Try to check and clean up the gloss a bit
            assert '.' not in gloss,  f"{src=} {gloss=} {given_verse_row}"
            all_glosses = f'{given_verse_row['ContextualWordGloss']} {given_verse_row['WordGloss']} {given_verse_row['ContextualMorphemeGlosses']} {given_verse_row['MorphemeGlosses']}'
            if 'behold' in all_glosses and 'to,behold' not in all_glosses and 'they,behold' not in all_glosses \
            and ',see' not in all_glosses and 'observe' not in all_glosses and 'attention' not in all_glosses:
                gloss = gloss.replace( 'there', 'THERE' ).replace( 'here', 'HERE' )
                # print( f"{given_verse_row['Ref']} {gloss=} {all_glosses=}" )
                # if '/lo/' not in gloss and 'wow' not in gloss and 'HERE' not in gloss and '!' not in gloss: assert False, "We want to stop here"
            # assert '_~_' not in gloss,  f"{given_verse_row}" # {'Ref': 'GEN_6:19w10', 'OSHBid': '01cUx', 'RowType': '', 'MorphemeRowList': '3667,3668', 'Strongs': 'l,2421', 'CantillationHierarchy': '', 'Morphology': 'R,Vhc', 'Word': 'לְ,הַחֲיֹ֣ת', 'NoCantillations': 'לְ,הַחֲיֹת', 'MorphemeGlosses': 'to,keep_~_alive', 'ContextualMorphemeGlosses': '', 'WordGloss': '', 'ContextualWordGloss': '', 'GlossCapitalisation': '', 'GlossPunctuation': '', 'GlossOrder': '190', 'GlossInsert': '', 'n': 2585}
            gloss =  (
                gloss.replace( '_~_', '_' ) # TODO: What did these mean? Place to insert direct object, e.g, make_~_great,him ???
                # assert '==' not in gloss,  f"{given_verse_row}" # {'Ref': 'GEN_4:6w8', 'OSHBid': '012B3', 'RowType': '', 'MorphemeRowList': '2149,2150,2151', 'Strongs': 'c,l,4100', 'CantillationHierarchy': '0.0', 'Morphology': 'C,R,Ti', 'Word': 'וְ,לָ֖,מָּה', 'NoCantillations': 'וְ,לָ,מָּה', 'MorphemeGlosses': 'and,to/for,why', 'ContextualMorphemeGlosses': '', 'WordGloss': 'and=for=what?', 'ContextualWordGloss': 'and==why?', 'GlossCapitalisation': '', 'GlossPunctuation': '', 'GlossOrder': '120', 'GlossInsert': '', 'n': 1465}
               .replace( '==', '=' ).replace( ',?,', ',' ).replace( ',,', ',' ) # TODO: How/Why do we have these?
                #  We want BEHOLD to retain this .replace( '!', '' )
                .replace( '=?', '' ).replace( '?', '' ) # e.g., on gloss for 'behold!', 'what?', 'will_you(fs)_be_drunk=?'
            )
            # assert '.' not in gloss and '!' not in gloss, f"{given_verse_row}"
            while gloss.endswith( '~' ): gloss = gloss[:-1] # Remove any trailing tildes
            while gloss.startswith( '_' ): gloss = gloss[1:] # Remove any leading underline separators
            while gloss.startswith( ',' ): gloss = gloss[1:] # Remove any leading comma separators
            while gloss.endswith( ',' ): gloss = gloss[:-1] # Remove any trailing comma separators
            while gloss.startswith( '=' ): gloss = gloss[1:] # Remove any leading equal sign separators
        if gloss:
            assert gloss[0]!=',' and gloss[-1]!=',', f"{given_verse_row=}" # Shouldn't be at start or end of word
            assert gloss[0]!='=' and gloss[-1]!='=', f"{given_verse_row=}" # Shouldn't be at start or end of word
            assert gloss[0]!='÷' and gloss[-1]!='÷', f"{given_verse_row=}" # Shouldn't be at start or end of word
        else: # no gloss
            gloss = 'mmm' # This sequence doesn't occur in any words
            mmmCount += 1
            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 3:
                vPrint( 'Info', DEBUGGING_THIS_MODULE, f"{given_verse_row['Ref']}.{given_verse_row['MorphemeRowList']},"
                                            f" needs a word gloss for '{given_verse_row['Word']}'"
                                            f" (from '{given_verse_row['NoCantillations']}')" )

        wn = f"¦{given_verse_row['n']}"

        gloss = make_gloss_adjustments_and_append_word_number( gloss, wn, given_verse_row['Ref'] )
        if 'S' in given_verse_row['GlossCapitalisation'] \
        or (just_had_insert and 'S' in saved_capitalisation): # Start of Sentence
            gloss = capitalise_gloss(gloss)
        if just_had_insert:
            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 3:
                dPrint( 'Info', DEBUGGING_THIS_MODULE, f"Have insert with {gloss=}" )
            assert not saved_capitalisation
            # Insert after every prefix, including mixed separators in a
            # gloss such as 'and=when,he_came'. Underscores normally join the
            # English words of a single morpheme, so retain only the old
            # unambiguous one-underscore fallback when no boundary is marked.
            # (The '=' of an '\add =was\add*' added copula is a code, not a morpheme separator, so hide it here.)
            maskedGloss = gloss.replace( '\\add =', '\\add \x00' ) # Same length, so the indexes still apply to gloss
            boundary = max(maskedGloss.rfind(separator) for separator in '=,÷')
            # A verb with pronoun suffixes (e.g. 'and=he_struck=him') takes the subject
            #   before its stem, not before its last suffix, when the gloss pieces line up with the morphemes.
            morphologies = given_verse_row['Morphology'].split(',')
            stem = next((n for n,morphology in enumerate(morphologies) if re.match(r'[HA]?V', morphology)), None)
            separators = [n for n,char in enumerate(maskedGloss) if char in '=,÷']
            if stem and stem < len(morphologies) - 1 and len(separators) == len(morphologies) - 1:
                boundary = separators[stem-1]
            joiner = '='
            if boundary < 0 and gloss.count('_') == 1:
                boundary, joiner = gloss.index('_'), '_'
            assert boundary >= 0, f"No prefix boundary for subject insertion in {given_verse_row['Ref']}: {gloss!r}"
            gloss = f'{gloss[:boundary]}{joiner} {saved_gloss}{saved_punctuation} {joiner}{gloss[boundary+1:]}'
            saved_gloss = saved_capitalisation = saved_punctuation = ''
            just_had_insert = False

    else: # it's only a single morpheme word
        assert not just_had_insert
        # We tried giving priority to the word glosses but they're far too wordy, e.g., 'on/upon/above/on_account_of'
        # wordGloss = ( given_verse_row['WordGloss']
        #                 if given_verse_row['WordGloss'] and not given_verse_row['WordGloss'][-1].isdigit() # Try to avoid fields like '1,000'
        #             else given_verse_row['ContextualWordGloss'] if given_verse_row['ContextualWordGloss'] # Give priority to word gloss for OET-LV as it's less interpreted
        #             else given_verse_row['WordGloss'] )
        # We give priority to the contextual word gloss (as the word gloss can be overwhelming with so many options e.g., 'on/upon/above/on_account_of')
        #   but we'll add that extra info to our word pages
        src,wordGloss = select_gloss(given_verse_row)
        wordGloss = ( wordGloss
                        # .replace( '!', '' ) # e.g., on gloss for 'behold!', 'what?'
                        .replace( '?', '' )
                        .replace( '==', '=' ).replace( ',,', ',' ) # TODO: How/Why do we have these?
                        .replace( '_~_', '_' ) # We don't seem to have a need for these place-holders (but we went back from word glosses to contextual glosses)
                    )
        while wordGloss.startswith( '_' ): wordGloss = wordGloss[1:] # Remove any leading underline separators
        if not wordGloss:
            wordGloss = 'wwww' # Sequence doesn't occur in any English words so easy to find
            wwwwCount += 1
            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 3:
                vPrint( 'Info', DEBUGGING_THIS_MODULE, f"{given_verse_row['Ref']}.{given_verse_row['MorphemeRowList']},"
                                                f" needs a word gloss for '{given_verse_row['Word']}'"
                                                f" (from '{given_verse_row['NoCantillations']}')" )
        wn = f"¦{given_verse_row['n']}"

        wordGloss = make_gloss_adjustments_and_append_word_number( wordGloss, wn, given_verse_row['Ref'] )
        if 'S' in given_verse_row['GlossCapitalisation']:
            wordGloss = capitalise_gloss(wordGloss)

        if saved_gloss: # we must have reordered glosses with a word now between morphemes
            assert False, "We want to stop here"
            gloss = f'{saved_gloss}= {wordGloss}'
            saved_gloss = '' # Used it
            if 'S' in saved_capitalisation:
                gloss = capitalise_gloss(gloss)
                saved_capitalisation = ''
            just_had_insert = True
        else: # no saved gloss -- just an ordinary word
            assert not saved_capitalisation
            gloss = wordGloss
            saved_capitalisation = given_verse_row['GlossCapitalisation']


    if gloss:
        # if saved_capitalisation: print(f"{saved_capitalisation=}")
        if 'S' in saved_capitalisation:
            # print(f"Capitalise ({saved_capitalisation}) '{gloss}'")
            gloss = capitalise_gloss(gloss)
            # print( f"  Now '{gloss}'")
            saved_capitalisation = ''
    gloss_punctuation = given_verse_row['GlossPunctuation']

    # if given_verse_row['Ref'].startswith('GEN_1:4'): assert False, "We want to stop here"
    result = f"{gloss}{gloss_punctuation}"
    assert '!¦' not in result, f"{given_verse_row} {result=}"
    return result
# end of extract_glossed_OSHB_OT_to_ESFM.preform_row_gloss


def make_gloss_adjustments_and_append_word_number( original_gloss:str, wn:str, ref:str ) -> str:
    """
    Makes adjustments to gloss 'words' (i.e., glosses of Hebrew words)
        and adds the word number(s)

    gloss can include things like 'he_created', 'the=earth/land', 'And=the=earth', '[was]_over', and '[is]'

    ref is only required for user messages

    Returns fields like: 'he¦2_created¦2', 'the¦7=earth/land¦7', 'And¦9=the¦9=earth¦9', and XXX
    """
    # print( f"make_gloss_adjustments_and_append_word_number( {gloss=}, {wn=} )")
    assert original_gloss
    assert wn[0] == '¦' and wn[1:].isdigit()

    gloss = original_gloss
    if gloss == '_': # Why do we have these? TODO: Should they be hyphens (for untranslated words)?
        logging.critical( f"Refusing to add {ref} word number {wn=} to {gloss=}" )
        assert False, "We want to stop here" # Maybe it doesn't actually occur???
        return gloss # Don't want a word number on this

    originalGloss = gloss # Used for error/warning messages

    # Do some early changes/fixes
    if gloss.count('(') > gloss.count(')'):
        gloss = ( gloss
                .replace( '(for,', '(for),' ) # 2026-04-14 ???
                .replace( '(has,', '(has),' ) # 2026-04-14 ???
                .replace( '(in,', '(in),' ) # Not totally sure that it should be square brackets 2026-03-19 ???
                .replace( '(into,', '(into),' ) # Not totally sure that it should be square brackets 2026-03-19 ???
                .replace( '(of,', '(of),' ) # 2026-04-14 ???
                .replace( '(to,', '(to),' ) # 2026-04-14 ???
                .replace( '(with,', '(with),' ) # Not totally sure that it should be square brackets 2026-03-19 ???
                )
    if gloss.count('[') > gloss.count(']'):
        gloss = ( gloss
                .replace( '[has,', '[has],' ) # 2026-04-14 ???
                .replace( '[we,', '[we],' ) # 2026-03-19 ???
                .replace( '[will,', '[will],' ) # 2026-03-19 ???
                )
    gloss = ( gloss
                .replace( '_[masc]', '(m)' ).replace( '_[fem]', '(f)' )
                .replace( 'todrink', 'to_drink') # Not sure why this systematic error is in there ???
                .replace( 'forhelp', 'for_help') # Not sure why this systematic error is in there ???
                # .replace( '[will,among_', '[will],among_' ) # Seems weird 2026-03-19 ???
                # .replace( '[will,at_', '[will],at_' ) # Seems weird 2026-03-19 ???
                # .replace( '[will,by_', '[will],by_' ) # Seems weird 2026-03-19 ???
                # .replace( '[will,in_', '[will],in_' ) # Seems weird 2026-03-19 ???
                # .replace( '[will,like_', '[will],like_' ) # Seems weird 2026-03-19 ???
                # .replace( '[will,on_', '[will],on_' ) # Seems weird 2026-03-19 ???
                # .replace( '[will,to_', '[will],to_' ) # Seems weird 2026-03-19 ???
                # .replace( '[has,to_', '[has],to_' ) # Seems weird 2026-03-19 ???
                # .replace( '(for,yourself', '[for],yourself' ) # 2026-04-14 ???
                # .replace( '(of,[the]_Baal', '[of],[the]_Baal' ) # 2026-04-14 ???
                # .replace( '(to,the,Galilee', '[to],the,Galilee' ) # 2026-04-14 #180645 ???
                # .replace( '(of,[the]_ninth', '[of],[the]_ninth' ) # 2026-04-14 #181358 ???
                # .replace( '(of,[the]_seventh', '[of],[the]_seventh' ) # 2026-04-14 ¦219889 ???
                # .replace( '(for,themselves', '[for],themselves' ) # 2026-04-14 ¦236155 ???
                # .replace( '(for,', '[for],' ) # 2026-04-14 ???
                # .replace( '(has,', '[has],' ) # 2026-04-14 ???
                # .replace( '(in,', '[in],' ) # Not totally sure that it should be square brackets 2026-03-19 ???
                # .replace( '(into,', '[into],' ) # Not totally sure that it should be square brackets 2026-03-19 ???
                # .replace( '(of,', '[of],' ) # 2026-04-14 ???
                # .replace( '(to,', '[to],' ) # 2026-04-14 ???
                # .replace( '[we,', '[we],' ) # 2026-03-19 ???
                # .replace( '[will,', '[will],' ) # 2026-03-19 ???
                # .replace( '(with,', '[with],' ) # Not totally sure that it should be square brackets 2026-03-19 ???
                .replace( 'to,who]', 'to,[who]' ) # 2026-03-19 ???
                # .replace( '(in,life', '[in],life' ) # Not totally sure that it should be square brackets 2026-03-19 ???
                # .replace( '(to,Baal', '[to],Baal' ) # 2026-03-19 ???
                # .replace( 'and,(to,Ashtaroth', 'and,[to],Ashtaroth' ) # 2026-03-19 ???
                # .replace( '(to,gold', '[to],gold' ) # 2026-03-19 ???
                # .replace( 'and,(to,silver', 'and,[to],silver' ) # 2026-03-19 ???
                # .replace( '(to,everyone', '[to],everyone' ) # 2026-03-19 ???
                # .replace( '(in,chariotry', '[in],chariotry' ) # 2026-03-19 ???
                # .replace( '(in,horses', '[in],horses' ) # 2026-03-19 ???
                # .replace( '(to,breath', '[to],breath' ) # 2026-03-19 ???
                # .replace( '(to,mockers', '[to],mockers' ) # 2026-03-19 ???
                # .replace( '(to,discernment', '[to],discernment' ) # 2026-03-19 ???
                # .replace( '(to,[one_who_is]_poor', '[to],[one_who_is]_poor' ) # 2026-03-19 ???
                # .replace( '(to,youth', '[to],youth' ) # 2026-03-19 ???
                # .replace( '(with,songs', '[with],songs' ) # 2026-03-19 ???
                # .replace( '(in,wealth', '[in],wealth' ) # 2026-03-19 ???
                # .replace( 'and,(to,Ashtaroth', 'and,[to],Ashtaroth' ) # 2026-03-19 ???
                # .replace( '(to,many_[people]', '[to],many_[people]' ) # 2026-03-19 ???
                # Why do these next ones give problems like:
                #   WordNumberError: Failed to split-off word number from wordWithNumber='day¦3268one¦3268'
                .replace( '[were]_the,faces', '[were]_the_faces' ) # 2026-03-19 Why???
                .replace( '[which],covers', '[which]_covers' ) # 2026-03-19 Why???
                # .replace( 'day,one', 'day_one' ) # GEN 2026-03-19 Why???
                # .replace( 'belong,to', 'belong_to' ) # GEN 2026-03-19 Why???
             )
    if gloss.startswith( 'be]') or gloss.startswith( 'been]') or gloss.startswith( 'who]') or gloss.startswith( 'those_who]'): gloss = f'[{gloss}' # Append missing opening bracket
    if gloss.endswith('the_[one') or gloss.endswith('[who') or gloss.endswith('[will') or gloss.endswith('[those') or gloss.endswith('[one') or gloss.endswith('[have') or gloss.endswith('[has') or gloss.endswith('[had') or gloss.endswith('[are'):
        gloss = f'{gloss}]' # Append missing final closing bracket
    if ' ' in gloss:
        logging.critical( f"Replacing {ref} space(s) with underline in {gloss=} at {wn=}" )
        gloss = gloss.replace( ' ', '_' )
    if gloss.endswith( '_' ):
        logging.critical( f"Removing {ref} final underline from {gloss=} at {wn=}" )
        gloss = gloss[:-1]
    assert '__' not in gloss

    assert gloss.count( '(' ) == gloss.count( ')' ), f"Parentheses mismatch in {ref} {gloss=} from {originalGloss=}, {wn=}"
    if '[' in gloss:
        # print( f"Have square brackets in {gloss=}, {wn=} )")
        assert gloss.count('[') == gloss.count(']'), f"Unmatched brackets {ref} {gloss=} from {originalGloss=}"
        # TODO: Are '[which],swarms' and 'in,[month]' and 'at,[time]' outlyers ????
        # assert '_' in gloss \
        # or gloss.endswith('[s]') or gloss.endswith('[es]') or gloss.endswith('[en]') or gloss.endswith('[ren]') or gloss.endswith('[question]') \
        # or '[which]' in gloss or '[month]' in gloss, \
        #                 f"Unusual gloss with square brackets {gloss=}, {wn=}" # e.g., 'plant[s]', 'citi[es]', 'ox[en]', 'child[ren]', 'are=you(ms)=[question]'
        for compound,newCompoundList in ( ('the_one',('the','one')),
                                         ('is_it',('is','it')), ('is_the',('is','the')),
                                            ('is_one_who',('is','one_who')),('one_who_is',('one_who','is')),
                                            ('was_the',('was','the')), ('are_the',('are','the')),
                                         ('I_am',('I','am')),('I_was',('I','was')),
                                            ('he_is',('he','is')),('he_was',('he','was')),
                                            ('it_is',('it','is')),('it_was',('it','was')),
                                            ('they_are',('they','are')),('they_were',('they','were')),('they_will_be',('they','will_be')),
                                            ('you_are_too',('you','are','too')),('you_all_are',('you_all','are')),('you_were',('you','were')),
                                         ('are_things',('are','things')), ('are_those',('are','those')),
                                         ('who_will',('who','will')),('who_is',('who','is')),('who_are',('who','are')),
                                            ('which_is',('which','is')),
                                        ('someone_will_be',('someone','will_be')),('someone_has_been',('someone','has_been')),
                                        ('will_be_the',('will_be','the')),
                                         ):
            assert len(newCompoundList) <= compound.count( '_' ) + 1
            gloss = gloss.replace( f'[{compound}]', f'[{']_['.join(newCompoundList)}]' )
        # print( f"make_gloss_adjustments_and_append_word_number: after compound action: {gloss=} from {originalGloss=}")
        # Pronouns split off the front of compounds above (e.g., '[it_was]' -> '[it]_[was]') become plain \\add spans
        for pronoun in ('I','he','it','they','you','you_all','someone'):
            gloss = gloss.replace( f'[{pronoun}]_[', f'\\add {pronoun}\\add*_[' )
        for article in ('the','a','those'):
            gloss = gloss.replace( f'[{article}]', f'\\add +{article}\\add*' )
        for copula in ('is','was','am','are','does','will','will_be','did','were','has_been','have_been','be','are_being'):
            gloss = gloss.replace( f'[{copula}]', f'\\add ={copula}\\add*' ) # '=' is the added copula code ('+' is for articles)
        for implied in ('one','ones','thing','things','person','people',
                        'animal','woman','men','measures','city','portion','cubits','wings','part','stone','time','craftsmen','nations'):
            gloss = gloss.replace( f'[{implied}]', f'\\add >{implied}\\add*' )
        gloss = gloss.replace( '_[it]', '_\\add >it\\add*' ) # Can also occur at beginning of word, but don't want that one
        if '[' in gloss.replace('[s]','').replace('[es]','').replace('[en]','').replace('[ren]','').replace('[question]',''): # still
            logging.warning( f"make_gloss_adjustments_and_append_word_number: still have square brackets in {ref} {wn=} {gloss=} from {original_gloss=}" )
            gloss = gloss.replace( '[', '\\add ' ).replace( ']', '\\add*' )
        # Now check the nesting is correct
        startIx = inCount = 0
        while True:
            openIx = gloss.find( '\\add ', startIx )
            if openIx == -1: openIx = 999_999_999
            closeIx = gloss.find( '\\add*', startIx )
            if closeIx == -1: closeIx = 999_999_999
            if openIx == closeIx:
                assert openIx == 999_999_999
                assert inCount == 0
                break
            if openIx < closeIx:
                inCount += 1
                assert inCount == 1, f"Bad nesting in {ref} {gloss=} from {originalGloss=}, {wn=}"
                startIx = openIx + 3
            else:
                assert closeIx < openIx
                inCount -= 1
                assert inCount == 0, f"Bad nesting in {ref} {gloss=} from {originalGloss=}, {wn=}"
                startIx = closeIx + 3

    # Change 'behold' -- uUse capitals instead of exclamation marks
    # if '!' in gloss: print( f"make_gloss_adjustments_and_append_word_number AAA has {wn} {gloss=}" )
    gloss = gloss.replace( 'Behold/lo/see!', 'BEHOLD/LO/SEE' ).replace( 'There!', 'THERE' ).replace( 'Here!', 'HERE' ) \
                    .replace( 'behold/lo/see!', 'BEHOLD/LO/SEE' ).replace( 'there!', 'THERE' ).replace( 'here!', 'HERE' ) \
                    .replace( 'behold', 'BEHOLD' ).replace( 'wow', 'WOW' ) \
                    .replace( 'now!', 'NOW' ).replace( 'unclean!', 'UNCLEAN' ) \
                    .replace( '!', '' ) # Otherwise just get rid of (interpreted) exclamation marks in the LV

    # Append the word (row) number(s) and replace comma morpheme separator
    #   (but don't treat the '=' added copula code, e.g., '\\add =was\\add*', as an '=' morpheme separator)
    gloss = gloss.replace( '\\add =', 'PROTECTCOPULAADD' )
    gloss = f"{gloss.replace('=', f'{wn}=')
                    .replace('*,','PROTECTASTERISKFROMWORDNUMBER').replace(',', f'{wn}÷').replace('PROTECTASTERISKFROMWORDNUMBER','*÷')
                    .replace('\\add*', f'{wn}\\add*')
                    .replace('\\add*_', 'PROTECTADD')
                    .replace('~_', 'PROTECTED')
                    .replace('_', f'{wn}_')
                    .replace('PROTECTED', '~_')
                    .replace('PROTECTADD', '\\add*_')}"
    # if gloss.endswith( '!' ): gloss = f'{gloss[:-1]}{wn}!'
    if not gloss.endswith( '*' ): gloss = f'{gloss}{wn}'
    gloss = gloss.replace( 'PROTECTCOPULAADD', '\\add =' )
    # Now take the word number(s) back off the articles and copulas that the English needed,
    #   e.g., '\\add =was¦14\\add*_over¦14' -> '\\add =was\\add*_over¦14'
    gloss = addedArticleOrCopulaRegex.sub( lambda match: match.group(0).replace( wn, '' ), gloss )

    # if '\\add' in gloss:
    #     print( f"    Returning {gloss=} from ( {originalGloss=}, {wn=} )")
    assert f' {wn}' not in gloss, f"make_gloss_adjustments_and_append_word_number: wrongly placed {ref} {gloss=} from {originalGloss=}"
    assert f'*{wn}' not in gloss, f"make_gloss_adjustments_and_append_word_number: wrongly placed {ref} {gloss=} from {originalGloss=}"
    assert f'_{wn}' not in gloss, f"make_gloss_adjustments_and_append_word_number: wrongly placed {ref} {gloss=} from {originalGloss=}"
    assert f'{wn}{wn}' not in gloss, f"make_gloss_adjustments_and_append_word_number: bad {ref} {gloss=} from {originalGloss=}"
    assert f'{wn[1:]}¦' not in gloss, f"make_gloss_adjustments_and_append_word_number: messed up {ref} {gloss=} from {originalGloss=}"
    assert '!¦' not in gloss, f"make_gloss_adjustments_and_append_word_number: messed up {ref} {gloss=} from {originalGloss=}"
    return gloss
# end of extract_glossed_OSHB_OT_to_ESFM.make_gloss_adjustments_and_append_word_number


if __name__ == '__main__':
    # from multiprocessing import freeze_support
    # freeze_support() # Multiprocessing support for frozen Windows executables

    # Configure basic Bible Organisational System (BOS) set-up
    parser = BibleOrgSysGlobals.setup( SHORT_PROGRAM_NAME, PROGRAM_VERSION, LAST_MODIFIED_DATE )
    BibleOrgSysGlobals.addStandardOptionsAndProcess( parser )

    main()

    BibleOrgSysGlobals.closedown( PROGRAM_NAME, PROGRAM_VERSION )
# end of extract_glossed_OSHB_OT_to_ESFM.py
