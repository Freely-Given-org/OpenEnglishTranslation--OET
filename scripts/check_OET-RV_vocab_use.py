#!/usr/bin/env -S uv run
# -\*- coding: utf-8 -\*-
# SPDX-License-Identifier: MPL-2.0
#
# check_OET-RV_vocab_use.py
#
# Script to check OET-RV vocab words against other translations.
#
# Copyright (C) 2026 Robert Hunt
# Author: Robert Hunt <Freely.Given.org+OET@gmail.com>
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""
xxxx

OET-RV line-start characters:
    Four special characters can occur at the very start of an OET-RV text line,
        i.e., after any paragraph/poetry marker and/or verse number,
        e.g., '\\q1 ≈…', '\\v 13 ≈…', '\\q2 \\v 4 →…', '\\v 17 ⇔…':
            ≈ synonymous parallelism (the second line repeats a similar thought)
            ^ antithetic parallelism (the second line says the opposite)
            → synthetic parallelism (the second line gives the result or conclusion)
            ⇔ the OET-RV swapped the clause order of the verse (only for our word-connecting software)
    These are OUTSIDE of any \\add span, so are different from the '\\add ≈' and '\\add ^' codes.
    All four are removed before the OET-RV words are compared.

CHANGELOG:
    2026-07-12 Created program shell
    2026-11-25 Remove the OET-RV line-start characters (≈ ^ → ⇔)
    2026-11-25 Remove the OET-RV poetry colouring markers (\\z0..\\z5, \\zr and their hilites)
    2026-12-29 Get the word numbers from BOS getTextWithWordNumbers(), because getCleanText() is going to lose them
