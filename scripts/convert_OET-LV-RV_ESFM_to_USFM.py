#!/usr/bin/env -S uv run
# -\*- coding: utf-8 -\*-
# SPDX-License-Identifier: MPL-2.0
#
# convert_OET-LV-RV_ESFM_to_USFM.py
#
# Script to delete word numbers and additional formatting out of the OET-RV and OET-LV.
#
# Copyright (C) 2023-2026 Robert Hunt
# Author: Robert Hunt <Freely.Given.org+OET@gmail.com>
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""
Script to convert OET ESFM files with word numbers back to simple USFM files.

TODO: Doesn't delete the \\rem ESFM headers yet

OET-RV line-start characters:
    Four special characters can occur at the very start of an OET-RV text line,
        i.e., after any paragraph/poetry marker and/or verse number,
        e.g., '\\q1 ≈…', '\\v 13 ≈…', '\\q2 \\v 4 →…', '\\v 17 ⇔…':
            ≈ synonymous parallelism (the second line repeats a similar thought)
            ^ antithetic parallelism (the second line says the opposite)
            → synthetic parallelism (the second line gives the result or conclusion)
            ⇔ the OET-RV swapped the clause order of the verse (only for our word-connecting software)
    These are OUTSIDE of any \\add span, so are different from the '\\add ≈' and '\\add ^' codes.
    All four are removed from the exported USFM.
    (The '\\bd ≈\\bd*', etc. in the book introductions that explain the symbols are left untouched.)