"""
from typing import List, Tuple, Optional
from pathlib import Path
import os
from collections import defaultdict
from datetime import datetime
import pickle
import logging
import re
import multiprocessing

from BibleOrgSys import BibleOrgSysGlobals
from BibleOrgSys.BibleOrgSysGlobals import vPrint, fnPrint, dPrint, BOOKLIST_66
from BibleOrgSys.Formats.ESFMBible import ESFMBible
from BibleOrgSys.Formats.USFMBible import USFMBible
from BibleOrgSys.Bible import Bible
from bible_organisational_system import getPositiveLeadingInt, InternalBibleEntryList
import bos_books_codes_py


LAST_MODIFIED_DATE = '2026-12-29' # by RJH
SHORT_PROGRAM_NAME = "check_OET-RV_vocab_use"
PROGRAM_NAME = "Check OET-RV vocabulary use"
PROGRAM_VERSION = '0.05'
PROGRAM_NAME_VERSION = f'{SHORT_PROGRAM_NAME} v{PROGRAM_VERSION}'

DEBUGGING_THIS_MODULE = False


# project_folderpath = Path(__file__).parent.parent # Find folders relative to this module
# # FG_folderpath = project_folderpath.parent # Path to find parallel Freely-Given.org repos
# OET_LV_ESFM_InputFolderPath = project_folderpath.joinpath( 'derivedTexts/' )
# OET_LV_OT_ESFM_InputFolderPath = OET_LV_ESFM_InputFolderPath.joinpath( 'auto_edited_OT_ESFM/' )
# OET_LV_NT_ESFM_InputFolderPath = OET_LV_ESFM_InputFolderPath.joinpath( 'auto_edited_VLT_ESFM/' )
# OET_RV_ESFM_FolderPath = project_folderpath.joinpath( 'translatedTexts/ReadersVersion/' )
# assert OET_LV_OT_ESFM_InputFolderPath.is_dir()
# assert OET_LV_NT_ESFM_InputFolderPath.is_dir()
# assert OET_RV_ESFM_FolderPath.is_dir()

VERSION_FILEPATHS = {
    'OET-RV': Path( '../../OpenEnglishTranslation--OET/translatedTexts/ReadersVersion/' ),
    'OET-LV': Path( '../../OpenEnglishTranslation--OET/derivedTexts/' ), # Only .pickle here
    'OET-LV-OT': Path( '../../OpenEnglishTranslation--OET/derivedTexts/auto_edited_OT_ESFM/' ), # No NT here
    'OET-LV-NT': Path( '../../OpenEnglishTranslation--OET/derivedTexts/auto_edited_VLT_ESFM/' ), # No OT here
    'ULT': Path( '../../OpenBibleData/copiedBibles/English/unfoldingWord.org/ULT/' ),
    'UST': Path( '../../OpenBibleData/copiedBibles/English/unfoldingWord.org/UST/' ),
    'BSB': Path( '../../OpenBibleData/copiedBibles/English/Berean.Bible/BSB/bsb_tables.tsv' ),
    'NET': Path( '../../OpenBibleData/copiedBibles/English/eBible.org/NET/' ),
    }

OT_NameTable_Filepath = Path( 'ScriptedOTUpdates/restoreNames.commandTable.tsv' )
NT_OT_NameTable_Filepath = Path( 'ScriptedVLTUpdates/OTNames.commandTable.tsv' )
NT_NameTable_Filepath = Path( 'ScriptedVLTUpdates/NTNames.commandTable.tsv' )
LINE_START_CHARACTERS = '≈^→⇔' # See above
POETRY_COLOURING_MARKER_REGEX = re.compile( r'\\z(?:r|[0-5])(?:hilite)?(?: |\*)' ) # \z0 (end), \z1..\z5, \zr (refrain), and their hilites

COMMAND_TABLE_NUM_COLUMNS = 15
COMMAND_HEADER_LINE = 'Tags	IBooks	EBooks	IMarkers	EMarkers	IRefs	ERefs	PreText	SCase	Search	PostText	RCase	Replace	Name	Comment'
assert ' ' not in COMMAND_HEADER_LINE
assert COMMAND_HEADER_LINE.count( '\t' ) == COMMAND_TABLE_NUM_COLUMNS - 1
# class EditCommand(NamedTuple):
#     tags: str           # 0
#     iBooks: list        # 1
#     eBooks: list        # 2
#     iMarkers: list      # 3
#     eMarkers: list      # 4
#     iRefs: list         # 5
#     eRefs: list         # 6
#     preText: str        # 7
#     sCase: str          # 8
#     searchText: str     # 9
#     postText: str       # 10
#     rCase: str          # 11
#     replaceText: str    # 12
#     name: str           # 13
#     comment: str        # 14

COMMON_ENGLISH_WORDS = ('a','the',
                        'this','that','these','those',
                        'I','you','he','she','it','we','they',
                        'me','him','her','us','them',
                        'and','or','if','but','because','so',
                        'Then','After','So',
                        'what','why','how','when','where',
                        'WHAT','WHY','HOW','WHEN','WHERE',
                        )

COMPARE_TRANSLATIONS = ('OET-LV','ULT','UST','BSB','NET')


class WordNumberError(ValueError):
    pass


class State:
    """
    A place to store some of the global stuff that needs to be passed around.
    """
    BibleVersions = ('OET-RV','OET-LV','ULT','UST','BSB','NET')
    BibleNames = {'OET-RV':'OET-ReadersVersion', 'OET-LV':'OET-LiteralVersion', 'ULT':'unfoldingWord Literal Text', 'UST':'UnfoldingWord Simplified Text', 'BSB':'Berean Standard Bible', 'NET':'New English Translation'}
    preloadedBibles = {}
    LOAD_RESOURCES_FROM_PICKLES_FLAG = True
    WRITE_PICKLES_FLAG = True
    PICKLE_FILENAME_END = '.OBD_Bible.pickle'
# end of State class

state = State()


# forList = []
def main():
    """
    Main program to handle command line parameters and then run what they want.
    """
    BibleOrgSysGlobals.introduceProgram( __name__, PROGRAM_NAME_VERSION, LAST_MODIFIED_DATE )

    # global genericBookList
    # genericBibleOrganisationalSystem = BibleOrganisationalSystem( 'GENERIC-KJV-ENG' )
    # genericBookList = genericBibleOrganisationalSystem.getBookList()

    preloadVersions()

    # # Load the OET-RV
    # rv = ESFMBible( OET_RV_ESFM_FolderPath, givenAbbreviation='OET-RV' )
    # rv.loadAuxiliaryFiles = True
    # rv.loadBooks() # So we can iterate through them all later
    # rv.lookForAuxiliaryFilenames()
    # dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"{rv=}")

    # # Load the OET-LV OT
    # lvOT = ESFMBible( OET_LV_OT_ESFM_InputFolderPath, givenAbbreviation='OET-LV' )
    # lvOT.loadAuxiliaryFiles = True
    # lvOT.loadBooks() # So we can iterate through them all later
    # lvOT.lookForAuxiliaryFilenames()
    # dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"{lvOT=}")

    # # Load the OET-LV NT
    # lvNT = ESFMBible( OET_LV_NT_ESFM_InputFolderPath, givenAbbreviation='OET-LV' )
    # lvNT.loadAuxiliaryFiles = True
    # lvNT.loadBooks() # So we can iterate through them all later
    # lvNT.lookForAuxiliaryFilenames()
    # dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"{lvNT=}")

    # Load the OT and NT word files
    state.wordTable, state.wordTableHeaderList = {}, {}
    for testament in ('OT','NT'):
        # lv = lvOT if testament=='OT' else lvNT
        lv = state.preloadedBibles['OET-LV']
        BBB = 'GEN' if testament=='OT' else 'MAT'
        input_folder_path = VERSION_FILEPATHS['OET-LV-OT'] if testament=='OT' else VERSION_FILEPATHS['OET-LV-NT']
        lvBookObject = lv[BBB]
        wordFileName = lvBookObject.ESFMWordTableFilename
        if wordFileName:
            assert wordFileName.endswith( '.tsv' )
            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 3:
                vPrint( 'Info', DEBUGGING_THIS_MODULE, f"  Found ESFMBible filename '{wordFileName}' for {lv.abbreviation} {BBB}" )
            if lv.ESFMWordTables[wordFileName]:
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 3:
                    vPrint( 'Info', DEBUGGING_THIS_MODULE, f"  Found ESFMBible loaded '{wordFileName}' word link lines: {len(lv.ESFMWordTables[wordFileName]):,}" )
            else:
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 3:
                    vPrint( 'Info', DEBUGGING_THIS_MODULE, f"  No word links loaded yet for '{wordFileName}'" )
            if lv.ESFMWordTables[wordFileName] is None:
                with open( input_folder_path.joinpath(wordFileName), 'rt', encoding='UTF-8' ) as wordFile:
                    lv.ESFMWordTables[wordFileName] = wordFile.read().split( '\n' )
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
                    vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"  check_OET_RV loaded {len(lv.ESFMWordTables[wordFileName]):,} total rows from {wordFileName}" )
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 3:
                    dPrint( 'Info', DEBUGGING_THIS_MODULE, f"  check_OET_RV loaded column names were: ({len(lv.ESFMWordTables[wordFileName][0])}) {lv.ESFMWordTables[wordFileName][0]}" )
        state.wordTable[testament] = [row.split('\t') for row in lv.ESFMWordTables[wordFileName]]
        state.wordTableHeaderList[testament] = state.wordTable[testament][0]

    # # Load the Hebrew and Greek name tables from TSV files
    # loadHebGrkNameTables()
    # dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"{state.nameTables=}")

    # Check vocab words in the OET-RV against the other version
    check_OET_RV( 'OET-LV' )
    check_OET_RV( 'ULT' )
    check_OET_RV( 'UST' )
    check_OET_RV( 'BSB' )
    check_OET_RV( 'NET' )
# end of check_OET-RV_vocab_use.main


def preloadVersions() -> int:
    """
    Look for a serialised Bible file
        and look through all the other files in the folder to see if the serialised version is current,
        otherwise call preloadVersion to load the Bible from scratch.

    Note this has a side-effect of removing unused entries from state.BibleVersions.
    """
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag:
        fnPrint( DEBUGGING_THIS_MODULE, f"preloadVersions( {state.BibleVersions} )" )

    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
        vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"{datetime.now().strftime('%H:%M')} Preloading {state.BibleVersions}…" )

    for versionAbbreviation in state.BibleVersions[:]: # copy because we'll be deleting some entries as we go

        if versionAbbreviation == 'OET':
            # This is a combination of two translations, so nothing to load here
            assert 'OET-RV' in state.BibleVersions and 'OET-LV' in state.BibleVersions
            continue

        # See if a pickled version is available for a MUCH faster load time
        try: folderOrFileLocationPath = Path( VERSION_FILEPATHS[versionAbbreviation] )
        except TypeError:
            assert versionAbbreviation == 'MSB'
            folderOrFileLocationPath = Path( VERSION_FILEPATHS[versionAbbreviation][0] )

        if state.LOAD_RESOURCES_FROM_PICKLES_FLAG:
            pickleFilename = f'{versionAbbreviation}{state.PICKLE_FILENAME_END}'
            pickleFolderPath = folderOrFileLocationPath if folderOrFileLocationPath.is_dir() else folderOrFileLocationPath.parent
            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
                vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"\nLooking for {f"'{pickleFilename}'" if BibleOrgSysGlobals.verbosityLevel>1 else 'pickle'} file for ‘{versionAbbreviation}’{f' in {pickleFolderPath}/' if BibleOrgSysGlobals.verbosityLevel>2 else ''} …" )
            pickleFilePath = pickleFolderPath.joinpath( pickleFilename )
            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 5:
                dPrint( 'Never', DEBUGGING_THIS_MODULE, f"{folderOrFileLocationPath=} {pickleFilename=} {pickleFolderPath=} {pickleFilePath=}" )
            if pickleFilePath.is_file():
                pickleIsObsolete = False
                pickleMTime = pickleFilePath.stat().st_mtime # A large integer
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 3:
                    dPrint( 'Info', DEBUGGING_THIS_MODULE, f"preloadVersions found {pickleFilename=}" )
                for somePath in pickleFolderPath.iterdir():
                    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 5:
                        dPrint( 'Never', DEBUGGING_THIS_MODULE, f"{pickleFolderPath=} {somePath=} {type(somePath)=}" )
                    if somePath.is_file() and not str(somePath).endswith( state.PICKLE_FILENAME_END ):
                        fileMTime = somePath.stat().st_mtime # A large integer
                        if fileMTime > pickleMTime:
                            pickleIsObsolete = True
                            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
                                vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"{versionAbbreviation} pickle is obsolete because {somePath.name} is more recent." )
                            break
                    elif versionAbbreviation == 'OET-LV': # This one has the OT and the NT in separate folders
                        if str(somePath).endswith ('derivedTexts/auto_edited_OT_ESFM') or str(somePath).endswith ('derivedTexts/auto_edited_VLT_ESFM'):
                            for someSubPath in somePath.iterdir():
                                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 5:
                                    dPrint( 'Never', DEBUGGING_THIS_MODULE, f"Checking file-times in {somePath=} {someSubPath=} {type(someSubPath)=}" )
                                if someSubPath.is_file() and not str(someSubPath).endswith( state.PICKLE_FILENAME_END ):
                                    fileMTime = someSubPath.stat().st_mtime # A large integer
                                    if fileMTime > pickleMTime:
                                        pickleIsObsolete = True
                                        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
                                            vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"{versionAbbreviation} pickle is obsolete because {someSubPath.name} is more recent." )
                                        break
                    else:
                        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 4:
                            dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"Ignoring pickle file or folder {somePath=} {somePath.name=}")
                if not pickleIsObsolete:
                    try:
                        if versionAbbreviation == 'TOSN':
                            with open( pickleFolderPath.joinpath(pickleFilename), 'rb' ) as pickleInputFile:
                                state.TyndaleBookIntrosDict = pickle.load( pickleInputFile )
                                state.TyndaleBookIntroSummariesDict = pickle.load( pickleInputFile )
                                state.TOBDData = pickle.load( pickleInputFile )
                                # UBS Greek
                                state.UBS_GNT_DATA = pickle.load( pickleInputFile )
                                state.UBS_GNT_ID_INDEX = pickle.load( pickleInputFile )
                                state.UBS_GNT_LEMMA_INDEX = pickle.load( pickleInputFile )
                                # UBS Hebrew
                                state.UBS_HEB_DOMAIN_DATA = pickle.load( pickleInputFile )
                                state.UBS_HEB_DATA = pickle.load( pickleInputFile )
                                state.UBS_HEB_ID_INDEX = pickle.load( pickleInputFile )
                                state.UBS_HEB_LEMMA_INDEX = pickle.load( pickleInputFile )
                            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
                                vPrint( 'Quiet', DEBUGGING_THIS_MODULE, "preloadVersions() loaded pickled TOSN and UBS reference data" )
                            state.BibleVersions.remove( versionAbbreviation )
                            continue
                        else: # for Bibles
                            newBibleObj = BibleOrgSysGlobals.unpickleObject( pickleFilename, pickleFolderPath )
                            # dPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"newObj is {newBibleObj}" )
                            # dPrint( 'Info', DEBUGGING_THIS_MODULE, f"  Loaded {versionAbbreviation} {type(newBibleObj)} pickle file: {pickleFilename}." )
                            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
                                vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"preloadVersions() loaded pickled {newBibleObj if BibleOrgSysGlobals.verbosityLevel>=2 else versionAbbreviation}" )
                            assert 'discoveryResults' in newBibleObj.__dict__ # .discover() should have been called before it was saved
                            state.preloadedBibles[versionAbbreviation] = newBibleObj
                            continue
                    except pickle.UnpicklingError as e:
                        logging.critical( f"Failed to load {versionAbbreviation} pickle file: Got UnpicklingError from {pickleFilename} in {pickleFolderPath}: {e}")
                    except TypeError as e:
                        logging.critical( f"Failed to load {versionAbbreviation} pickle file: Got TypeError from {pickleFilename} in {pickleFolderPath}: {e}")
                    except ModuleNotFoundError as e:
                        logging.critical( f"Failed to load {versionAbbreviation} pickle file: Got ModuleNotFoundError from {pickleFilename} in {pickleFolderPath}: {e}")
                    except RuntimeError as e:
                        logging.critical( f"Failed to load {versionAbbreviation} pickle file: Got RuntimeError from {pickleFilename} in {pickleFolderPath}: {e}")
                    except EOFError:
                        logging.critical( f"Failed to load {versionAbbreviation} pickle file: Ran out of input from {pickleFilename} in {pickleFolderPath}")
            else:
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
                    vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"  No pickle file for {versionAbbreviation}." )

        if versionAbbreviation == 'OET-LV':
            # Load the OT and NT from separate folders, and then combine them into one ESFM Bible object
            thisBibleOT = preloadVersion( versionAbbreviation, VERSION_FILEPATHS['OET-LV-OT'] )
            assert isinstance( thisBibleOT, ESFMBible )
            thisBibleNT = preloadVersion( versionAbbreviation, VERSION_FILEPATHS['OET-LV-NT'] )
            assert isinstance( thisBibleNT, ESFMBible )
            # print( f"{len(thisBibleOT)=} {len(thisBibleNT)=}" )
            thisBible = thisBibleOT
            for bookObject in thisBibleNT:
                # print( type(bookObject), bookObject.BBB )
                assert bookObject.BBB not in thisBible.books
                bookObject.containerBibleObject = thisBible
                bookObject.workName = state.BibleNames[versionAbbreviation]
                thisBible.books[bookObject.BBB] = bookObject
            # print( f"{len(thisBibleOT)=}" )
            # print( f"{len(thisBibleOT.ESFMWordTables)=}" )
            for wordTableID,wordTable in thisBibleNT.ESFMWordTables.items():
                # print( f"{wordTableID=} {type(wordTable)=}")
                thisBible.ESFMWordTables[wordTableID] = wordTable
            # print( f"{len(thisBible.ESFMWordTables)=}" )
            # For now, use add custom OT and NT sourceFolder variables so that we can load the two different word files
            thisBible.OTsourceFolder = thisBibleOT.sourceFolder
            thisBible.NTsourceFolder = thisBibleNT.sourceFolder
            thisBible.sourceFolder = None
            del thisBibleNT
            state.preloadedBibles['OET-LV'] = thisBible
            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
                vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"Doing discovery for {thisBible.abbreviation} ({thisBible.name})…" )
            thisBible.discover()
            if state.WRITE_PICKLES_FLAG:
                thisBible.makeSectionIndex() # For OET-LV -- this isn't made automatically by BibleOrgSys (We don't need them here, but make them for OBD pickle compatibility)
            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
                vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"preloadVersions() loaded {thisBible}" )

            if state.WRITE_PICKLES_FLAG:
                pickleFilename = f'{versionAbbreviation}{state.PICKLE_FILENAME_END}'
                pickleFolderPath = VERSION_FILEPATHS['OET-LV']
                try:
                    thisBible.pickle( pickleFilename, pickleFolderPath )
                    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
                        vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"  Saved pickle file: {pickleFilename}.\n" )
                except TypeError:
                    logging.critical( f"Warning: Unable to pickle OET-LV Bible to {pickleFilename}" )
                    # But we ignore it (the program will just run slower again next time when it reloads the Bible)

        # Everything other than OET-LV
        elif versionAbbreviation in VERSION_FILEPATHS:
            thisBible = preloadVersion( versionAbbreviation, VERSION_FILEPATHS[versionAbbreviation] )
            if isinstance(thisBible, Bible) \
            or versionAbbreviation in state.selectedVersesOnlyVersions:
                state.preloadedBibles[versionAbbreviation] = thisBible
            else:
                assert False, "We want to stop here" # preloadVersion failed

        else:
            logging.critical( f"createPages preloadVersions() has no folder location to find ‘{versionAbbreviation}’" )
            assert 'OET' not in versionAbbreviation
            state.BibleVersions.remove( versionAbbreviation )
    return len(state.preloadedBibles)
# end of check_OET-RV_vocab_use.preloadVersions

def preloadVersion( versionAbbreviation:str, folderOrFileLocation:str) -> Bible:
    """
    Loads the requested Bible into memory
        and return the Bible object.
    """
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag:
        fnPrint( DEBUGGING_THIS_MODULE, f"preloadVersion( ‘{versionAbbreviation}’, '{folderOrFileLocation}', … )" )
    versionName = state.BibleNames[versionAbbreviation]

    # if versionAbbreviation in ('BSB',): # Single TSV .txt file
    #     vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"Loading {versionAbbreviation} CSV/TSV Bible…" )
    #     thisBible = CSVBible.CSVBible( folderLocation, givenName=state.BibleNames[versionAbbreviation],
    #                                         givenAbbreviation=versionAbbreviation, encoding='iso-8859-1' )
    #     thisBible.load()
    #     print( f"{versionAbbreviation} loaded ({len(thisBible.books.keys())}) {thisBible.books.keys()}" )
    if versionAbbreviation in ('SBL-GNT','RP-GNT') \
    or (versionAbbreviation in ('BSB',) and folderOrFileLocation.endswith('.tsv')): # Single (BSB) or multiple (SBL-GNT) TSV (possibly .txt) file(s)
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"Loading ‘{versionAbbreviation}’ CSV/TSV Bible…" )
        thisBible = CSVBible.CSVBible( folderOrFileLocation, givenName=versionName,
                                            givenAbbreviation=versionAbbreviation, encoding='utf-8' )
        thisBible.loadBooks() # So we can iterate through them all later
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"{versionAbbreviation} loaded ({len(thisBible.books.keys())}) {list(thisBible.books.keys())}" )

        if versionAbbreviation == 'BSB':
            # Now combine the OT and NT into one ESFM Bible
            thisESFMBible = ESFMBible.ESFMBible( None )
            thisESFMBible.name = thisBible.givenName = versionName, versionAbbreviation, 'utf-8'
            thisESFMBible.abbreviation, thisBible.encoding = versionAbbreviation, 'utf-8'
            # For now, use add custom OT and NT sourceFolder variables so that we can load the two different word files
            thisESFMBible.sourceFolder = thisBible.sourceFolder
            thisESFMBible.ESFMWordTables, thisESFMBible.ESFMColumnNameList = thisBible.ESFMWordTables, thisBible.ESFMColumnNameList

            for BBB,bookObject in thisBible.books.items():
                assert BBB not in thisESFMBible.books
                if 'ALL' in state.booksToLoad[versionAbbreviation] \
                or 'OT' in state.booksToLoad[versionAbbreviation] \
                or 'NT' in state.booksToLoad[versionAbbreviation] \
                or BBB in state.booksToLoad[versionAbbreviation]:
                    bookObject.containerBibleObject = thisESFMBible
                    bookObject.workName = versionName
                    thisESFMBible.books[BBB] = bookObject
            thisESFMBible.lookForAuxiliaryFilenames()
            thisBible = thisESFMBible
        # print( f"{thisBible.suppliedMetadata=}" )
        # print( f"{thisBible.settingsDict=}" )
        # verseEntryList, contextList = thisBible.getContextVerseData( ('MRK', '10', '45') )
        # print( f"Mrk 10:45 {verseEntryList=} {contextList=}" )
    # elif versionAbbreviation in ('SBL-GNT',): # .txt file(s)
    #     vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"Loading {versionAbbreviation} VPL Bible…" )
    #     thisBible = VPLBible.VPLBible( folderLocation, givenName=state.BibleNames[versionAbbreviation],
    #                                         givenAbbreviation=versionAbbreviation, encoding='utf-8' )
    #     thisBible.loadBooks() # So we can iterate through them all later
    #     print( f"{versionAbbreviation} loaded ({len(thisBible.books.keys())}) {thisBible.books.keys()}" )
    elif versionAbbreviation == 'MSB': # Special case -- two custom TSVs
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"Loading ‘{versionAbbreviation}’ TSV Bible…" )
        # print( f"{folderOrFileLocation=}" )
        assert isinstance( folderOrFileLocation, tuple ) and len(folderOrFileLocation) == 3 # Folder, then two filenames

        thisBibleOT = CSVBible.CSVBible( folderOrFileLocation[1], givenName=versionName,
                                            givenAbbreviation=versionAbbreviation, encoding='utf-8' )
        thisBibleOT.loadBooks() # So we can iterate through them all later
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"{versionAbbreviation} OT loaded ({len(thisBibleOT.books.keys())}) {list(thisBibleOT.books.keys())}" )
        thisBibleNT = CSVBible.CSVBible( folderOrFileLocation[2], givenName=versionName,
                                            givenAbbreviation=versionAbbreviation, encoding='utf-8' )
        thisBibleNT.loadBooks() # So we can iterate through them all later
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"{versionAbbreviation} NT loaded ({len(thisBibleNT.books.keys())}) {list(thisBibleNT.books.keys())}" )

        # Now combine the OT and NT into one ESFM Bible
        thisBible = ESFMBible.ESFMBible( None )
        thisBible.name = thisBible.givenName = versionName, versionAbbreviation, 'utf-8'
        thisBible.abbreviation, thisBible.encoding = versionAbbreviation, 'utf-8'
        # For now, use add custom OT and NT sourceFolder variables so that we can load the two different word files
        thisBible.OTsourceFolder = thisBibleOT.sourceFolder
        thisBible.NTsourceFolder = thisBibleNT.sourceFolder
        thisBible.sourceFolder = None
        thisBible.ESFMWordTables, thisBible.ESFMColumnNameList = thisBibleOT.ESFMWordTables, thisBibleOT.ESFMColumnNameList

        for BBB,bookObject in thisBibleOT.books.items():
            assert BBB not in thisBible.books
            if 'ALL' in state.booksToLoad[versionAbbreviation] or 'OT' in state.booksToLoad[versionAbbreviation] or BBB in state.booksToLoad[versionAbbreviation]:
                bookObject.containerBibleObject = thisBible
                bookObject.workName = versionName
                thisBible.books[BBB] = bookObject
        for BBB,bookObject in thisBibleNT.books.items():
            assert BBB not in thisBible.books
            if 'ALL' in state.booksToLoad[versionAbbreviation] or 'NT' in state.booksToLoad[versionAbbreviation] or BBB in state.booksToLoad[versionAbbreviation]:
                bookObject.containerBibleObject = thisBible
                bookObject.workName = versionName
                thisBible.books[BBB] = bookObject
        thisBible.lookForAuxiliaryFilenames()

        # for wordTableID,wordTable in thisBibleNT.ESFMWordTables.items():
        #     # print( f"{wordTableID=} {type(wordTable)=}")
        #     thisBible.ESFMWordTables[wordTableID] = wordTable
        # # print( f"{len(thisBible.ESFMWordTables)=}" )

        del thisBibleOT, thisBibleNT
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"{versionAbbreviation} loaded ({len(thisBible.books.keys())}) {list(thisBible.books.keys())}" )
    elif versionAbbreviation == 'LEB': # Custom XML
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"Loading ‘{versionAbbreviation}’ XML Bible…" )
        thisBible = LEBXMLBible.LEBXMLBible( folderOrFileLocation, givenName=versionName,
                                            givenAbbreviation=versionAbbreviation, encoding='utf-8' )
        thisBible.loadBooks() # So we can iterate through them all later
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"{versionAbbreviation} loaded ({len(thisBible.books.keys())}) {list(thisBible.books.keys())}" )
        # print( f"{thisBible.suppliedMetadata=}" )
        # print( f"{thisBible.settingsDict=}" )
        # verseEntryList, contextList = thisBible.getContextVerseData( ('MAT', '2', '1') )
        # print( f"Mat 2:1 {verseEntryList=} {contextList=}" )
    elif versionAbbreviation in ('BLB','Cvdl','Bshps','SLT'): # Custom VPL
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"Loading ‘{versionAbbreviation}’ VPL Bible…" )
        thisBible = VPLBible.VPLBible( folderOrFileLocation, givenName=versionName,
                                            givenAbbreviation=versionAbbreviation, encoding='utf-8' )
        thisBible.load() # So we can iterate through them all later
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"{versionAbbreviation} loaded ({len(thisBible.books.keys())}) {list(thisBible.books.keys())}" )
        # print( f"{thisBible.suppliedMetadata=}" )
        # print( f"{thisBible.settingsDict=}" )
        # verseEntryList, contextList = thisBible.getContextVerseData( ('MRK', '1', '1') )
        # print( f"Mrk 1:1 {verseEntryList=} {contextList=}" )
    elif 'Zefania' in str(folderOrFileLocation): # Zefania XML
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"Loading ‘{versionAbbreviation}’ Zefania XML Bible…" )
        thisBible = ZefaniaXMLBible.ZefaniaXMLBible( folderOrFileLocation, givenName=versionName,
                                            givenAbbreviation=versionAbbreviation, encoding='utf-8' )
        thisBible.loadBooks() # So we can iterate through them all later
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"{versionAbbreviation} loaded ({len(thisBible.books.keys())}) {list(thisBible.books.keys())}" )
        # print( f"{versionAbbreviation} {thisBible.suppliedMetadata=}" )
        # print( f"{versionAbbreviation} {thisBible.settingsDict=}" )
        # verseEntryList, contextList = thisBible.getContextVerseData( ('MAT', '2', '1') )
        # print( f"{versionAbbreviation} Mat 2:1 {verseEntryList=} {contextList=}" )
        # if versionAbbreviation=='Luth': assert False, "We want to stop here"
    elif 'OET' in versionAbbreviation or 'ESFM' in folderOrFileLocation: # ESFM
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"Preloading ‘{versionAbbreviation}’ ESFM Bible…" )
        thisBible = ESFMBible( folderOrFileLocation, givenName=versionName, givenAbbreviation=versionAbbreviation )
        thisBible.loadAuxiliaryFiles = True
        thisBible.loadBooks() # So we can iterate through them all later
    elif versionAbbreviation in ('NET',) and 'eBible.org' not in folderOrFileLocation: # USX
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"Preloading ‘{versionAbbreviation}’ USX Bible…" )
        thisBible = USXXMLBible.USXXMLBible( folderOrFileLocation, givenName=versionName, givenAbbreviation=versionAbbreviation,
                                            encoding='utf-8' )
        if state.booksToLoad[versionAbbreviation] in (['ALL'],['OT'],['NT']):
            # We assume that we can load all books, even for OT and NT
            #  i.e., we assume (but don't check) that only those books will exist (plus maybe intro, etc.)
            thisBible.loadBooks() # So we can iterate through them all later
        else: # only load the specific books as we need them
            thisBible.preload()
            for BBB in state.booksToLoad[versionAbbreviation]:
                thisBible.loadBookIfNecessary( BBB )
    elif versionAbbreviation in ('BSB',) and 'PTX' in folderOrFileLocation: # Paratext
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"Preloading ‘{versionAbbreviation}’ PTX Bible…" )
        thisBible = PTX8Bible.PTX8Bible( folderOrFileLocation, givenName=versionName, givenAbbreviation=versionAbbreviation,
                                            encoding='utf-8' )
        if state.booksToLoad[versionAbbreviation] in (['ALL'],['OT'],['NT']):
            # We assume that we can load all books, even for OT and NT
            #  i.e., we assume (but don't check) that only those books will exist (plus maybe intro, etc.)
            thisBible.loadBooks() # So we can iterate through them all later
        else: # only load the specific books as we need them
            thisBible.preload()
            for BBB in state.booksToLoad[versionAbbreviation]:
                thisBible.loadBookIfNecessary( BBB )
    else: # USFM
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"Preloading ‘{versionAbbreviation}’ USFM Bible…" )
        try:
            thisBible = USFMBible( folderOrFileLocation, givenName=versionName, givenAbbreviation=versionAbbreviation,
                                            encoding='utf-8' )
            thisBible.loadBooks() # So we can iterate through them all later
        except FileNotFoundError:
            logging.critical( f"Can't find {versionAbbreviation} files at {folderOrFileLocation}" )
            stop_here_for_now
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
        vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"preloadVersion() loaded {thisBible}" )

    if ( versionAbbreviation != 'OET-LV' # This one is handled by the calling function because it's more complex (uses two folders)
    and versionAbbreviation != 'TOSN' # This one has different complexities coz it loads various other bits
    ):
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"Doing discovery for {thisBible.abbreviation} ({thisBible.name}) with {len(thisBible)} books…" )
        thisBible.discover()
        assert 'discoveryResults' in thisBible.__dict__
        if state.WRITE_PICKLES_FLAG:
            thisBible.makeSectionIndex() # These aren't made automatically by BibleOrgSys (We don't need them here, but make them for OBD pickle compatibility)

        if state.WRITE_PICKLES_FLAG:
            pickleFilename = f'{versionAbbreviation}{state.PICKLE_FILENAME_END}'
            try: pickleFolderPath = folderOrFileLocation if os.path.isdir( folderOrFileLocation ) else Path( folderOrFileLocation ).parent
            except TypeError:
                    assert versionAbbreviation == 'MSB'
                    pickleFolderPath = folderOrFileLocation[0]
            try:
                thisBible.pickle( pickleFilename, pickleFolderPath )
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
                    vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"  Saved pickle file: {pickleFilename}.\n" )
            except TypeError:
                logging.critical( f"Warning: Unable to pickle {versionAbbreviation} Bible to {pickleFilename}" )
                # But we ignore it (the program will just run slower again next time when it reloads the Bible)

    return thisBible
# end of check_OET-RV_vocab_use.preloadVersion


NAME_ADJUSTMENT_TABLE = { # Where we change too far from the accepted KJB word
    'Menashsheh':'Manasseh',
    'Shomron':'Samaria',
    'Yudah':'Yehudah',
    }
def loadHebGrkNameTables():
    """
    Loads three TSV files into state.nameTables

    These are the ScriptedBibleEditor command files that create the Hebrew and Greek proper names for the OET-LV.
    """
    state.nameTables = {}

    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
        vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"  Loading OT names from {OT_NameTable_Filepath}…" )
    state.nameTables['OT'] = defaultdict( set )
    with open( OT_NameTable_Filepath, 'rt', encoding='utf-8' ) as commandTableFile:
        line_number = 0
        for line in commandTableFile:
            line_number += 1
            line = line.rstrip( '\r\n' )
            if not line or line.startswith( '#' ): continue
            tab_count = line.count( '\t' )
            if tab_count>9 and tab_count < (COMMAND_TABLE_NUM_COLUMNS - 1): # Some editors delete trailing columns
                line += '\t' * (COMMAND_TABLE_NUM_COLUMNS - 1 - tab_count) # Add back the empty columns
                tab_count = line.count( '\t' )
            if tab_count != (COMMAND_TABLE_NUM_COLUMNS - 1):
                logging.critical( f"Skipping line {line_number} which contains {tab_count} tabs (instead of {COMMAND_TABLE_NUM_COLUMNS - 1})" )
            if line == COMMAND_HEADER_LINE:
                continue # as no need to save this

            # Get the fields and check some of them
            fields = line.split( '\t' ) # 0:Tags 1:IBooks 2:EBooks 3:IMarkers 4:EMarkers 5:IRefs 6:ERefs 7:PreText 8:SCase 9:Search 10:PostText 11:RCase 12:Replace 13:Name 14:Comment
            tags, searchText, replaceText = fields[0], fields[9], fields[12]
            # print( f"{searchText=} {replaceText=}")
            if 'H' in tags:
                if searchText.startswith( 'J' ): searchText = f'Y{searchText[1:]}' # Replace first letter J with Y
                try: searchText = NAME_ADJUSTMENT_TABLE[searchText] # Do transforms
                except KeyError: pass

                # newReplaceText = transliterate_Hebrew( replaceText, capitaliseHebrew=searchText[0].isupper() )
                # if newReplaceText != replaceText:
                #     # print(f" Converted Hebrew '{replaceText}' to '{newReplaceText}'")
                #     replaceText = newReplaceText
                replaceText = transliterate_Hebrew( replaceText, capitalise_hebrew=searchText[0].isupper() )
                    # NOTE: The below makes it WORSE
                    # # We replace out the special characters (from our transliteration function)
                    # .replace( 'Ā', 'A' ).replace( 'Ē', 'E' )
                    # .replace( 'Ḩ', 'H' )
                    # .replace( 'ₐ', 'a' ).replace( 'ə', 'e' )
                    # .replace( 'ā', 'a' ).replace( 'ē', 'e' ).replace( 'ī', 'i' ).replace( 'ō', 'o' ).replace( 'ū', 'u' )
                    # .replace( 'ḩ', 'h' ).replace( 'ⱪ', 'k' ).replace( 'q', 'k' ).replace( 'ʦ', 'ts' ).replace( 'ⱱ', 'v' )
                    # )
                if '/' in replaceText:
                    assert 'd' in tags, f"OT {tags=} {searchText=} {replaceText=}"
                    replaceText = replaceText.replace( '(', '' ).replace( ')', '' ) # We don't want the brackets
                    shortenedReplaceText = replaceText.split( '/' )[0]
                    # assert shortenedReplaceText not in state.nameTables['OT'], f"{tags=} {searchText=} {replaceText=} {shortenedReplaceText=}"
                    state.nameTables['OT'][shortenedReplaceText].add( searchText ) # We add an extra entry
                    if searchText.endswith( 'iah' ): # e.g. Azariah
                        state.nameTables['OT'][shortenedReplaceText].add( f'{searchText[:-3]}yah' ) # We add an extra entry
                    elif searchText.endswith( 'ieh' ):
                        state.nameTables['OT'][shortenedReplaceText].add( f'{searchText[:-3]}yeh' ) # We add an extra entry
                    if 'j' in searchText and 'j' not in replaceText: # e.g., Benjamin
                        state.nameTables['OT'][shortenedReplaceText].add( searchText.replace( 'j', 'y' ) ) # We add an extra entry
                    if 'ph' in searchText and 'ph' not in replaceText: # e.g., Naphtali
                        state.nameTables['OT'][shortenedReplaceText].add( searchText.replace( 'ph', 'f' ) ) # We add an extra entry
                    if 'sh' in replaceText and 'sh' not in searchText and 's' in searchText: # e.g., Yerushalem
                        # assert 's' in searchText, f"{searchText=} {replaceText=}"
                        state.nameTables['OT'][shortenedReplaceText].add( searchText.replace( 's', 'sh' ) ) # We add an extra entry
                    if 'th' in searchText and 'th' not in replaceText: # e.g., Yotham
                        state.nameTables['OT'][shortenedReplaceText].add( searchText.replace( 'th', 't' ) ) # We add an extra entry
                    if 'v' in replaceText and 'v' not in searchText and 'b' in searchText: # e.g., Argob
                        state.nameTables['OT'][shortenedReplaceText].add( searchText.replace( 'b', 'v' ) ) # We add an extra entry
                    if 'z' in searchText and 'ts' in replaceText: # e.g., Hatzor
                        state.nameTables['OT'][shortenedReplaceText].add( searchText.replace( 'z', 'ts' ) ) # We add an extra entry
                    if searchText.startswith('Z') and replaceText.startswith('Ts'): # e.g., Ziklag
                        state.nameTables['OT'][shortenedReplaceText].add( f'Ts{searchText[1:]}' ) # We add an extra entry
                # assert replaceText not in state.nameTables['OT'], f"{tags=} {searchText=} {replaceText=}"
                state.nameTables['OT'][replaceText].add( searchText )
                if searchText.endswith( 'iah' ):
                    state.nameTables['OT'][replaceText].add( f'{searchText[:-3]}yah' ) # We add an extra entry
                elif searchText.endswith( 'ieh' ):
                    state.nameTables['OT'][replaceText].add( f'{searchText[:-3]}yeh' ) # We add an extra entry
                if 'j' in searchText: # e.g., Benjamin
                    state.nameTables['OT'][replaceText].add( searchText.replace( 'j', 'y' ) ) # We add an extra entry
                if 'ph' in searchText: # e.g., Naphtali
                    state.nameTables['OT'][replaceText].add( searchText.replace( 'ph', 'f' ) ) # We add an extra entry
                if 'sh' in replaceText and 'sh' not in searchText and 's' in searchText: # e.g., Yerushalem
                    # assert 's' in searchText, f"{searchText=} {replaceText=}"
                    state.nameTables['OT'][replaceText].add( searchText.replace( 's', 'sh' ) ) # We add an extra entry
                if 'th' in searchText and 'th' not in replaceText: # e.g., Yotham
                    state.nameTables['OT'][replaceText].add( searchText.replace( 'th', 't' ) ) # We add an extra entry
                if 'v' in replaceText and 'v' not in searchText and 'b' in searchText: # e.g., Argob
                    state.nameTables['OT'][replaceText].add( searchText.replace( 'b', 'v' ) ) # We add an extra entry
                if 'z' in searchText and 'ts' in replaceText: # e.g., Hatzor
                    state.nameTables['OT'][replaceText].add( searchText.replace( 'z', 'ts' ) ) # We add an extra entry
                if searchText.startswith('Z') and replaceText.startswith('Ts'): # e.g., Ziklag
                    state.nameTables['OT'][replaceText].add( f'Ts{searchText[1:]}' ) # We add an extra entry
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
        vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"    Loaded {len(state.nameTables['OT']):,} OT names." )
    # print( f"{state.nameTables['OT']['Mənaḩēm']=}" ); assert False, "We want to stop here"

    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
        vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"  Loading NT OT names from {NT_OT_NameTable_Filepath}…" )
    state.nameTables['NT_OT'] = defaultdict( set )
    with open( NT_OT_NameTable_Filepath, 'rt', encoding='utf-8' ) as commandTableFile:
        line_number = 0
        for line in commandTableFile:
            line_number += 1
            line = line.rstrip( '\r\n' )
            if not line or line.startswith( '#' ): continue
            tab_count = line.count( '\t' )
            if tab_count>9 and tab_count < (COMMAND_TABLE_NUM_COLUMNS - 1): # Some editors delete trailing columns
                line += '\t' * (COMMAND_TABLE_NUM_COLUMNS - 1 - tab_count) # Add back the empty columns
                tab_count = line.count( '\t' )
            if tab_count != (COMMAND_TABLE_NUM_COLUMNS - 1):
                logging.critical( f"Skipping line {line_number} which contains {tab_count} tabs (instead of {COMMAND_TABLE_NUM_COLUMNS - 1})" )
            if line == COMMAND_HEADER_LINE:
                continue # as no need to save this

            # Get the fields and check some of them
            fields = line.split( '\t' ) # 0:Tags 1:IBooks 2:EBooks 3:IMarkers 4:EMarkers 5:IRefs 6:ERefs 7:PreText 8:SCase 9:Search 10:PostText 11:RCase 12:Replace 13:Name 14:Comment
            tags, searchText, replaceText = fields[0], fields[9], fields[12]
            # print( f"{searchText=} {replaceText=}")
            if 'HG' in tags:
                if searchText.startswith( 'J' ): searchText = f'Y{searchText[1:]}' # Replace first letter J with Y
                newReplaceText = transliterate_Greek( transliterate_Hebrew( replaceText, capitalise_hebrew=searchText[0].isupper() ) )
                if newReplaceText != replaceText:
                    # print(f" Converted Hebrew/Greek '{replaceText}' to '{newReplaceText}'")
                    replaceText = newReplaceText
                if '/' in replaceText:
                    assert 'd' in tags, f"OT_NT {tags=} {searchText=} {replaceText=}"
                    replaceText = replaceText.replace( '(', '' ).replace( ')', '' ) # We don't want the brackets
                    shortenedReplaceText = replaceText.split( '/' )[0]
                    # assert shortenedReplaceText not in state.nameTables['NT_OT'], f"{tags=} {searchText=} {replaceText=} {shortenedReplaceText=}"
                    state.nameTables['NT_OT'][shortenedReplaceText].add ( searchText ) # We add an extra entry
                # assert replaceText not in state.nameTables['NT_OT'], f"{tags=} {searchText=} {replaceText=}"
                state.nameTables['NT_OT'][replaceText].add( searchText )
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
        vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"    Loaded {len(state.nameTables['NT_OT']):,} NT OT names." )

    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 1:
        vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"  Loading NT names from {NT_NameTable_Filepath}…" )
    state.nameTables['NT'] = defaultdict( set )
    with open( NT_NameTable_Filepath, 'rt', encoding='utf-8' ) as commandTableFile:
        line_number = 0
        for line in commandTableFile:
            line_number += 1
            line = line.rstrip( '\r\n' )
            if not line or line.startswith( '#' ): continue
            tab_count = line.count( '\t' )
            if tab_count>9 and tab_count < (COMMAND_TABLE_NUM_COLUMNS - 1): # Some editors delete trailing columns
                line += '\t' * (COMMAND_TABLE_NUM_COLUMNS - 1 - tab_count) # Add back the empty columns
                tab_count = line.count( '\t' )
            if tab_count != (COMMAND_TABLE_NUM_COLUMNS - 1):
                logging.critical( f"Skipping line {line_number} which contains {tab_count} tabs (instead of {COMMAND_TABLE_NUM_COLUMNS - 1})" )
            if line == COMMAND_HEADER_LINE:
                continue # as no need to save this

            # Get the fields and check some of them
            fields = line.split( '\t' ) # 0:Tags 1:IBooks 2:EBooks 3:IMarkers 4:EMarkers 5:IRefs 6:ERefs 7:PreText 8:SCase 9:Search 10:PostText 11:RCase 12:Replace 13:Name 14:Comment
            tags, searchText, replaceText = fields[0], fields[9], fields[12]
            # print( f"{searchText=} {replaceText=}")
            if 'G' in tags:
                if searchText.startswith( 'J' ): searchText = f'Y{searchText[1:]}' # Replace first letter J with Y
                newReplaceText = transliterate_Greek( replaceText )
                if newReplaceText != replaceText:
                    # print(f" Converted Greek '{replaceText}' to '{newReplaceText}'")
                    replaceText = newReplaceText
                if '/' in replaceText:
                    assert 'd' in tags, f"NT {tags=} {searchText=} {replaceText=}"
                    replaceText = replaceText.replace( '(', '' ).replace( ')', '' ) # We don't want the brackets
                    shortenedReplaceText = replaceText.split( '/' )[0]
                    # assert shortenedReplaceText not in state.nameTables['NT'], f"{tags=} {searchText=} {replaceText=} {shortenedReplaceText=}"
                    state.nameTables['NT'][shortenedReplaceText].add( searchText ) # We add an extra entry
                # assert replaceText not in state.nameTables['NT'], f"{tags=} {searchText=} {replaceText=}"
                state.nameTables['NT'][replaceText].add( searchText )
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
        vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"    Loaded {len(state.nameTables['NT']):,} NT names." )
# end of check_OET-RV_vocab_use.loadHebGrkNameTables


illegalWordLinkRegex1 = re.compile( '[0-9]¦' ) # Has digits BEFORE the broken pipe
illegalWordLinkRegex2 = re.compile( '¦[1-9][0-9]{0,5}[a-z]' ) # Has letters immediately AFTER the wordlink number
doubledND, badAddND, badNDAdd = '\\nd \\nd ', '\\add \\nd ', '\\nd*\\add*'
def check_OET_RV( checkVersionAbbrev:str ):
    """
    xxxx
    """
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag:
        fnPrint( DEBUGGING_THIS_MODULE, f"check_OET_RV( {checkVersionAbbrev} )" )

    if BibleOrgSysGlobals.maxProcesses > 1 \
    and not BibleOrgSysGlobals.alreadyMultiprocessing: # Get our subprocesses ready and waiting for work
        # Process all the books as quickly as possible
        parameters = [(checkVersionAbbrev, BBB) for BBB in BOOKLIST_66] # Can only pass a single parameter to map
        if BibleOrgSysGlobals.verbosityLevel > 1:
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, f"check_OET_RV: Processing {len(BOOKLIST_66)} ESFM books using {min(BibleOrgSysGlobals.maxProcesses,len(BOOKLIST_66))} processes…" )
            vPrint( 'Quiet', DEBUGGING_THIS_MODULE, "  NOTE: Outputs (including error and warning messages) from loading various books may be interspersed." )
        BibleOrgSysGlobals.alreadyMultiprocessing = True
        with multiprocessing.Pool( processes=BibleOrgSysGlobals.maxProcesses ) as pool: # start worker processes
            results = pool.map( _check_OET_RV_book_MP, parameters ) # have the pool do our loads
            assert len(results) == len(BOOKLIST_66)
            for bookSimpleListedAdds, bookSimpleListedAddsNS, bookProperNounAdds, bookProperNounAddsNS, bookFirstPartMatchedAdds, \
                        bookFirstPartMatchedAddsNS, bookManualMatchedAdds, bookManualMatchedAddsNS in results:
                totalSimpleListedAdds += bookSimpleListedAdds
                totalSimpleListedAddsNS += bookSimpleListedAddsNS
                totalProperNounAdds += bookProperNounAdds
                totalProperNounAddsNS += bookProperNounAddsNS
                totalFirstPartMatchedAdds += bookFirstPartMatchedAdds
                totalFirstPartMatchedAddsNS += bookFirstPartMatchedAddsNS
                totalManualMatchedAdds += bookManualMatchedAdds
                totalManualMatchedAddsNS += bookManualMatchedAddsNS
        BibleOrgSysGlobals.alreadyMultiprocessing = False
    else: # Just single threaded
        # Process the books one by one
        for BBB in BOOKLIST_66:
            bookSimpleListedAdds, bookSimpleListedAddsNS, bookProperNounAdds, bookProperNounAddsNS, bookFirstPartMatchedAdds, \
                bookFirstPartMatchedAddsNS, bookManualMatchedAdds, bookManualMatchedAddsNS = check_OET_RV_book( BBB, lv, rv, OET_LV_ESFM_InputFolderPath )
            totalSimpleListedAdds += bookSimpleListedAdds
            totalSimpleListedAddsNS += bookSimpleListedAddsNS
            totalProperNounAdds += bookProperNounAdds
            totalProperNounAddsNS += bookProperNounAddsNS
            totalFirstPartMatchedAdds += bookFirstPartMatchedAdds
            totalFirstPartMatchedAddsNS += bookFirstPartMatchedAddsNS
            totalManualMatchedAdds += bookManualMatchedAdds
            totalManualMatchedAddsNS += bookManualMatchedAddsNS

    if totalSimpleListedAdds or totalProperNounAdds or totalFirstPartMatchedAdds or totalManualMatchedAdds:
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
            vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"  Did total of {totalSimpleListedAdds:,} simple listed adds, {totalProperNounAdds:,} proper noun adds, {totalFirstPartMatchedAdds:,} first part adds and {totalManualMatchedAdds:,} manual adds." )
    else: vPrint( 'Normal', DEBUGGING_THIS_MODULE, "  No new word connections made." )
    if totalSimpleListedAddsNS or totalProperNounAddsNS or totalFirstPartMatchedAddsNS or totalManualMatchedAddsNS:
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
            vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"  Did total of {totalSimpleListedAddsNS:,} simple listed nomina sacra (NS), {totalProperNounAddsNS:,} proper noun NS, {totalFirstPartMatchedAddsNS:,} first part NS and {totalManualMatchedAddsNS:,} manual NS." )
    else: vPrint( 'Info', DEBUGGING_THIS_MODULE, "  No new nomina sacra connections made." )
# end of check_OET-RV_vocab_use.check_OET_RV


def _check_OET_RV_book_MP( givenParameters ):
    """
    Multiprocessing version!
    Load the requested book if it's not already loaded

    Parameter is a 2-tuple containing the parameters.
    """
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag:
        fnPrint( DEBUGGING_THIS_MODULE, f"_check_OET_RV_book_MP( {givenParameters} )" )
    return check_OET_RV_book( *givenParameters )
# end of check_OET-RV_vocab_use._check_OET_RV_book_MP

def check_OET_RV_book( versionAbbrev:str, BBB:str ):
    """
    XXX
    """
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag:
        fnPrint( DEBUGGING_THIS_MODULE, f"check_OET_RV_book( {BBB} against {versionAbbrev} )" )
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
        vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"  Processing words for OET {BBB} against {versionAbbrev}…" )

    rv, ov = state.preloadedBibles['OET-RV'], state.preloadedBibles[versionAbbrev]
    numChapters = rv.getNumChapters( BBB )
    if numChapters >= 1:
        for c in range( 1, numChapters+1 ):
            C = str(c)
            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 3:
                vPrint( 'Info', DEBUGGING_THIS_MODULE, f"      Checking words for {BBB} {C}…" )
            numVerses = rv.getNumVerses( BBB, c )
            if numVerses is None: # something unusual
                logging.critical( f"check_OET_RV: no verses found for OET-LV {BBB} {C}" )
                continue
            havePsalmTitles = bos_books_codes_py.has_psalm_title( BBB, C )
            for v in range( 1, numVerses+1 ): # Note: some Psalms have an extra verse in OET-LV (because /d is v1)
                V = str(v)
                try:
                    rvVerseEntryList, _rvCcontextList = rv.getContextVerseData( (BBB, C, str(v-1) if havePsalmTitles and v>1 else V) )
                except KeyError:
                    logging.critical( f"Seems we have no OET-RV {BBB} {c}:{v} -- versification issue?" )
                    continue
                # OET-RV has /d and v1 all inside v1, but we need to separate them out to match OET-LV correctly
                if havePsalmTitles and v in (1,2):
                    adjustedRvVerseEntryList = InternalBibleEntryList()
                    for rvEntry in rvVerseEntryList:
                        rvMarker = rvEntry.getMarker()
                        if v==1 and rvMarker in ('v~','XXXp~'): continue # don't want these
                        if v==2 and rvMarker == 'd': continue # don't want this
                        adjustedRvVerseEntryList.append( rvEntry )
                    rvVerseEntryList = adjustedRvVerseEntryList
                try:
                    lvVerseEntryList, _lvCcontextList = lv.getContextVerseData( (BBB, C, V) )
                except KeyError:
                    logging.critical( f"Seems we have no OET-LV {BBB} {c}:{v} -- versification issue?" )
                    assert False, "We want to stop here"
                    continue
                # if BBB=='PSA' and v<3: # and c in (3,23,29)
                #     dPrint( 'Normal', DEBUGGING_THIS_MODULE, f"\nRV entries for {BBB} {C}:{V}: ({len(rvVerseEntryList)}) {rvVerseEntryList}")
                #     dPrint( 'Normal', DEBUGGING_THIS_MODULE, f"LV entries for {BBB} {C}:{V}: ({len(lvVerseEntryList)}) {lvVerseEntryList}")

                check_OET_RV_Verse( BBB, c, v, rvVerseEntryList, lvVerseEntryList ) # Check that any existing word numbers are in the expected range

                (numSimpleListedAdds,numSimpleListedAddsNS), (numProperNounAdds,numProperNounAddsNS), (numFirstPartMatchedAdds,numFirstPartMatchedAddsNS), (numManualMatchedAdds,numManualMatchedAddsNS) \
                            = check_OET_RV_Verse( BBB, c, v, rvVerseEntryList, lvVerseEntryList ) # updates state.rvESFMLines
                bookSimpleListedAdds += numSimpleListedAdds
                bookSimpleListedAddsNS += numSimpleListedAddsNS
                bookProperNounAdds += numProperNounAdds
                bookProperNounAddsNS += numProperNounAddsNS
                bookFirstPartMatchedAdds += numFirstPartMatchedAdds
                bookFirstPartMatchedAddsNS += numFirstPartMatchedAddsNS
                bookManualMatchedAdds += numManualMatchedAdds
                bookManualMatchedAddsNS += numManualMatchedAddsNS
    else:
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 4:
            dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"check_OET_RV {BBB} has {numChapters} chapters!!!" )
        assert BBB in ('INT','FRT',)

    newESFMtext = '\n'.join( state.rvESFMLines ) \
                        .replace( '\\nd* \\nd ', ' ' ) # Concatenate consecutive nd fields
    if newESFMtext != state.rvESFMText:
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 3:
            dPrint( 'Info', DEBUGGING_THIS_MODULE, f"{BBB} ESFM text has changed {len(state.rvESFMText):,} chars -> {len(newESFMtext):,} chars" )
        if BBB=='ACT': newESFMtext = newESFMtext.replace( ' 120¦', ' 12Z¦' ) # Avoid false alarm
        illegalWordLinkRegex1Match = illegalWordLinkRegex1.search( newESFMtext)
        assert not illegalWordLinkRegex1Match, f"illegalWordLinkRegex1 failed before saving {BBB} with '{newESFMtext[illegalWordLinkRegex1Match.start()-5:illegalWordLinkRegex1Match.end()+5]}'" # Don't want double-ups of wordlink numbers
        if BBB=='ACT': newESFMtext = newESFMtext.replace( ' 12Z¦', ' 120¦' ) # Avoided false alarm
        illegalWordLinkRegex2Match = illegalWordLinkRegex2.search( newESFMtext)
        assert not illegalWordLinkRegex2Match, f"illegalWordLinkRegex2 failed before saving {BBB} with '{newESFMtext[illegalWordLinkRegex2Match.start()-5:illegalWordLinkRegex2Match.end()+5]}'" # Don't want double-ups of wordlink numbers
        assert doubledND not in newESFMtext, f"doubled \\nd check failed before saving {BBB} with '{newESFMtext[newESFMtext.index(doubledND)-10:newESFMtext.index(doubledND)+35]}'"
        assert badAddND not in newESFMtext, f"\\nd in \\add start check failed before saving {BBB} with '{newESFMtext[newESFMtext.index(badAddND)-10:newESFMtext.index(badAddND)+35]}'"
        assert badNDAdd not in newESFMtext, f"\\nd in \\add end check failed before saving {BBB} with '{newESFMtext[newESFMtext.index(badNDAdd)-10:newESFMtext.index(badNDAdd)+35]}'"
        # NOTE: '*?' has to have a space before it, because \\add*? might occur at the end of a question
        for wronglyOrderedCombo in ('+?','=?','<?','>?','≡?','&?','@?',' *?','#?','%?','^?','≈?','$?'):
            assert wronglyOrderedCombo not in newESFMtext, f"Wrongly ordered combo check failed with '{wronglyOrderedCombo}' before saving {BBB} with '{newESFMtext[newESFMtext.index(wronglyOrderedCombo)-10:newESFMtext.index(wronglyOrderedCombo)+35]}'"
        # with open( rvESFMFilepath, 'wt', encoding='UTF-8' ) as esfmFile:
        #     esfmFile.write( newESFMtext )
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
            vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"    Did {bookSimpleListedAdds:,} simple listed adds, {bookProperNounAdds:,} proper noun adds, {bookFirstPartMatchedAdds:,} first part adds and {bookManualMatchedAdds:,} manual adds for {BBB}." )
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
            vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"    Did {bookSimpleListedAddsNS:,} simple listed NS, {bookProperNounAddsNS:,} proper noun NS, {bookFirstPartMatchedAddsNS:,} first part NS and {bookManualMatchedAddsNS:,} manual NS for {BBB}." )
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 2:
            vPrint( 'Normal', DEBUGGING_THIS_MODULE, f"      Saved OET-RV {BBB} {len(newESFMtext):,} bytes to {rvESFMFilepath}" )
    else:
        # assert bookSimpleListedAdds == bookProperNounAdds == 0
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.verbosityLevel >= 3:
            vPrint( 'Info', DEBUGGING_THIS_MODULE, f"    No changes made to OET-RV {BBB}." )

    return bookSimpleListedAdds, bookSimpleListedAddsNS, bookProperNounAdds, bookProperNounAddsNS, bookFirstPartMatchedAdds, \
            bookFirstPartMatchedAddsNS, bookManualMatchedAdds, bookManualMatchedAddsNS
# end of check_OET-RV_vocab_use.check_OET_RV_book


wordLinkRegex = re.compile( '¦[1-9][0-9]{0,5}(?:\\+[1-9][0-9]{0,5})*' ) # Includes '+'-joined numbers, e.g., 'Israelis¦25551+25552' where one OET-RV word translates several source words
def check_OET_RV_Verse( BBB:str, c:int,v:int, rvEntryList, lvEntryList ) -> None:
    """
    If the OET-RV verse has any existing word numbers,
        check against the OET-LV verse to ensure that they're in the correct range.

    This check is specifically to catch copy and paste errors where a word number accidentally gets wrongly copied into a different verse.
    """
    # fnPrint( DEBUGGING_THIS_MODULE, f"check_OET_RV( {BBB} {c}:{v} {len(rvEntryList)}, {len(lvEntryList)} )" )
    NT = bos_books_codes_py.is_new_testament_nr( BBB )
    if NT:
        assert state.wordTableHeaderList['NT'].index('VLTGlossWords')+1 == GLOSS_COLUMN__NUMBER, f"{state.wordTableHeaderList['NT'].index('VLTGlossWords')+1=} {GLOSS_COLUMN__NUMBER=} {state.wordTableHeaderList=}" # Check we have the correct column below

    discovered_OET_RV_word_numbers = []
    haveVerseRange = False
    for rvEntry in rvEntryList:
        rvMarker, rvRest = rvEntry.getMarker(), rvEntry.getTextWithWordNumbers()
        if rvMarker == 'v' and '-' in rvRest: haveVerseRange = True
        # print( f"Check OET-RV {BBB} {c}:{v} {rvMarker}='{rvRest}'")
        startIndex = 0
        while True:
            wordLinkRegexMatch = wordLinkRegex.search( rvRest, startIndex )
            if not wordLinkRegexMatch: break
            # print( f"Check OET-RV {BBB} {c}:{v} {rvMarker}='{rvRest}' {wordLinkRegexMatch.group()=}" )
            discovered_OET_RV_word_numbers.extend( int(numberStr) for numberStr in wordLinkRegexMatch.group()[1:].split( '+' ) )
            startIndex = wordLinkRegexMatch.end() + 1
    if not discovered_OET_RV_word_numbers:
        return # nothing to see here
    # print( f"Check OET-RV {BBB} {c}:{v} {discovered_OET_RV_word_numbers=}" )

    minLVWordNumber, maxLVWordNumber = 999_9999, 0
    for lvEntry in lvEntryList:
        lvMarker,lvRest = lvEntry.getMarker(), lvEntry.getTextWithWordNumbers()
        # print( f"Check OET-LV {BBB} {c}:{v} {lvMarker}='{lvRest}'")
        startIndex = 0
        while True:
            wordLinkRegexMatch = wordLinkRegex.search( lvRest, startIndex )
            if not wordLinkRegexMatch: break
            # print( f"Check OET-LV {BBB} {c}:{v} {lvMarker}='{lvRest}' {wordLinkRegexMatch.group()=}" )
            wordNumber = int( wordLinkRegexMatch.group()[1:])
            if wordNumber < minLVWordNumber: minLVWordNumber = wordNumber
            if wordNumber > maxLVWordNumber: maxLVWordNumber = wordNumber
            startIndex = wordLinkRegexMatch.end() + 1
    # print( f"Check OET-RV {BBB} {c}:{v} {minLVWordNumber=} {maxLVWordNumber=}" )

    for discovered_RV_word_number in discovered_OET_RV_word_numbers:
        if discovered_RV_word_number < minLVWordNumber or discovered_RV_word_number > maxLVWordNumber:
            if haveVerseRange:
                logging.warning( f"OET-RV {BBB} {c}:{v} {discovered_OET_RV_word_numbers=} HAS VERSE RANGE {minLVWordNumber=} {maxLVWordNumber=}" )
            elif BBB == 'PSA':
                logging.error( f"OET-RV {BBB} {c}:{v} {discovered_RV_word_number=} OUT OF RANGE IN (PSALM VERSIFICATION MISMATCH???) {minLVWordNumber=} {maxLVWordNumber=} from {discovered_OET_RV_word_numbers=}" )
            else:
                raise ValueError( f"OET-RV {BBB} {c}:{v} {discovered_RV_word_number=} OUT OF RANGE {minLVWordNumber=} {maxLVWordNumber=} from {discovered_OET_RV_word_numbers=}" )
# end of check_OET-RV_vocab_use.check_OET_RV_Verse


GLOSS_COLUMN__NUMBER = 5
def check_OET_RV_Verse( BBB:str, c:int,v:int, rvEntryList, lvEntryList ) -> Tuple[Tuple[int,int],Tuple[int,int],Tuple[int,int],Tuple[int,int]]:
    """
    Some undocumented documentation of the NT GlossCaps column from state.wordTable:
        ●    U – lexical entry capitalized
        ●    W – proper noun
        ●    G – reference to deity
        ●    P – paragraph boundary
        ●    S – start of sentence
        ●    D – quoted dialog
        ●    V – vocative title
        ●    B – Biblical quotation
        ●    R – other quotation
        ●    T – translated words
        ●    N – nomina sacra (our addition)

        ●    h – partial word capitalized
        ●    n – named but not proper name
        ●    b – incorporated Biblical quotation
        ●    c – continuation of quotation
        ●    e – emphasized words (scare quotes)
    The lowercase letters mark other significant places where the words are not normally capitalized.
    """
    connectRef = f'{BBB}_{c}:{v}'
    # fnPrint( DEBUGGING_THIS_MODULE, f"check_OET_RV( {BBB} {c}:{v} {len(rvEntryList)}, {len(lvEntryList)} )" )
    # if connectRef == 'PSA_54:1':
    #     print( f"\ncheck_OET_RV( {connectRef} {len(rvEntryList)} {rvEntryList=}, {len(lvEntryList)} {lvEntryList=} )" )
    NT = bos_books_codes_py.is_new_testament_nr( BBB )
    if NT:
        assert state.wordTableHeaderList['NT'].index('VLTGlossWords')+1 == GLOSS_COLUMN__NUMBER, f"{state.wordTableHeaderList['NT'].index('VLTGlossWords')+1=} {GLOSS_COLUMN__NUMBER=} {state.wordTableHeaderList=}" # Check we have the correct column below

    rvText = ''
    for rvEntry in rvEntryList:
        rvMarker, rvRest = rvEntry.getMarker(), rvEntry.getTextWithWordNumbers()
        # print( f"OET-RV {connectRef} {rvMarker}='{rvRest}'")
        if rvMarker in ('v~','XXXp~','d'):
            if rvRest and '\\z' in rvRest: rvRest = POETRY_COLOURING_MARKER_REGEX.sub( '', rvRest )
            if rvRest and rvRest[0] in LINE_START_CHARACTERS: # Parallelism or reordered verse character
                rvRest = rvRest[1:]
            rvText = f"{rvText}{' ' if rvText else ''}{rvRest}"
    lvText = ''
    for lvEntry in lvEntryList:
        lvMarker,lvRest = lvEntry.getMarker(), lvEntry.getTextWithWordNumbers()
        if lvMarker in ('v~','XXXp~'):
            lvText = f"{lvText}{' ' if lvText else ''}{lvRest.replace('+','')}"
            # lvTextSimplified = lvText.replace('¦','').replace('0','').replace('1','').replace('2','').replace('3','').replace('4','').replace('5','').replace('6','').replace('7','').replace('8','').replace('9','') \
            #                     .replace('¬','').replace('_',' ').replace('  ',' ') \
            #                     .replace('before','').replace('forget','').replace('forgive','').replace('forty','').replace('therefore','').replace('fore','') \
            #                     .replace('tolerable for','').replace('account for','').replace('prepared for','').replace('waiting for','').replace('ing for','').replace('ous for','') \
            #                     .replace('for all','').replace('for her','').replace('for him','').replace('for me','').replace('for them','').replace('for you','').replace('for us','') \
            #                     .replace('for days','').replace('for months','')
            # if lvTextSimplified.startswith( 'for ' ) or lvTextSimplified.startswith( 'For ' ) or ' for ' in lvTextSimplified or 'For ' in lvTextSimplified:
            #     print( f"FOR: {BBB}_{c}:{v}, '{lvTextSimplified.replace('for','FOR').replace('For','FOR')}'" )
            #     forList.append( f"{BBB}_{c}:{v}" )
    if not rvText or not lvText: return (0,0), (0,0), (0,0), (0,0)

    rvAdjText = rvText.replace('◘','').replace('≈','').replace('$','').replace('…','') \
                .replace('.','').replace(',','').replace(':','').replace(';','').replace('?','').replace('!','') \
                .replace('/',' ').replace('—',' ') \
                .replace( '(', '').replace( ')', '' ) \
                .replace( '“', '' ).replace( '”', '' ).replace( '‘', '' ).replace( '’', '') \
                .replace('  ',' ').strip()
    lvAdjText = lvText.replace('_',' ').replace('=',' ').replace('÷',' ') \
                .replace('˱','').replace('˲','') \
                .replace('0/','0 ').replace('1/','1 ').replace('2/','2 ').replace('3/','3 ').replace('4/','4 ').replace('5/','5 ').replace('6/','6 ').replace('7/','7 ').replace('8/','8 ').replace('9/','9 ') \
                .replace('.','').replace(',','').replace(':','').replace(';','').replace('?','').replace('!','') \
                .replace( '(', '').replace( ')', '' ) \
                .replace('   ',' ').replace('  ',' ').strip()
    if lvAdjText.startswith( '/' ): lvAdjText = lvAdjText[1:]
    # print( f"({len(rvAdjText)}) {rvAdjText=}")
    # print( f"({len(lvAdjText)}) {lvAdjText=}")
    if not rvAdjText or not lvAdjText: return (0,0), (0,0), (0,0), (0,0)

    lvWords = lvAdjText.split( ' ' )
    rvWords1 = rvAdjText.split( ' ' )
    # for lvWord in lvWords:
    #     assert lvWord.count( '¦' ) == 1, f"Bad {lvWord=} from {BBB} {c}:{v} {lvText=}"
    for rvWord in rvWords1:
        assert rvWord.count( '¦' ) <= 1 or '-' in rvWord, f"Bad {rvWord=} from {BBB} {c}:{v} {lvText=}"
    # print( f"({len(rvWords)}) {rvWords=}")
    # print( f"({len(lvWords)}) {lvWords=}")
    # if BBB=='PSA' and c in (3,23,29) and v<3: print( f"{connectRef} {lvWords=} {rvWords1=}" )

    # Remove DOM's from word list
    #   These are capitalised, but untranslated, so remove them here (because won't ever be in RV)
    initialNumWords = len( lvWords )
    for lvIndex, lvWord in enumerate( reversed( lvWords), start=1 ):
        # print( f"  {lvIndex} {lvWord=}" )
        if lvWord.startswith( 'DOM¦' ):
            lvWords.pop( initialNumWords - lvIndex )
            # print( f"    ({len(lvWords)}) {lvWords=}")
    # print( f"({len(lvWords)}) {lvWords=}")
    assert lvWords

    # if 0: # Mostly works but a couple of exceptions
    #     badIx = None
    #     for ix,lvWord in enumerate( lvWords ):
    #         if lvWord == 'Galilaia': continue # These two bad lines are from 2 Ti NOT Galilaia TODO
    #         if lvWord == 'NOT': badIx = ix
    #         else:
    #             assert lvWord, f"{lvText=} {lvAdjText=}"
    #             assert lvWord.count( '¦' ) == 1, f"{connectRef} {lvWord=}" # Check that we haven't been retagging already tagged RV words
    #     if badIx is not None: lvWords.pop( badIx )

    assert rvWords1
    rvWords = []
    for rvWord in rvWords1:
        assert rvWord, f"{connectRef} {rvText=} {rvAdjText=}"
        rvWordBits = rvWord.split( '-' )
        if len(rvWordBits) == 1: # No hyphen
            assert rvWord.count( '¦' ) <= 1, f"{connectRef} {rvWord=} {rvText=} {rvAdjText=}" # Check that we haven't been retagging already tagged RV words
            rvWords.append( rvWord )
        elif rvWordBits[1][0].isupper(): # Hyphenated and with a capital letter, e.g., Kiriat-Arba (may even have three parts)
            for rvWordBit in rvWordBits:
                assert rvWordBit.count( '¦' ) <= 1, f"{connectRef} {rvWordBit=} {rvText=} {rvAdjText=}" # Check that we haven't been retagging already tagged RV words
                rvWords.append( rvWordBit )

    numSimpleListedAdds,numSimpleListedNS = matchOurListedSimpleWords( BBB, c,v, rvWords, lvWords )

    # Now get the uppercase words
    rvUpperWords = [rvWord for rvWord in rvWords if rvWord[0].isupper()]
    lvUpperWords = [lvWord for lvWord in lvWords if (lvWord[0].isupper() or (lvWord[0] in 'ʼˊ' and lvWord[1].isupper()))]
    # print( f"{rvText=} {lvText=}" )

    if lvUpperWords and lvText[0].isupper(): # Try to determine why the first word was capitalised
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 3:
            dPrint( 'Info', DEBUGGING_THIS_MODULE, f"{lvUpperWords=} from {lvText=}")
        firstLVUpperWord, firstLVUpperNumber = lvUpperWords[0].split( '¦' )
        rowForFirstLVUpperWord = state.wordTable['NT' if NT else 'OT'][int(firstLVUpperNumber)]
        if NT:
            firstLVUpperWordCapsFlags = rowForFirstLVUpperWord[state.wordTableHeaderList['NT'].index('GlossCaps')]
            # print( f"{firstLVUpperWordCapsFlags=} from {rowForFirstLVUpperWord=}" )
            if 'G' not in firstLVUpperWordCapsFlags and 'W' not in firstLVUpperWordCapsFlags and firstLVUpperWord!='I':
                # print( f"Removing first LV Uppercase word: '{lvUpperWords[0]}' with '{firstLVUpperWordCapsFlags}'")
                lvUpperWords.pop(0) # Throw away the first word because it might just be capitalised for being at the beginning of the sentence.
        else: # OT
            firstLVUpperWordCapsFlags = rowForFirstLVUpperWord[state.wordTableHeaderList['OT'].index('GlossCapitalisation')]
            # print( f"{firstLVUpperWordCapsFlags=} from {rowForFirstLVUpperWord=}" )
            if 'S' in firstLVUpperWordCapsFlags and firstLVUpperWord!='I':
                # print( f"Removing first LV Uppercase word: '{lvUpperWords[0]}' with '{firstLVUpperWordCapsFlags}'")
                lvUpperWords.pop(0) # Throw away the first word because it might just be capitalised for being at the beginning of the sentence.
    # if rvText[0].isupper():
    #   rvUpperWords.pop(0) # Throw away the first word because it might just be capitalised for being at the beginning of the sentence.
    # print( f"({len(rvUpperWords)}) {rvUpperWords=}")
    # print( f"({len(lvUpperWords)}) {lvUpperWords=}")
    numIdenticalProperNounAdds,numIdenticalProperNounNS = matchIdenticalProperNouns( BBB, c,v, rvUpperWords, lvUpperWords ) if rvUpperWords and lvUpperWords else (0,0)
    numAdjustedProperNounAdds,numAdjustedProperNounNS = matchAdjustedProperNouns( BBB, c,v, rvUpperWords, lvUpperWords ) if rvUpperWords and lvUpperWords else (0,0)

    numFirstPartMatchedWords,numFirstPartMatchedWordsNS = matchWordsFirstParts( BBB, c,v, rvWords, lvWords )

    numHandmatches,numHandmatchesNS = matchWordsManually( BBB, c,v, rvWords, lvWords )

    return (numSimpleListedAdds,numSimpleListedNS), \
           (numIdenticalProperNounAdds+numAdjustedProperNounAdds,numIdenticalProperNounNS+numAdjustedProperNounNS), \
           (numFirstPartMatchedWords,numFirstPartMatchedWordsNS), \
           (numHandmatches,numHandmatchesNS)
# end of check_OET-RV_vocab_use.check_OET_RV_Verse


def matchOurListedSimpleWords( BBB:str, c:int,v:int, rvWordList:List[str], lvWordList:List[str] ) -> Tuple[int,int]:
    """
    If the simple word (e.g., nouns) only occur once in the RV verse and once in the LV verse,
        we assume that we can match them, i.e., copy the wordlink numbers from the LV into the RV.
    """
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag:
        fnPrint( DEBUGGING_THIS_MODULE, f"matchOurListedSimpleWords( {BBB} {c}:{v} {rvWordList}, {lvWordList} )" )
    assert rvWordList and lvWordList

    NT = bos_books_codes_py.is_new_testament_nr( BBB )

    numAdded = numNS = 0
    for simpleNoun in SIMPLE_WORDS:
        # print( f"{simpleNoun}" )
        lvIndexList = []
        for lvN,lvWord in enumerate( lvWordList ):
            # assert lvWord.isalpha(), f"'{lvWord}'" # Might contain an apostrophe
            if f'{simpleNoun}¦' in lvWord:
                lvIndexList.append( lvN )
        if not lvIndexList: continue
        # print( f"{BBB} {c}:{v} {simpleNoun=} {lvIndexList=}" )
        rvIndexList = []
        for rvN,rvWord in enumerate( rvWordList ):
            # assert rvWord.isalpha(), f"'{rvWord}'" # Might contain an apostrophe
            if rvWord == simpleNoun:
                rvIndexList.append( rvN )
        if not rvIndexList: continue

        if len(rvIndexList) != 1 or len(lvIndexList) != 1: # then I don't think we can guarantee matching the right words
            return numAdded,numNS
        assert len(rvIndexList) == len(lvIndexList), f"{BBB} {c}:{v} {simpleNoun=} {rvIndexList=} {lvIndexList=}"

        lvNumbers = []
        for lvN in lvIndexList:
            assert '¦' in lvWordList[lvN], f"{lvN=} {lvWordList[lvN]=} from {lvWordList=}"
            lvNoun,lvWordNumber,lvWordRow = getLVWordRow( lvWordList[lvN], 'NT' if NT else 'OT' )
            lvNumbers.append( lvWordNumber )
        assert len(lvNumbers) == 1 # NOT TRUE: If there's two 'camels' in the verse, we expect both to have the same word number
        for rvN in rvIndexList:
            rvNoun = rvWordList[rvN]
            if rvNoun.lower() == lvNoun.lower():
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 3:
                    dPrint( 'Info', DEBUGGING_THIS_MODULE, f"matchOurListedSimpleWords() from {BBB} {c}:{v} {rvN=} {lvWordNumber=} {lvNoun=} is adding a number to RV {rvNoun=}")
                result = addNumberToRVWord( BBB, c,v, rvNoun, lvWordNumber )
                if result:
                    numAdded += 1
                    if NT and 'N' in state.wordTable['NT' if NT else 'OT'][lvWordNumber][state.wordTableHeaderList['NT' if NT else 'OT'].index('GlossCaps')]:
                        numNS += 1
            # else:
            #     dPrint( 'Normal', DEBUGGING_THIS_MODULE, f"ERROR matchOurListedSimpleWords() would have connected LV '{lvNoun}' to RV '{rvNoun}' at {BBB} {c}:{v} {rvN=}")

    return numAdded,numNS
# end of check_OET-RV_vocab_use.matchOurListedSimpleWords


def matchWordsFirstParts( BBB:str, c:int,v:int, rvWordList:List[str], lvWordList:List[str] ) -> Tuple[int,int]:
    """
    If the longish word only occurs once in the LV word list
        and a similar starting word only occurs on in the RV word list
            we assume that we can match them, i.e., copy the wordlink numbers from the LV into the RV.

    This handles tense changes, e.g., LV despising and RV despised.
    """
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag:
        fnPrint( DEBUGGING_THIS_MODULE, f"matchWordsFirstParts( {BBB} {c}:{v} {rvWordList}, {lvWordList} )" )
    assert rvWordList and lvWordList

    NT = bos_books_codes_py.is_new_testament_nr( BBB )

    # Firstly make a matching list of LV words without the word numbers
    simpleLVWordList = []
    for lvWordStr in lvWordList:
        try: lvWord, lvNumber = lvWordStr.split( '¦' )
        except ValueError:
            if lvWordStr != 'to':
                logging.critical( f"matchWordsFirstParts failed on {lvWordStr=} from {BBB} {c}:{v} {lvWordList=}" )
            lvWord = lvWordStr # One or two little mess-ups
        simpleLVWordList.append( lvWord )

    numAdded = numNS = 0
    for lvIx,lvWord in enumerate( simpleLVWordList ):
        if len(lvWord) < 5: continue # We only process longer words
        if simpleLVWordList.count( lvWord ) != 1: continue # We can't distinguish between two usages in one verse
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 4:
            dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"{lvWord=} {lvNumber=}" )

        lvWordStart = lvWord[:5] # Get the first 5 letters
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 4:
            dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"  Looking for RV '{lvWordStart}' from LV '{lvWord}'" )
        rvIndexes = []
        for rvIx,rvWord in enumerate( rvWordList ):
            if rvWord.startswith( lvWordStart ):
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 4:
                    dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"  Found RV '{rvWord}' in {BBB} {c}:{v}")
                rvIndexes.append( rvIx )

        if len(rvIndexes) == 1: # Only one RV word starts with those same letters
            rvWord = rvWordList[rvIndexes[0]]
            if '¦' not in rvWord:
                assert '¦' in lvWordList[lvIx], f"{lvIx=} {lvWordList[lvIx]=} from {lvWordList=}"
                lvWord,lvWordNumber,lvWordRow = getLVWordRow( lvWordList[lvIx], 'NT' if NT else 'OT' )
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 3:
                    dPrint( 'Info', DEBUGGING_THIS_MODULE, f"matchWordsFirstParts() is adding a number to RV '{rvWord}' from '{lvWord}' at {BBB} {c}:{v} {rvIx=}")
                result = addNumberToRVWord( BBB, c,v, rvWord, lvWordNumber )
                if result:
                    numAdded += 1
                    if NT and 'N' in lvWordRow[state.wordTableHeaderList['NT' if NT else 'OT'].index('GlossCaps')]:
                        numNS += 1
                else:
                    logging.warning( f"Got addNumberToRVWord( {BBB} {c}:{v} '{rvWord}' {lvWordNumber} ) result = {result}" )
                    # why_did_we_fail

    return numAdded,numNS
# end of check_OET-RV_vocab_use.matchWordsFirstParts


def matchWordsManually( BBB:str, c:int,v:int, rvVerseWordList:List[str], lvVerseWordList:List[str] ) -> Tuple[int,int]:
    """
    """
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag:
        fnPrint( DEBUGGING_THIS_MODULE, f"matchWordsManually( {BBB} {c}:{v} {rvVerseWordList}, {lvVerseWordList} )" )
    assert rvVerseWordList and lvVerseWordList
    # if BBB=='JAM' and 'Jacob' in rvVerseWordList: print( lvVerseWordList ); assert False, "We want to stop here"

    # Firstly make matching lists of LV and RV words without the word numbers
    simpleLVWordList = []
    for lvWordStr in lvVerseWordList:
        try: lvWord, lvNumber = lvWordStr.split( '¦' )
        except ValueError:
            if lvWordStr != 'to':
                logging.critical( f"matchWordsManually failed on {lvWordStr=} from {BBB} {c}:{v} {lvVerseWordList=}" )
            lvWord = lvWordStr # One or two little mess-ups
        simpleLVWordList.append( lvWord )
    simpleRVWordList = []
    for rvWordStr in rvVerseWordList:
        try: rvWord, rvNumber = rvWordStr.split( '¦' )
        except ValueError: # Lots of RV words don't have numbers yet
            rvWord = rvWordStr
        simpleRVWordList.append( rvWord )

    numAdded = numNS = 0
    result1,result1NS = doGroup1( BBB, c, v, rvVerseWordList, lvVerseWordList, simpleLVWordList )
    numAdded += result1
    numNS += result1NS
    result2,result2NS = doGroup2( BBB, c, v, rvVerseWordList, lvVerseWordList, simpleRVWordList, simpleLVWordList )
    numAdded += result2
    numNS += result2NS

    return numAdded,numNS
# end of check_OET-RV_vocab_use.matchWordsManually


def doGroup1( BBB:str, c:int, v:int, rvVerseWordList:List[str], lvVerseWordList:List[str], simpleLVWordList:List[str] ) -> Tuple[int,int]:
    """
    This list is 1 RV from 1 or many LV
    Match things like RV 'your' with LV 'of you'
    """
    # if BBB=='KI2' and c==15 and v==28:
    #     print( f"doGroup1( {BBB} {c}:{v} {rvVerseWordList=} {lvVerseWordList=} {simpleLVWordList=} )")
    #     assert False, "We want to stop here"
    NT = bos_books_codes_py.is_new_testament_nr( BBB )

    numAdded = numNS = 0
    for rvWord, lvWordStr in RV_SINGLE_WORDS_FROM_LV_WORD_STRINGS:
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 4:
            dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"{rvWord=} {lvWordStr=}" )
        lvWords = lvWordStr.split( ' ' )
        assert len(lvWords) <= 3, lvWords # if more, we need to add searching code down below

        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 4:
            dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"  Looking for RV '{rvWord}'" )
        rvIndexes = []
        for rvIx,thisRvWord in enumerate( rvVerseWordList ):
            if thisRvWord == rvWord:
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 4:
                    dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"  matchWordsManually group1 found RV '{rvWord}' in {BBB} {c}:{v}")
                rvIndexes.append( rvIx )

        if len(rvIndexes) == 1: # Only one RV word matches
            rvWord = rvVerseWordList[rvIndexes[0]]
            if '¦' not in rvWord:
                # Now see if we have the LV word(s)
                for lvIx, thisLvWord in enumerate( simpleLVWordList ):
                    matchedLvWordCount = 0
                    if thisLvWord == lvWords[0]: # matched one word
                        matchedLvWordCount += 1
                        if matchedLvWordCount == len(lvWords): break
                        if lvIx < len(simpleLVWordList)-1:
                            if simpleLVWordList[lvIx+1] == lvWords[1]:
                                matchedLvWordCount += 1
                                if matchedLvWordCount == len(lvWords): break
                                if lvIx < len(simpleLVWordList)-2:
                                    if simpleLVWordList[lvIx+2] == lvWords[2]:
                                        matchedLvWordCount += 1
                                        if matchedLvWordCount == len(lvWords): break
                else: # no match (no break from above/inner loop)
                    continue # in the outer loop
                assert matchedLvWordCount == len(lvWords)
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 3:
                    dPrint( 'Info', DEBUGGING_THIS_MODULE, f"matchWordsManually group1 {BBB} {c}:{v} matched {rvWord=} {lvWords=}" )
                assert '¦' in lvVerseWordList[lvIx], f"{lvIx=} {lvVerseWordList[lvIx]=} from {lvVerseWordList=}"
                lvWord,lvWordNumber,lvWordRow = getLVWordRow( lvVerseWordList[lvIx], 'NT' if NT else 'OT' )
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 3:
                    dPrint( 'Info', DEBUGGING_THIS_MODULE, f"matchWordsManually group1 is adding a number to RV '{rvWord}' from '{lvWord}' at {BBB} {c}:{v} {lvIx=}")
                result = addNumberToRVWord( BBB, c,v, rvWord, lvWordNumber )
                if result:
                    numAdded += 1
                    if NT and 'N' in lvWordRow[state.wordTableHeaderList['NT' if NT else 'OT'].index('GlossCaps')]:
                        numNS += 1
                else:
                    logging.warning( f"Got addNumberToRVWord( {BBB} {c}:{v} '{rvWord}' {lvWordNumber} ) result = {result}" )
                    # why_did_we_fail
    return numAdded,numNS
# end of check_OET-RV_vocab_use.doGroup1


def doGroup2( BBB:str, c:int, v:int, rvVerseWordList:List[str], lvVerseWordList:List[str], simpleRVWordList:List[str], simpleLVWordList:List[str] ) -> Tuple[int,int]:
    """
    This list is one LV word to many RV words
    """
    numAdded = numNS = 0
    for lvWord, rvWordStr in LV_SINGLE_WORDS_TO_RV_WORD_STRINGS:
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 4:
            dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"{lvWord=} {rvWordStr=}" )
        rvWords = rvWordStr.split( ' ' )
        assert len(rvWords) <= 4, rvWords # if more, we need to add searching code down below

        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 4:
            dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"  Looking for LV '{lvWord}'" )
        lvIndexes = []
        for lvIx,thisLvWord in enumerate( simpleLVWordList ):
            if thisLvWord == lvWord:
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 4:
                    dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"  matchWordsManually group2 found LV '{lvWord}' in {BBB} {c}:{v}")
                lvIndexes.append( lvIx )

        if len(lvIndexes) == 1: # Only one LV word matches
            lvWordStr = lvVerseWordList[lvIndexes[0]]
            assert '¦' in lvWordStr
            lvWord, lvWordNumber = lvWordStr.split( '¦' )
            lvWordNumber = int( lvWordNumber )
            # print( f"    here with {lvWordStr} -> '{lvWord}' and {lvWordNumber=}")

            # Now see if we have the RV word(s)
            for rvIx, thisRvWord in enumerate( simpleRVWordList ):
                matchedRvWordCount = 0
                if thisRvWord == rvWords[0]: # matched one word
                    matchedRvWordCount += 1
                    # print( f"      Matched 1/{len(rvWords)} @ {rvIx} with '{thisRvWord}' ({rvWordList[rvIx]})")
                    if matchedRvWordCount == len(rvWords): break # matched one word
                    if rvIx < len(simpleRVWordList)-1:
                        if simpleRVWordList[rvIx+1] == rvWords[1]:
                            matchedRvWordCount += 1
                            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 4:
                                dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"        Matched 2/{len(rvWords)} @ {rvIx+1} with '{rvVerseWordList[rvIx+1]}' from '{rvWordStr}'")
                            if matchedRvWordCount == len(rvWords): break # matched two words
                            if rvIx < len(simpleRVWordList)-2:
                                if simpleRVWordList[rvIx+2] == rvWords[2]:
                                    matchedRvWordCount += 1
                                    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 3:
                                        dPrint( 'Info', DEBUGGING_THIS_MODULE, f"          Matched 3/{len(rvWords)} @ {rvIx+2} with '{rvVerseWordList[rvIx+2]}' from '{rvWordStr}'")
                                    if matchedRvWordCount == len(rvWords): break # matched three words
                                    if rvIx < len(simpleRVWordList)-3:
                                        if simpleRVWordList[rvIx+3] == rvWords[3]:
                                            matchedRvWordCount += 1
                                            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 3:
                                                dPrint( 'Info', DEBUGGING_THIS_MODULE, f"          Matched 4/{len(rvWords)} @ {rvIx+3} with '{rvVerseWordList[rvIx+3]}' from '{rvWordStr}'")
                                            if matchedRvWordCount == len(rvWords): break # matched four words
            else: # no match (no break from above/inner loop)
                continue # in the outer loop
            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 3:
                dPrint( 'Info', DEBUGGING_THIS_MODULE, f"    matchWordsManually group2 {BBB} {c}:{v} matched {lvWord=} {rvWords=}" )
            # lvWord,lvWordNumber,lvWordRow = getLVWordRow( lvWordList[lvIx] )
            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 3:
                dPrint( 'Info', DEBUGGING_THIS_MODULE, f"matchWordsManually group2 is adding a number to RV {rvWords} from '{lvWord}' at {BBB} {c}:{v} {rvIx=}")
            for rvWord in rvWords:
                result = addNumberToRVWord( BBB, c,v, rvWord, lvWordNumber )
                if result:
                    numAdded += 1
                else:
                    logging.warning( f"Got addNumberToRVWord( {BBB} {c}:{v} '{rvWord}' {lvWordNumber} ) result = {result}" )
                # why_did_we_fail
    return numAdded,numNS
# end of check_OET-RV_vocab_use.doGroup1


def getLVWordRow( wordWithNumber:str, testament:str ) -> Tuple[str,int,List[str]]:
    """
    """
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag:
        fnPrint( DEBUGGING_THIS_MODULE, f"getLVWordRow( {wordWithNumber}, {testament} )" )
    assert '¦' in wordWithNumber
    assert testament in ('OT','NT')

    try: word,wordNumber = wordWithNumber.split( '¦' ) # Gives a ValueError if the wordNumber separator character is missing or if there's multiple
    except ValueError:
        raise WordNumberError( f"Failed to split-off word number from {testament} {wordWithNumber=}" )
    # assert word.isalpha(), f"Non-alpha '{word}'" # not true, e.g., from 'Yaʸsous/(Yəhōshūˊa)¦21754'
    try: wordNumber = int( wordNumber )
    except ValueError:
        logging.critical( f"getLVWordRow() got non-number '{wordNumber}' from '{wordWithNumber}'" )
        wordNumber = getPositiveLeadingInt( wordNumber )
    assert wordNumber < len( state.wordTable[testament] )
    wordRow = state.wordTable[testament][wordNumber]
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 4:
        dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"'{word}' {wordRow}" )
    return word,wordNumber,wordRow
# end of check_OET-RV_vocab_use.getLVWordRow


ndStartMarker, ndEndMarker = '\\nd ', '\\nd*'
def addNumberToRVWord( BBB:str, c:int,v:int, word:str, wordNumber:int ) -> bool | None:
    """
    Go through the RV USFM for BBBB and find the lines for c:v (which comes from Original/OET-LV verse numbering)

    Then try to find the word in the line.

    If there's only one word that it can be,
        then append the word number
        and also surround it with a nomina sacra span if necessary
    """
    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag:
        fnPrint( DEBUGGING_THIS_MODULE, f"addNumberToRVWord( {BBB} {c}:{v} '{word}' {wordNumber} )" )
    assert isinstance( wordNumber, int )
    assert '¦' not in word
    # if BBB=='MAT' and v==1: print( word )

    NT = bos_books_codes_py.is_new_testament_nr( BBB )
    havePsalmTitles = bos_books_codes_py.has_psalm_title( BBB, str(c) )
    desiredV = (v-1) if havePsalmTitles and v>1 else v

    if NT:
        if wordNumber in (119_194,142_216,149_264,149_303,149_665,149_715,149_739,149_829,149_847,150_387):
            return None # TODO: 1Cor 14:33, Heb 1:6, 1 Pet 2:19,21, 3:15,16,18,21, 4:1 (nd gets put inside add field).................................................................................
    else:
        if wordNumber in (252_390,): return None # TODO: PSA 54:1 (v1 gets put into d field).................................................................................

    C = V = None
    foundChapter = foundVerse = False
    for n,line in enumerate( state.rvESFMLines[:] ): # iterate through a copy
        try: marker, rest = line.split( ' ', 1 )
        except ValueError: marker, rest = line, '' # Only a marker
        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 4:
            dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"addNumberToRVWord A searching {BBB} {C}:{V} {marker}='{rest}'" )
        if marker in ('\\s1','\\s2','\\s3','\\r','\\rem') or marker.startswith( '\\zalt_' ) or not rest:
            continue # Skip these fields (so we don't add word numbers to headings, etc.)
        if marker == '\\c':
            C = int(rest)
            if C > c: return False # Gone too far
            if C == c: foundChapter = True
        elif foundChapter and marker == '\\v':
            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 4:
                dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"addNumberToRVWord B searching {BBB} {C}:{V} {marker}='{rest}'")
            Vstr, rest = rest.split( ' ', 1 )
            try: V = int(Vstr)
            except ValueError: # might be a range like 21-22
                V = int(Vstr.split('-',1)[0])
            foundVerse = C==c and V==desiredV
        elif foundChapter and marker == '\\d':
            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 4:
                dPrint( 'Verbose', DEBUGGING_THIS_MODULE, f"addNumberToRVWord D searching {BBB} {C}:{V} {marker}='{rest}'")
            assert havePsalmTitles or BBB=='HAB', f"addNumberToRVWord( {BBB} {c}:{v} {word=} {havePsalmTitles=} {marker=} {rest=}"
            foundVerse = C==c and desiredV==1
        if foundVerse:
            allWordMatches = [match for match in re.finditer( f'\\b{word}\\b', line )] # Matches of the word standing alone
            if len(allWordMatches) == 1:
                match = allWordMatches[0]
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 3:
                    dPrint( 'Info', DEBUGGING_THIS_MODULE, type(allWordMatches), type(match), match )
                assert match.group(0) == word
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 3:
                    dPrint( 'Info', DEBUGGING_THIS_MODULE, f"  Found {word=} {line=}" )
                wordRow = state.wordTable['NT' if NT else 'OT'][wordNumber]
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 3:
                    dPrint( 'Info', DEBUGGING_THIS_MODULE, f"  Found {word=} {line=} {wordRow=}" )
                # TODO: Why do we often get the wrong row (in the NT at least)
                # if BBB=='ROM' and not word[0].isupper(): # No, this fails too often
                #     assert word in str(wordRow), f"{BBB} {c}:{v} Can't find {word=} ({wordNumber=}) in {wordRow=}"
                addNominaSacra = False
                if NT and 'N' in wordRow[state.wordTableHeaderList['NT'].index('GlossCaps')]: # Check that the RV doesn't already have it marked (with /nd)
                                      #   (This can happen after word numbers are deleted.)
                    # print( f"{word=} {wordNumber=} index={state.wordTableHeaderList['NT'].index('GlossCaps')} {wordRow[state.wordTableHeaderList['NT'].index('GlossCaps')]=} {wordRow=}" )
                    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 3:
                        dPrint( 'Info', DEBUGGING_THIS_MODULE, f"  Have NS on {word=} {line[match.start()-6:match.start()]=} {line[match.end():match.end()+6]=} {line=}" )
                    if (match.end()==len(line) or not line[match.end()]=='¦') \
                    and not line[match.end():match.end()+4] == '\\nd*' \
                    and not line[match.end():match.end()+5] == '\\+nd*':
                        addNominaSacra = True
                        if word in ('Messiah','Yeshua','God'):
                            if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 3:
                                dPrint( 'Info', DEBUGGING_THIS_MODULE, f"  Adding NS on {word=} {line[match.start()-6:match.start()]=} {line[match.end():match.end()+6]=} {line=}" )
                        else:
                            logging.critical( f"Why did we want to add NS to {BBB} {c}:{v} {word=}?\n{wordNumber=} {wordRow=}" )
                            continue

                try:
                    if line[match.end()] == '¦': # next character after word
                        logging.warning( f"Tried to append second number to {BBB} {C}:{V} {marker} '{line[match.start():match.end()]}' -> '{word}¦{wordNumber}'" )
                        # already_numbered_error
                        return False
                    elif line[match.end()] == "'": # next character after abbreviated word(s) like "they're"
                        logger = logging.critical if DEBUGGING_THIS_MODULE else logging.error
                        logger( f"Tried to append number inside abbreviated word(s) {BBB} {C}:{V} {marker} '{line[match.start():match.end()]}' (from '{line[match.start():match.end()+5]}') -> '{word}¦{wordNumber}'" )
                        # abbreviated_word_error
                        return False
                    elif addNominaSacra and line[match.end():].startswith( ' \\add*'): # we're inside a \\add field
                        logger = logging.critical if DEBUGGING_THIS_MODULE else logging.error
                        logger( f"Tried to append nomina sacra inside added word(s) {BBB} {C}:{V} {marker} '{line[match.start():match.end()]}' (from '{line[match.start():match.end()+5]}') -> '{word}¦{wordNumber}'" )
                        # nd_inside_add_error
                        return False
                    else: # seems all ok
                        state.rvESFMLines[n] = f'''{line[:match.start()]}{ndStartMarker if addNominaSacra else ''}{word}¦{wordNumber}{ndEndMarker if addNominaSacra else ''}{line[match.end():]}'''
                        # print( f"{word=} {line=}" )
                        if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 3:
                            dPrint( 'Info', DEBUGGING_THIS_MODULE, f"  addNumberToRVWord() added ¦{wordNumber}{' and nomina sacra' if addNominaSacra else ''} to '{word}' in OET-RV {BBB} {c}:{v}" )
                        return True
                except IndexError: # if the word is at the END OF THE LINE
                    assert line.endswith( word )
                    state.rvESFMLines[n] = f'''{line[:-len(word)]}{ndStartMarker if addNominaSacra else ''}{word}¦{wordNumber}{ndEndMarker if addNominaSacra else ''}'''
                    if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 3:
                        dPrint( 'Info', DEBUGGING_THIS_MODULE, f"  addNumberToRVWord() added ¦{wordNumber}{' and nomina sacra' if addNominaSacra else ''} to final '{word}' in OET-RV {BBB} {c}:{v}" )
                    return True
            else:
                if (DEBUGGING_THIS_MODULE) or BibleOrgSysGlobals.debugFlag or BibleOrgSysGlobals.verbosityLevel >= 3:
                    dPrint( 'Info', DEBUGGING_THIS_MODULE, f"  addNumberToRVWord {BBB} {c}:{v} '{word}' found {len(allWordMatches)=}" )
# end of check_OET-RV_vocab_use.addNumberToRVWord


if __name__ == '__main__':
    multiprocessing.set_start_method('fork') # The default was changed on POSIX systems from 'fork' to 'forkserver' in Python3.14
    multiprocessing.freeze_support() # Multiprocessing support for frozen Windows executables

    # Configure basic Bible Organisational System (BOS) set-up
    parser = BibleOrgSysGlobals.setup( PROGRAM_NAME, PROGRAM_VERSION )
    parser.add_argument("-f", "--fast", action="store_true", dest="fastMode", default=False, help="only work on unfinished books")
    BibleOrgSysGlobals.addStandardOptionsAndProcess( parser, exportAvailable=False )

    main()

    BibleOrgSysGlobals.closedown( PROGRAM_NAME, PROGRAM_VERSION )
# end of check_OET-RV_vocab_use.py