CHANGELOG:
    2024-05-15 Added OT conversion and removed \\untr sets
    2024-05-17 Removed more OET-RV additions
    2025-03-03 Add /nb after OET-LV chapter numbers
    2025-12-14 Add DC books
    2026-03-19 Remove new ⇔ ESFM character (marking verse that's reordered in the OET-RV)
    2026-05-08 Upgraded to bos_books_codes_py
    2026-05-31 Handle (remove) Psalm/Song thematic colouring markers
    2026-06-11 Handle new % (changed person) \\add format
    2026-08-24 Handle \\+add format
    2026-08-30 Remove superfluous print output
    2026-09-14 Add warning about editing exported file
    2026-09-26 Handle new ! (alternate name) \\add format
    2026-11-25 Remove all four OET-RV line-start characters (≈ ^ → ⇔) after any paragraph marker and/or verse number
    2026-12-27 Handle $ (updated measure) \\add format, and stop if any unknown \\add format character is left
    2026-12-28 Also write USFM files with Strong's numbers into exportedFiles/strongsUSFM/
    2026-12-29 Rename the \\untr (untranslated word) marker to \\zuntr, because USFM reserves \\z… for custom markers
                    and the additional headings are now \\zalt_s1, etc. instead of \\rem /s1, etc.
"""
from pathlib import Path
import re
import logging

from BibleOrgSys import BibleOrgSysGlobals
from BibleOrgSys.BibleOrgSysGlobals import vPrint, fnPrint, dPrint, BOOKLIST_OT39, BOOKLIST_NT27, BOOKLIST_66, BOOKLIST_88
import bos_books_codes_py


LAST_MODIFIED_DATE = '2026-12-29' # by RJH
SHORT_PROGRAM_NAME = "convert_OET-LV-RV_ESFM_to_USFM"
PROGRAM_NAME = "Convert OET LV & RV ESFM files to USFM"
PROGRAM_VERSION = '0.75'
PROGRAM_NAME_VERSION = f'{SHORT_PROGRAM_NAME} v{PROGRAM_VERSION}'

DEBUGGING_THIS_MODULE = False


project_folderpath = Path(__file__).parent.parent # Find folders relative to this module
# FG_folderpath = project_folderpath.parent # Path to find parallel Freely-Given.org repos
OET_LV_OT_ESFM_FolderPath = project_folderpath.joinpath( 'derivedTexts/auto_edited_OT_ESFM/' )
OET_LV_NT_ESFM_FolderPath = project_folderpath.joinpath( 'derivedTexts/auto_edited_VLT_ESFM/' )
OET_RV_ESFM_FolderPath = project_folderpath.joinpath( 'translatedTexts/ReadersVersion/' )
assert OET_LV_OT_ESFM_FolderPath.is_dir() and OET_LV_NT_ESFM_FolderPath.is_dir() and OET_RV_ESFM_FolderPath.is_dir()
cleaned_USFM_FolderPath = project_folderpath.joinpath( 'exportedFiles/cleanedUSFM/' )
OET_LV_USFM_OutputFolderPath = cleaned_USFM_FolderPath.joinpath( 'LiteralVersion/' )
OET_RV_USFM_OutputFolderPath = cleaned_USFM_FolderPath.joinpath( 'ReadersVersion/' )
strongs_USFM_FolderPath = project_folderpath.joinpath( 'exportedFiles/strongsUSFM/' ) # The same as the cleaned USFM but with Strong's numbers
OET_LV_Strongs_OutputFolderPath = strongs_USFM_FolderPath.joinpath( 'LiteralVersion/' )
OET_RV_Strongs_OutputFolderPath = strongs_USFM_FolderPath.joinpath( 'ReadersVersion/' )
assert cleaned_USFM_FolderPath.is_dir() and OET_LV_USFM_OutputFolderPath.is_dir() and OET_RV_USFM_OutputFolderPath.is_dir()


ESFMWordNumberRegex = re.compile( '¦[1-9][0-9]{0,5}(?:\\+[1-9][0-9]{0,5})*' ) # 1..6 digits, optionally '+'-joined, e.g., 'Israelis¦25551+25552' where one OET-RV word translates several source words
ESFMNakedChapterRegex = re.compile( '\\\\c ([1-9][0-9]{0,2})\n\\\\v ', re.MULTILINE)
# The OET-RV line-start characters (see above), after any paragraph/poetry marker and/or verse number
#   Group 1 is the part of the line to keep (a line can't start with an '\\add ≈' or '\\add ^' span)
lineStartCharacterRegex = re.compile( r'^((?:\\(?!add )[a-z]+[0-9]* )?(?:\\v [0-9]+\S* )?)[≈^→⇔]', re.MULTILINE )
# After the known format characters have been removed, an \\add span should only start with a letter, digit, or normal punctuation (or 😀)
#   so anything else is probably a new format character that needs to be handled below
leftoverAddFormatRegex = re.compile( r'\\\+?add [^\w\s\\(),.;:‘’“”—–/😀-][^\\\n]{0,30}' )
STRONGS_WORD_CHARS = r"(?:[^\W_]|[’'ʼˊ˒˓˱˲\-‑\u0300-\u036F])+"
strongsWordRegex = re.compile( # Group 1 is the word, and group 2 is the word number(s)
    rf'({STRONGS_WORD_CHARS}(?:/\([^()\s¦]*\))?|\([^()\s¦\\]*\)|[^\s¦\\_=÷“‘—\[*/][^\s¦\\_=÷“‘—\[*]*)¦([0-9]+(?:\+[0-9]+)*)' )
strongsSeparatorRegex = re.compile( r'[ _=÷/\-]' ) # Can be between words with the same number
strongsFieldRegex = re.compile( r'\\(\+?)w ([^|\\]*)\|strong="[^"]*"\\\1w\*' )
characterMarkerRegex = re.compile( r'\\\+?([a-z]+[0-9]*)(\*?)' )
# USFM character markers that are used in the OET (so \\w fields inside them have to be nested, i.e., \\+w)
CHARACTER_MARKERS = { 'add','bd','bdit','bk','em','it','jmp','nd','no','ord','pn','qac','qs','qt','sc','sig','sls','sup','tl','wj' }
# If only words like these are tagged with the number of a noun, verb, or adjective, then they're just translating its prefix or suffix, etc.
#   e.g., 'But' in JNA 1:3 where the Hebrew has the conjunction joined onto the verb 'arose'
#   (Not 'is', 'have', etc., because they're often the actual verb)
SMALL_WORDS = { 'a','an','the', 'and','but','so','then','or','now','also','because','that','when','while','as','if', 'which','who','whom','whose',
    'of','to','for','from','in','into','on','at','by','with','like','than','through',
    'i','me','my','we','us','our','you','your','he','him','his','she','her','it','its','they','them','their', 'there','this','these','those' }


def loadStrongsNumbers( folderpath:Path, filename:str ) -> list[tuple[str,bool]]:
    """
    Load the Strong's numbers from the given word table.

    Returns a list (indexed by word number) of 2-tuples:
        Strong's number (or an empty string if there isn't one), e.g., H3068
        True if it's a noun, verb, or adjective
    """
    lines = folderpath.joinpath( filename ).read_text( encoding='utf-8' ).rstrip( '\n' ).split( '\n' )
    columns = lines[0].split( '\t' )
    results:list[tuple[str,bool]] = [('',False)] # Because the header line is word number zero
    if 'Strongs' in columns: # Hebrew, with the prefixes, etc. separated by commas, e.g., 'c,1254 a' and 'C,Vqw3ms'
        strongsIx, morphologyIx = columns.index( 'Strongs' ), columns.index( 'Morphology' )
        for line in lines[1:]:
            fields = line.split( '\t' )
            for number,morphology in zip( fields[strongsIx].split( ',' ), fields[morphologyIx].split( ',' ) ):
                if (match := re.match( r'[0-9]+', number )):
                    results.append( (f'H{int(match.group())}', morphology[:1] in ('N','V','A')) )
                    break
            else: results.append( ('',False) )
    elif 'StrongsExt' in columns: # Greek, with an extra digit on the end (and it's not a real Strong's number if that's not zero)
        strongsIx, roleIx = columns.index( 'StrongsExt' ), columns.index( 'Role' )
        for line in lines[1:]:
            fields = line.split( '\t' )
            number = fields[strongsIx]
            results.append( (f'G{int(number[:-1])}', fields[roleIx] in ('N','V','A','S')) if re.fullmatch( r'[0-9]+0', number ) else ('',False) )
    else: results += [('',False)] * (len(lines)-1) # The DC word table doesn't have Strong's numbers
    return results
# end of convert_OET-LV-RV_ESFM_to_USFM.loadStrongsNumbers


def addStrongsNumbers( text:str, strongsNumbers:list[tuple[str,bool]] ) -> tuple[str,int]:
    """
    Turn the ESFM word numbers into USFM word fields with Strong's numbers, e.g., Yahweh¦370574 to \\w Yahweh|strong="H3068"\\w*
        Neighbouring words with the same number go into the same field, e.g., \\w to run|strong="H1272"\\w*

    Returns the new text and the number of fields.
    """
    fieldCount = 0
    newLines = []
    for line in text.split( '\n' ):
        groups:list[list] = [] # Lists of start index, end index, word numbers string, words
        for match in strongsWordRegex.finditer( line ):
            if groups and groups[-1][2]==match.group( 2 ) and strongsSeparatorRegex.fullmatch( line[groups[-1][1]:match.start()] ):
                groups[-1][3] += line[groups[-1][1]:match.start()] + match.group( 1 )
                groups[-1][1] = match.end()
            else: groups.append( [match.start(), match.end(), match.group( 2 ), match.group( 1 )] )
        newLine, lastIndex = '', 0
        openMarkers:list[str] = []
        for startIndex,endIndex,wordNumbers,words in groups:
            between = line[lastIndex:startIndex]
            for marker,star in characterMarkerRegex.findall( between ):
                if marker not in CHARACTER_MARKERS: continue
                if not star: openMarkers.append( marker )
                elif marker in openMarkers: del openMarkers[openMarkers.index( marker ):] # Also closes any inside it
            newLine += between
            entries = [entry for wordNumber in wordNumbers.split( '+' ) if (entry := strongsNumbers[int(wordNumber)])[0]]
            if entries and all( isContentWord for _number,isContentWord in entries ) \
            and all( word in SMALL_WORDS for word in re.split( r'[ _=÷/\-]+', words.lower().strip( '()' ) ) ):
                entries = [] # See the note at SMALL_WORDS above
            if entries:
                plus = '+' if openMarkers else ''
                newLine += f'\\{plus}w {words}|strong="{",".join( dict.fromkeys( number for number,_isContentWord in entries ) )}"\\{plus}w*'
                fieldCount += 1
            else: newLine += words
            lastIndex = endIndex
        newLines.append( newLine + line[lastIndex:] )
    return ESFMWordNumberRegex.sub( '', '\n'.join( newLines ) ), fieldCount
# end of convert_OET-LV-RV_ESFM_to_USFM.addStrongsNumbers


def cleanESFMText( VV:str, BBB:str, adjText:str ) -> str:
    """
    Remove the ESFM formatting (other than the word numbers) that's not in standard USFM.
    """
    if VV == 'LV': # our ESFM has no /p or anything after /c lines
        def cReplace( matchObj ):
            return f'\\c {matchObj.group(1)}\n\\nb\n\\v '
        adjText, cCount = ESFMNakedChapterRegex.subn( cReplace, adjText )
        # print( f"After {cCount} replacements to {BBB}, now have {adjText=}"); assert False, "We want to stop here"
        if cCount > 0 and '¦' not in adjText: print( f"  Added {cCount} \\nb to {VV} {BBB} chapters")
    assert '\\add ¿' not in adjText, f"OET-LV {BBB} {adjText} UNEXPECTED ¿"
    if VV == 'LV': # only expect + > = < &
        assert '\\add ?' not in adjText, f"OET-LV {BBB} {adjText} UNEXPECTED ?"
        assert '\\add -' not in adjText, f"OET-LV {BBB} {adjText} UNEXPECTED ¿"
        assert '\\add ≡' not in adjText, f"OET-LV {BBB} {adjText} UNEXPECTED ≡"
        #assert '\\add &' not in adjText, f"OET-LV {BBB} {adjText} UNEXPECTED &"
        assert '\\add *' not in adjText, f"OET-LV {BBB} {adjText} UNEXPECTED *"
        assert '\\add @' not in adjText, f"OET-LV {BBB} {adjText} UNEXPECTED @"
        assert '\\add #' not in adjText, f"OET-LV {BBB} {adjText} UNEXPECTED #"
        assert '\\add %' not in adjText, f"OET-LV {BBB} {adjText} UNEXPECTED %"
        assert '\\add ^' not in adjText, f"OET-LV {BBB} {adjText} UNEXPECTED ^" # TODO: Why???
        assert '\\add ≈' not in adjText, f"OET-LV {BBB} {adjText} UNEXPECTED ≈"
        assert '\\add !' not in adjText, f"OET-LV {BBB} {adjText} UNEXPECTED !"
        assert '\\add $' not in adjText, f"OET-LV {BBB} {adjText} UNEXPECTED $"
    adjText = ( adjText
                    .replace( '\\add ?', '\\add ' ).replace( '\\+add ?', '\\+add ' ) # This one always comes first if there's two
                    .replace( '\\add +', '\\add ' ).replace( '\\+add +', '\\+add ' )
                    .replace( '\\add ¿', '\\add ' )
                    .replace( '\\add =', '\\add ' ).replace( '\\+add =', '\\+add ' )
                    .replace( '\\add <', '\\add ' ).replace( '\\+add <', '\\+add ' )
                    .replace( '\\add >', '\\add ' ).replace( '\\+add >', '\\+add ' )
                    .replace( '\\add ≡', '\\add ' ).replace( '\\+add ≡', '\\+add ' )
                    .replace( '\\add &', '\\add ' ).replace( '\\+add &', '\\+add ' )
                    .replace( '\\add *', '\\add ' ).replace( '\\+add *', '\\+add ' )
                    .replace( '\\add @', '\\add ' ).replace( '\\+add @', '\\+add ' )
                    .replace( '\\add #', '\\add ' ).replace( '\\+add #', '\\+add ' )
                    .replace( '\\add %', '\\add ' ).replace( '\\+add %', '\\+add ' )
                    .replace( '\\add ^', '\\add ' ).replace( '\\+add ^', '\\+add ' )
                    .replace( '\\add ≈', '\\add ' ).replace( '\\+add ≈', '\\+add ' )
                    .replace( '\\add !', '\\add ' ).replace( '\\+add !', '\\+add ' )
                    .replace( '\\add $', '\\add ' ).replace( '\\+add $', '\\+add ' )
                    .replace( '\\zuntr ', '' ).replace( '\\zuntr*', '' )
                )
    if VV == 'LV': # remove LV specialised version of USFM \\add fields
        adjText = adjText.replace( '\\add ¿\\add*', '' ) # Remove those added hyphens
    elif VV == 'RV':
        if adjText and '\\z' in adjText: # Poetry (Psalm/Song etc.) colouring markers
            adjText = adjText.replace( '\\z0 ', '' ).replace( '\\zr ', '' ).replace( '\\z1 ', '' ).replace( '\\z2 ', '' ).replace( '\\z3 ', '' ).replace( '\\z4 ', '' ).replace( '\\z5 ', '' ) \
                        .replace( '\\zrhilite ', '' ).replace( '\\z1hilite ', '' ).replace( '\\z2hilite ', '' ).replace( '\\z3hilite ', '' ).replace( '\\z4hilite ', '' ).replace( '\\z5hilite ', '' ) \
                        .replace( '\\zrhilite*', '' ).replace( '\\z1hilite*', '' ).replace( '\\z2hilite*', '' ).replace( '\\z3hilite*', '' ).replace( '\\z4hilite*', '' ).replace( '\\z5hilite*', '' )
        adjText = ( adjText
                    .replace( "'", '’' ) # Convert apostrophes
                )
        # Remove the line-start parallelism (≈ ^ →) and "verse text swapped in order" (⇔) characters
        adjText = lineStartCharacterRegex.sub( r'\1', adjText )
        # Turn section headings into USFM Extended Study Content sidebars
        # See https://ubsicap.github.io/usfm/master/notes_study/sidebars.html
        inESB = False
        newLines = []
        for line in adjText.split( '\n' ):
            if line.startswith( '\\zalt_' ): # our additional section headings, etc.
                continue # drop these
            if line == '\\ie': # introduction end
                newLines.append( '\\rem NOTE: This USFM file was exported from the ESFM source file with some loss of features, so don’t edit this derived file.' )
                # The actual 'ie' line will then be appended below as usual
        #     if line.startswith( '\\s1 ' ):
        #         assert not inESB
        #         newLines.append( '\\esb \\cat s1\\cat*' )
        #         newLines.append( line )
        #         inESB = True
        #         esbCount += 1
        #     elif not line.startswith( '\\r ' ):
        #         if inESB:
        #             newLines.append( '\\esbe' )
        #             inESB = False
        #         newLines.append( line )
            else:
                newLines.append( line )
        # assert not inESB
        adjText = '\n'.join( newLines )
    return adjText
# end of convert_OET-LV-RV_ESFM_to_USFM.cleanESFMText


def main():
    """
    Main program to handle command line parameters and then run what they want.
    """
    BibleOrgSysGlobals.introduceProgram( __name__, PROGRAM_NAME_VERSION, LAST_MODIFIED_DATE )

    totalChangedFiles = 0
    strongsTables:dict[Path,list[tuple[str,bool]]] = {}
    for folderpath in (OET_LV_Strongs_OutputFolderPath, OET_RV_Strongs_OutputFolderPath): folderpath.mkdir( parents=True, exist_ok=True )
    for VV in ('LV','RV'):
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"Processing {VV} files…" )
        totalWordDeletes = totalESBs = totalStrongsFields = numChangedFiles = 0
        for BBB in BOOKLIST_66 if VV=='LV' else BOOKLIST_88:
            vvInputFolderpath = OET_RV_ESFM_FolderPath if VV=='RV' \
                    else OET_LV_OT_ESFM_FolderPath if BBB in BOOKLIST_OT39 else OET_LV_NT_ESFM_FolderPath
            vvESFMFilename = f'OET-{VV}_{BBB}.ESFM'
            vvESFMFilepath = vvInputFolderpath.joinpath( vvESFMFilename )
            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 3:
                vPrint( 'Info', DEBUGGING_THIS_MODULE, f"  Loading {vvESFMFilepath}…" )
            try:
                with open( vvESFMFilepath, 'rt', encoding='UTF-8' ) as esfmFile:
                    vvESFMText = esfmFile.read() # We keep the original (for later comparison)
            except FileNotFoundError:
                logging.critical( f"Unable to find {VV} {BBB} book ({vvESFMFilename})" )
                continue

            vvOutputFolderpath = OET_RV_USFM_OutputFolderPath if VV=='RV' else OET_LV_USFM_OutputFolderPath
            try: Uuu = bos_books_codes_py.bos_book_code_to_usfm_abbrev( BBB )
            except KeyError:
                logging.critical( f"Unable to convert {BBB=} to USFM abbreviation" )
                continue
            vvUSFMFilename = f'OET-{VV}_{Uuu}.USFM'
            vvUSFMFilepath = vvOutputFolderpath.joinpath( vvUSFMFilename )

            adjText, wordDeleteCount = ESFMWordNumberRegex.subn( '', vvESFMText )
            esbCount = 0
            adjText = cleanESFMText( VV, BBB, adjText )
            if (leftoverAddFormats := leftoverAddFormatRegex.findall( adjText )):
                raise ValueError( f"OET-{VV} {BBB} has {len(leftoverAddFormats):,} unknown \\add format character(s) left: {leftoverAddFormats[:5]}" )
            # Also write a version with Strong's numbers
            strongsText = adjText
            if (match := re.search( r'^\\rem WORDTABLE (\S+)', vvESFMText, re.MULTILINE )):
                tableFilepath = vvInputFolderpath.joinpath( match.group( 1 ) )
                if tableFilepath not in strongsTables: strongsTables[tableFilepath] = loadStrongsNumbers( vvInputFolderpath, match.group( 1 ) )
                strongsText, strongsFieldCount = addStrongsNumbers( cleanESFMText( VV, BBB, vvESFMText ), strongsTables[tableFilepath] )
                if strongsFieldRegex.sub( r'\2', strongsText ) == adjText: totalStrongsFields += strongsFieldCount
                else: # Then we must have damaged something
                    logging.critical( f"Unable to add Strong's numbers to OET-{VV} {BBB}" )
                    strongsText = adjText
            with open( (OET_RV_Strongs_OutputFolderPath if VV=='RV' else OET_LV_Strongs_OutputFolderPath).joinpath( vvUSFMFilename ), 'wt', encoding='UTF-8' ) as strongsFile:
                strongsFile.write( strongsText )

            if wordDeleteCount or esbCount or adjText!=vvESFMText:
                if esbCount:
                    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
                        vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"      Added {esbCount:,} sidebar markers to {BBB} (for OET-RV section headings)." )
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 3:
                    vPrint( 'Info', DEBUGGING_THIS_MODULE, f"      Deleted {wordDeleteCount:,} ESFM word numbers from {BBB}." )
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 3:
                    vPrint( 'Info', DEBUGGING_THIS_MODULE, f"    Writing {vvUSFMFilepath}…" )
                with open( vvUSFMFilepath, 'wt', encoding='UTF-8' ) as usfmFile:
                    usfmFile.write( adjText ) # We keep the original (for later comparison)
                totalWordDeletes += wordDeleteCount
                totalESBs += esbCount
                numChangedFiles += 1
                totalChangedFiles += 1
        if totalESBs:
            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
                vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f" Added {totalESBs:,} total sidebar markers." )
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f" Deleted {totalWordDeletes:,} ESFM word numbers from {numChangedFiles:,} OET-{VV} USFM files." )
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f" Wrote {totalStrongsFields:,} words or phrases with Strong's numbers to {strongs_USFM_FolderPath}/ OET-{VV} files." )
    if totalChangedFiles:
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"Wrote a total of {totalChangedFiles:,} cleaned OET USFM files to {cleaned_USFM_FolderPath}/." )
# end of convert_OET-LV-RV_ESFM_to_USFM.main



if __name__ == '__main__':
    # Configure basic Bible Organisational System (BOS) set-up
    parser = BibleOrgSysGlobals.setup( PROGRAM_NAME, PROGRAM_VERSION )
    BibleOrgSysGlobals.addStandardOptionsAndProcess( parser, exportAvailable=False )

    main()

    BibleOrgSysGlobals.closedown( PROGRAM_NAME, PROGRAM_VERSION )
# end of convert_OET-LV-RV_ESFM_to_USFM.py
