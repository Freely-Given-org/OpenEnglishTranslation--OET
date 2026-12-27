# OET makefile
#
# Last updated: 2026-11-30
#
# CHANGELOG:
#   2026-11-30 Track the Macula inputs the scripts actually read (Hebrew nodes, Greek SBLGNT), the current CNTR lemma table,
#              and the OT gloss-fallback helper and Macula table read by the OT ESFM extractor.
#              Group multi-file outputs (&:) so each producer runs once, including with make -j.
#   2026-11-20 Regenerate the OET-RV book titles table when RV books change.
#   2026-11-06 Build incremental SILE print/screen PDF downloads after RV/LV producers.
#   2026-11-05 Write manual release versions and stable content fingerprints per LV resource.
#   2026-11-01 Default to ALL and remove LV_LAO, clean_RV, and check shortcuts.
#   2026-11-01 Rebuild MCP independently from its ESFM, word-table and code inputs.
#   2026-11-01 Remove the BOTH alias; ALL depends directly on LV and RV.
#   2026-10-31 Preserve unchanged ESFM files and track extraction completion separately.
#   2026-10-29 Add reproducible draft DC lexical-gloss ESFM build and checks.
#   2026-10-23 Correct HTML book dependencies and track converter completion.
#   2026-10-22 Rebuild mapped exports/HTML when helpers or BOS profiles change.
#	2025-12-08 Copy OET LV OT & NT word tables into BSB and MSB folders
#	2026-02-20 Produce OET-RV sections and automated TTS files for radio production
#	2026-03-06 Separated derivedFiles folder out with some now in furtherDerivedFiles
#   2026-07-13 Removed absolute filepaths (for word-table copies) to work on laptop
#   2026-09-22 Added VPL export and rebuild of OET MCP database (both after vref export)
#   2026-10-11 connect_OET-RV_words_via_OET-LV.py moved into its own folder
#   2026-10-30 Refresh the shared LV names table after DC generation, including parallel builds.
#

# Release versions are bumped deliberately here, independently for each group.
# A content/tool/source change updates version.json but never increments these.
LV_OT_VERSION := v0.2.0
LV_NT_VERSION := v0.2.0
LV_DC_VERSION := v0.2.0
LV_NAMES_VERSION := v0.2.0

.DEFAULT_GOAL := ALL

BOS_mapping_data := $(wildcard ../../BibleOrgSys/BibleOrgSys/DataFiles/VersificationMappings/*.json)

#=== Folder and file declarations =======================

# Source of truth for which books have been translated (these are not cleaned)
RV_ESFM_SOURCE := $(wildcard ../translatedTexts/ReadersVersion/OET-RV_???.ESFM)
BOOKS := $(patsubst ../translatedTexts/ReadersVersion/OET-RV_%.ESFM,%,$(RV_ESFM_SOURCE))

# Standard book codes for Literal Version
ESFM_OT_BOOKS := GEN EXO LEV NUM DEU JOS JDG RUT SA1 SA2 KI1 KI2 CH1 CH2 EZR NEH EST JOB PSA PRO ECC SNG ISA JER LAM EZE DAN HOS JOL AMO OBA JNA MIC NAH HAB ZEP HAG ZEC MAL
ESFM_NT_BOOKS := MAT MRK LUK JHN ACT ROM CO1 CO2 GAL EPH PHP COL TH1 TH2 TI1 TI2 TIT PHM HEB JAM PE1 PE2 JN1 JN2 JN3 JDE REV
ESFM_LV_BOOKS := $(ESFM_OT_BOOKS) $(ESFM_NT_BOOKS)

# HTML converters only generate OT/NT books, not front matter or extra books.
HTML_BOOKS := $(filter $(ESFM_LV_BOOKS),$(BOOKS))

# USFM book codes mapping (generated from bos_books_codes_py)
USFM_OT_BOOKS := Gen Exo Lev Num Deu Jos Jdg Rut 1Sa 2Sa 1Ki 2Ki 1Ch 2Ch Ezr Neh Est Job Psa Pro Ecc Sng Isa Jer Lam Ezk Dan Hos Jol Amo Oba Jon Mic Nah Hab Zep Hag Zec Mal
USFM_NT_BOOKS := Mat Mar Luk Jhn Act Rom 1Co 2Co Gal Eph Php Col 1Th 2Th 1Ti 2Ti Tit Phn Heb Jas 1Pe 2Pe 1Jn 2Jn 3Jn Jud Rev
USFM_LV_BOOKS := $(USFM_OT_BOOKS) $(USFM_NT_BOOKS)
USFM_RV_BOOKS := Act Amo Bar 1Ch 2Ch 1Co 2Co Col Dag Dan Deu Ecc Eph Es1 Es2 Esg Est Exo Ezk Ezr Frt Gal Gen Hab Hag Heb Hos Int Isa Jas Jud Jdg Jdt Jer Jhn 1Jn 2Jn 3Jn Jon Job Jol Jos 1Ki 2Ki Lam Lev Lul 1Ma 2Ma 3Ma 4Ma Mal Man Mat Mic Mar Nah Neh Num Oba 1Pe 2Pe Phm Php Pro Ps2 Psa Rev Rom Rut 1Sa 2Sa Sir Sng 1Th 2Th 1Ti 2Ti Tit Tob Wis Zec Zep

derived_audio_sections := ../exportedFiles/OET-RV_sectionReadings/MRK/MRK_S2.ogg
derived_VREFs := ../exportedFiles/OET-RV.vref.txt ../exportedFiles/OET-LV.vref.txt
MCP_DIR ?= ../../open-english-translation-mcp-server
MCP_database := $(MCP_DIR)/src/oet_mcp_server/data/oet_corpus.db
MCP_builder := $(MCP_DIR)/scripts/build_db.py
MCP_code := $(MCP_builder) $(MCP_DIR)/src/oet_mcp_server/lexical.py
MCP_word_tables := ../translatedTexts/ReadersVersion/OET-LV_OT_word_table.tsv \
                   ../translatedTexts/ReadersVersion/OET-LV_NT_word_table.tsv \
                   ../translatedTexts/ReadersVersion/OET-LV_OT_lemma_table.tsv
derived_USFM := $(patsubst %,../exportedFiles/cleanedUSFM/ReadersVersion/OET-RV_%.USFM,$(USFM_RV_BOOKS)) \
                $(patsubst %,../exportedFiles/cleanedUSFM/LiteralVersion/OET-LV_%.USFM,$(USFM_LV_BOOKS))

sideBySide_HTML := $(patsubst %,../exportedFiles/simpleHTML/SideBySide/%.html,$(HTML_BOOKS))
LV_OT_HTML := $(patsubst %,../exportedFiles/simpleHTML/LiteralVersion/%.html,$(ESFM_OT_BOOKS))
LV_NT_HTML := $(patsubst %,../exportedFiles/simpleHTML/LiteralVersion/%.html,$(ESFM_NT_BOOKS))
RV_HTML := $(patsubst %,../exportedFiles/simpleHTML/ReadersVersion/%.html,$(HTML_BOOKS))

RV_ESFM := $(RV_ESFM_SOURCE)
RV_titles_table := ../translatedTexts/ReadersVersion/OET-RV_book_titles.md
final_LV_OT_ESFM := $(patsubst %,../derivedTexts/auto_edited_OT_ESFM/OET-LV_%.ESFM,$(ESFM_OT_BOOKS))
final_LV_NT_ESFM := $(patsubst %,../derivedTexts/auto_edited_VLT_ESFM/OET-LV_%.ESFM,$(ESFM_NT_BOOKS))
final_LV_NT_word_table := ../derivedTexts/auto_edited_VLT_ESFM/OET-LV_NT_word_table.tsv
# Existing DC drafts participate in RV linking; older checkouts can omit them.
connector_DC_inputs := $(wildcard ../derivedTexts/auto_edited_DC_ESFM/OET-LV_*.ESFM ../derivedTexts/auto_edited_DC_ESFM/OET-LV_DC_word_table.tsv)

LV_OT_version_file := ../derivedTexts/auto_edited_OT_ESFM/version.json
LV_NT_version_file := ../derivedTexts/auto_edited_VLT_ESFM/version.json
LV_DC_version_file := ../derivedTexts/auto_edited_DC_ESFM/version.json
LV_names_version_file := ../derivedTexts/version.json

LV_names_TSV_table := ../derivedTexts/OET-LV_names_table.tsv

LV_ESFM := $(final_LV_OT_ESFM) $(final_LV_NT_ESFM)
intermediate_LV_OT_ESFM := $(patsubst %,../intermediateTexts/modified_source_glossed_OSHB_ESFM/%_gloss.ESFM,$(ESFM_OT_BOOKS))
intermediate_LV_NT_ESFM := $(patsubst %,../intermediateTexts/modified_source_VLT_ESFM/%_gloss.ESFM,$(ESFM_NT_BOOKS))
final_RV_OT_word_tables = ../translatedTexts/ReadersVersion/OET-LV_OT_morpheme_table.tsv ../translatedTexts/ReadersVersion/OET-LV_OT_lemma_table.tsv
final_LV_OT_word_tables = ../derivedTexts/auto_edited_OT_ESFM/OET-LV_OT_word_table.tsv ../derivedTexts/auto_edited_OT_ESFM/OET-LV_OT_morpheme_table.tsv ../derivedTexts/auto_edited_OT_ESFM/OET-LV_OT_lemma_table.tsv
expanded_OT_TSV_tables := ../intermediateTexts/modified_source_glossed_OSHB_ESFM/OET-LV_OT_word_table.tsv ../intermediateTexts/modified_source_glossed_OSHB_ESFM/OET-LV_OT_morpheme_table.tsv ../intermediateTexts/modified_source_glossed_OSHB_ESFM/OET-LV_OT_lemma_table.tsv
initial_OT_TSV_tables := ../intermediateTexts/glossed_OSHB/all_glosses.words.tsv ../intermediateTexts/glossed_OSHB/all_glosses.morphemes.tsv ../intermediateTexts/glossed_OSHB/all_glosses.lemmas.tsv
expanded_NT_wordtable = ../intermediateTexts/modified_source_VLT_ESFM/OET-LV_NT_word_table.tsv
original_NT_wordtable = ../intermediateTexts/modified_source_VLT_ESFM/OET-LV_NT_word_table.10columns.tsv

CNTR_lemma_table = ../../CNTR-GNT/sourceExports/lemma_202602090922.csv
CNTR_book_table = ../../CNTR-GNT/sourceExports/book.csv
CNTR_collation_table = ../../CNTR-GNT/sourceExports/collation.csv
CNTR_word_table = ../../CNTR-GNT/sourceExports/word.csv
WLC_OT_TSV_table := ../intermediateTexts/glossed_OSHB/our_WLC_glosses.morphemes.tsv
Clear_Bible_MaculaHebrew_OT_TSV := ../intermediateTexts/Clear.Bible_derived_Macula_data/Clear.Bible_MaculaHebrew.OT.morphemes.abbrev.tsv ../intermediateTexts/Clear.Bible_derived_Macula_data/Clear.Bible_MaculaHebrew.OT.lemmas.tsv
Clear_Bible_NT_lowfat_TSV := ../intermediateTexts/Clear.Bible_derived_Macula_data/Clear.Bible_MaculaGreek_LowFatTrees.NT.words.abbrev.tsv
Clear_Bible_OT_nodes_XML := $(wildcard /mnt/SSDs/Programming/ExternalPrograms/macula-hebrew/WLC/nodes/*.xml)
Clear_Bible_NT_lowfat_XML := $(wildcard /mnt/SSDs/Programming/ExternalPrograms/macula-greek/SBLGNT/lowfat/*.xml)
WLC_XML := $(wildcard /mnt/SSDs/Programming/ExternalPrograms/OS-morphhb/wlc/*.xml)
BibleTags_TSV = ../sourceTexts/BibleTagsOriginals/BibTags.OT.words.tsv ../sourceTexts/BibleTagsOriginals/BibTags.NT.words.tsv
BibleTags_OT_TSV_table = ../sourceTexts/BibleTagsOriginals/BibTags.OT.words.tsv
BibleTags_NT_TSV_table = ../sourceTexts/BibleTagsOriginals/BibTags.NT.words.tsv
BibleTags_OT_USFM := $(wildcard /mnt/SSDs/Programming/ExternalPrograms/bibletags-usfm/usfm/uhb/*.usfm)
BibleTags_NT_USFM := $(wildcard /mnt/SSDs/Programming/ExternalPrograms/bibletags-usfm/usfm/ugnt/*.usfm)
short_OSHB_TSV := ../sourceTexts/rawOSHB/OSHB.parsedOriginal.flat.morphemes.tsv

#=== Script declarations =======================

# python3_13 := python3.13
# python3_14 := python3.14
# python3_15 := ~/Downloads/Python-3.15.0a1/python
# Python := $(python3_14)
UVrun := uv run

# Reconnect when the matching code or any of its editable tables changes.
CONNECTOR_PY := $(wildcard connect_OET-RV_words_via_OET-LV/*.py)


# For Rust, define the paths (to ensure that we have the latest release file)
SBE_RUST_DIR := ../../ScriptedBibleEditor/Rust/scripted_bible_editor
SBE_RUST_BIN := $(SBE_RUST_DIR)/target/release/scripted_bible_editor

# The editor embeds the transliterator and its tables. Make must invoke Cargo
# when those inputs change, even if the editor's own sources are unchanged.
BTRANSLIT_RUST_DIR := ../../BibleTransliterations/Rust
BTRANSLIT_RUST_INPUTS := $(shell find $(BTRANSLIT_RUST_DIR)/src -type f) \
    $(wildcard $(BTRANSLIT_RUST_DIR)/*.rs $(BTRANSLIT_RUST_DIR)/*.py \
               $(BTRANSLIT_RUST_DIR)/Cargo.* $(BTRANSLIT_RUST_DIR)/../sourceTables/*.tsv)

# Rule to build the Rust binary if editor or transliteration inputs have changed
$(SBE_RUST_BIN): $(shell find $(SBE_RUST_DIR)/src -type f) $(wildcard $(SBE_RUST_DIR)/Cargo.*) $(BTRANSLIT_RUST_INPUTS)
	cd $(SBE_RUST_DIR) && cargo build --release

# Choose ONE of the following
# SBE := ../../ScriptedBibleEditor/Python/ScriptedBibleEditor.py
SBE := $(SBE_RUST_BIN)


# Choose ONE of the following
# BTranslit := ../../BibleTransliterations/Python/BibleTransliterations.py
BTranslit := $(BTRANSLIT_RUST_INPUTS)

HebrewTranslit := ../../BibleTransliterations/sourceTables/Hebrew.tsv
GreekTranslit := ../../BibleTransliterations/sourceTables/Greek.tsv

scripted_OT_updates := $(wildcard ScriptedOTUpdates/*)
scripted_NT_updates := $(wildcard ScriptedVLTUpdates/*)
scripted_DC_updates := $(wildcard ScriptedDCUpdates/*)

sideBySide_sentinel := ../exportedFiles/simpleHTML/SideBySide/.sentinel
RV_word_tables_sentinel := ../translatedTexts/ReadersVersion/.word_tables_sentinel

#=== Top-level/Main stuff =======================

.PHONY: ALL LV LV_OT LV_NT RV MCP PDF
ALL: LV RV $(sideBySide_HTML) $(derived_USFM) $(derived_VREFs) MCP PDF
LV: LV_OT LV_NT LV_DC $(LV_names_version_file)

LV_OT: $(LV_OT_HTML) $(LV_OT_version_file)
LV_NT: $(LV_NT_HTML) $(Clear_Bible_NT_lowfat_TSV) $(LV_NT_version_file)
RV: $(RV_HTML) $(RV_titles_table)

#=== Draft LV deuterocanonical books =======================
# Greek drafts reuse the NT transliterator; LAO uses Lightfoot Latin and explicit
# occurrence glosses. All 17 books share stable DC word numbers. This stage does
# not add unreviewed lexical glosses to the existing HTML/USFM/VREF exports.
# A cached, checksum-pinned build is offline; only missing source files download.
DC_PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,$(UVrun) python)
.PHONY: LV_DC LV_DC_files DC_sources check_DC
DC_sources: build_OET-LV_DC.py DC/source_manifest.json
	@$(DC_PYTHON) build_OET-LV_DC.py fetch

LV_DC: $(LV_DC_version_file)

LV_DC_files: DC_sources DC/LAO_latin_glosses.tsv $(SBE) $(scripted_DC_updates)
	@$(DC_PYTHON) build_OET-LV_DC.py build --editor "$(SBE)"

check_DC: LV_DC
	@$(DC_PYTHON) -m unittest discover -s tests -p 'test_dc_pipeline.py'
	@$(DC_PYTHON) build_OET-LV_DC.py check --editor "$(SBE)"

#=== Resource release/version files =======================
# Recheck metadata after its producers finish (also with make -j). The writer
# leaves identical JSON bytes and mtime untouched, and records no build dates.
VERSION_PYTHON ?= $(DC_PYTHON)
.PHONY: LV_versions force_LV_version
LV_versions: $(LV_OT_version_file) $(LV_NT_version_file) $(LV_DC_version_file) $(LV_names_version_file)
force_LV_version:

$(LV_OT_version_file): force_LV_version write_OET-LV_version.py oet_esfm_output.py $(final_LV_OT_ESFM) $(final_LV_OT_word_tables)
	@$(VERSION_PYTHON) write_OET-LV_version.py OT --resource-version "$(LV_OT_VERSION)" --editor "$(SBE)"

$(LV_NT_version_file): force_LV_version write_OET-LV_version.py oet_esfm_output.py $(final_LV_NT_ESFM) $(final_LV_NT_word_table)
	@$(VERSION_PYTHON) write_OET-LV_version.py NT --resource-version "$(LV_NT_VERSION)" --editor "$(SBE)"

$(LV_DC_version_file): force_LV_version write_OET-LV_version.py oet_esfm_output.py LV_DC_files
	@$(VERSION_PYTHON) write_OET-LV_version.py DC --resource-version "$(LV_DC_VERSION)" --editor "$(SBE)"

$(LV_names_version_file): force_LV_version write_OET-LV_version.py oet_esfm_output.py $(LV_names_TSV_table)
	@$(VERSION_PYTHON) write_OET-LV_version.py names --resource-version "$(LV_NAMES_VERSION)"

#=== LV stuff =======================

# LV_DC is phony: check current sources/transliterator first, then collect names.
# The generator preserves the output timestamp when all spellings are unchanged.
$(LV_names_TSV_table): LV_DC ScriptedOTUpdates/restoreNames.commandTable.tsv ScriptedVLTUpdates/OTNames.commandTable.tsv ScriptedVLTUpdates/NTNames.commandTable.tsv create_OET-LV_TSV_name_table.py
	@echo "\n\nCreate OET-LV TSV names table from OT/NT command tables and DC word table…\n"
	@$(UVrun) create_OET-LV_TSV_name_table.py

LV_HTML_sentinel := ../exportedFiles/simpleHTML/LiteralVersion/.html_sentinel

$(LV_HTML_sentinel): $(final_LV_OT_ESFM) $(final_LV_NT_ESFM) convert_OET-LV_to_simple_HTML.py oet_html_links.py oet_html_alignment.py oet_exports.py $(BOS_mapping_data) $(expanded_NT_wordtable)
	@echo "\n\nConvert OET LV ESFM files to simple HTML…\n"
	@$(UVrun) convert_OET-LV_to_simple_HTML.py
	@touch $@

$(LV_OT_HTML) $(LV_NT_HTML): $(LV_HTML_sentinel)

# $(final_LV_OT_USFM): $(intermediate_LV_OT_USFM) $(SBE) $(scripted_OT_updates) $(BTranslit) $(HebrewTranslit)
# 	@echo "\n\nRun ScriptedBibleEditor on OT USFM files…\n"
# 	@$(SBE) ScriptedOTUpdates -qe

# Had $(final_LV_OT_ESFM) here before
LV_OT_ESFM_sentinel := ../derivedTexts/auto_edited_OT_ESFM/.sentinel
$(LV_OT_ESFM_sentinel): $(intermediate_LV_OT_ESFM) $(SBE) $(scripted_OT_updates) $(BTranslit) $(HebrewTranslit)
	@echo "\n\nRun ScriptedBibleEditor on OT ESFM files…\n"
	@$(SBE) ScriptedOTUpdates -qe
	@touch $@

# Recheck book timestamps after the stage, including outputs created by its stamp.
# A missing book reruns the editor once, including under parallel make.
$(final_LV_OT_ESFM) &: $(LV_OT_ESFM_sentinel)
	@if test ! -f "$@"; then $(SBE) ScriptedOTUpdates -qe && touch $(LV_OT_ESFM_sentinel); fi

LV_OT_word_tables_sentinel := ../derivedTexts/auto_edited_OT_ESFM/.word_tables_sentinel
$(LV_OT_word_tables_sentinel): $(expanded_OT_TSV_tables)
	@echo "\n\nCopying OT word and morpheme tables from modified_source_glossed_OSHB_ESFM/ to auto_edited_OT_ESFM/…\n"
	@cp -a ../intermediateTexts/modified_source_glossed_OSHB_ESFM/OET-LV_OT_word_table.tsv ../derivedTexts/auto_edited_OT_ESFM/OET-LV_OT_word_table.tsv
	@cp -a ../intermediateTexts/modified_source_glossed_OSHB_ESFM/OET-LV_OT_morpheme_table.tsv ../derivedTexts/auto_edited_OT_ESFM/OET-LV_OT_morpheme_table.tsv
	@cp -a ../intermediateTexts/modified_source_glossed_OSHB_ESFM/OET-LV_OT_lemma_table.tsv ../derivedTexts/auto_edited_OT_ESFM/OET-LV_OT_lemma_table.tsv
	@touch $@

$(final_LV_OT_word_tables): $(LV_OT_word_tables_sentinel)

LV_NT_ESFM_sentinel := ../derivedTexts/auto_edited_VLT_ESFM/.sentinel
$(LV_NT_ESFM_sentinel): $(intermediate_LV_NT_ESFM) $(SBE) $(scripted_NT_updates) $(BTranslit) $(GreekTranslit) $(HebrewTranslit) $(expanded_NT_wordtable)
	@echo "\n\nRun ScriptedBibleEditor on NT ESFM files…\n"
	@$(SBE) ScriptedVLTUpdates -qe
	@touch $@

$(final_LV_NT_ESFM) $(final_LV_NT_word_table) &: $(LV_NT_ESFM_sentinel)
	@if test ! -f "$@"; then $(SBE) ScriptedVLTUpdates -qe && touch $(LV_NT_ESFM_sentinel); fi

../intermediateTexts/modified_source_glossed_OSHB_ESFM/OET-LV_OT_word_table.tsv: $(initial_OT_TSV_tables) $(Clear_Bible_MaculaHebrew_OT_TSV) $(scripted_OT_updates) add_tags_to_OT_word_table.py theographic.py $(BOS_mapping_data) hebrew_word_alignment.py word_sequence_alignment.py ot_gloss_fallbacks.py $(BTranslit) $(HebrewTranslit)
	@echo "\n\nAdd people/places/referent tags to OET OT word table…\n"
	@$(UVrun) add_tags_to_OT_word_table.py -e
	@echo "\n\nCopying and renaming OT morpheme and lemma tables from glossed_OSHB/ to modified_source_glossed_OSHB_ESFM/…\n"
	@cp -a ../intermediateTexts/glossed_OSHB/all_glosses.morphemes.tsv ../intermediateTexts/modified_source_glossed_OSHB_ESFM/OET-LV_OT_morpheme_table.tsv
	@cp -a ../intermediateTexts/glossed_OSHB/all_glosses.lemmas.tsv ../intermediateTexts/modified_source_glossed_OSHB_ESFM/OET-LV_OT_lemma_table.tsv

LV_OT_gloss_sentinel := ../intermediateTexts/.cache/OT-gloss-ESFM.stamp
$(LV_OT_gloss_sentinel): $(expanded_OT_TSV_tables) $(Clear_Bible_MaculaHebrew_OT_TSV) extract_glossed_OSHB_OT_to_ESFM.py ot_gloss_fallbacks.py oet_esfm_output.py
	@echo "\n\nExtract OT from TSV table to ESFM files…\n"
	@$(UVrun) extract_glossed_OSHB_OT_to_ESFM.py -e
	@mkdir -p $(dir $@)
	@touch $@

$(intermediate_LV_OT_ESFM) &: $(LV_OT_gloss_sentinel)
	@if test ! -f "$@"; then $(UVrun) extract_glossed_OSHB_OT_to_ESFM.py -e && touch $(LV_OT_gloss_sentinel); fi

$(initial_OT_TSV_tables) &: $(WLC_OT_TSV_table) $(Clear_Bible_MaculaHebrew_OT_TSV) apply_Clear_Macula_OT_glosses.py hebrew_gloss_order.py hebrew_word_alignment.py word_sequence_alignment.py ot_gloss_fallbacks.py
	@echo "\n\nApply glosses from Macula Hebrew to OT (and reorder)…\n"
	@$(UVrun) apply_Clear_Macula_OT_glosses.py
	# @echo "\n\nCopying and renaming OT word and morpheme tables from glossed_OSHB/ to modified_source_glossed_OSHB_ESFM/…\n"
	# @cp -a ../intermediateTexts/glossed_OSHB/all_glosses.words.tsv ../intermediateTexts/modified_source_glossed_OSHB_ESFM/OET-LV_OT_word_table.tsv
	# @cp -a ../intermediateTexts/glossed_OSHB/all_glosses.morphemes.tsv ../intermediateTexts/modified_source_glossed_OSHB_ESFM/OET-LV_OT_morpheme_table.tsv

$(WLC_OT_TSV_table): $(short_OSHB_TSV) prepare_OSHB_for_glossing.py ourWLCHebrewGlosses.txt
	@echo "\n\nExpand columns in OT TSV and add our custom glosses…\n"
	@$(UVrun) prepare_OSHB_for_glossing.py

$(Clear_Bible_MaculaHebrew_OT_TSV) &: $(Clear_Bible_OT_nodes_XML) $(WLC_OT_TSV_table) convert_ClearMaculaOT_to_our_TSV.py hebrew_word_alignment.py word_sequence_alignment.py ot_gloss_fallbacks.py
	@echo "\n\nConvert Macula Hebrew from XML files to TSV…\n"
	@$(UVrun) convert_ClearMaculaOT_to_our_TSV.py

$(Clear_Bible_NT_lowfat_TSV): $(Clear_Bible_NT_lowfat_XML) $(BibleTags_NT_TSV_table) convert_ClearMaculaNT_to_TSV.py greek_word_alignment.py word_sequence_alignment.py
	@echo "\n\nConvert Macula Greek from XML files to TSV…\n"
	@$(UVrun) convert_ClearMaculaNT_to_TSV.py

$(short_OSHB_TSV): $(WLC_XML) convert_OSHB_XML_to_TSV.py
	@echo "\n\nConvert OSHB XML files to TSV…\n"
	@$(UVrun) convert_OSHB_XML_to_TSV.py

$(BibleTags_TSV) &: $(BibleTags_OT_USFM) $(BibleTags_NT_USFM) convert_BibTags_USFM_to_TSV.py
	@echo "\n\nConvert BibleTags USFM files to TSV…\n"
	@$(UVrun) convert_BibTags_USFM_to_TSV.py

LV_NT_gloss_sentinel := ../intermediateTexts/.cache/NT-gloss-ESFM.stamp
$(LV_NT_gloss_sentinel): $(CNTR_book_table) $(CNTR_collation_table) $(CNTR_word_table) $(CNTR_lemma_table) extract_VLT_NT_to_ESFM.py oet_esfm_output.py
	@echo "\n\nExtract NT from TSV table to the various {BBB}_gloss.ESFM files…\n"
	@$(UVrun) extract_VLT_NT_to_ESFM.py -e
	@mkdir -p $(dir $@)
	@touch $@

$(intermediate_LV_NT_ESFM) $(original_NT_wordtable) &: $(LV_NT_gloss_sentinel)
	@if test ! -f "$@"; then $(UVrun) extract_VLT_NT_to_ESFM.py -e && touch $(LV_NT_gloss_sentinel); fi

$(expanded_NT_wordtable): $(original_NT_wordtable) $(Clear_Bible_NT_lowfat_TSV) $(scripted_NT_updates) add_tags_to_NT_word_table.py theographic.py $(BOS_mapping_data) greek_word_alignment.py word_sequence_alignment.py $(BTranslit) $(HebrewTranslit) $(GreekTranslit)
	@echo "\n\nAdd people/places/referent tags to OET NT word table…\n"
	@$(UVrun) add_tags_to_NT_word_table.py -e
	@echo "\n\nCopying final OET NT word table to OET-RV and BSB/MSB folders…\n"
	@cp -a $(expanded_NT_wordtable) ../translatedTexts/ReadersVersion/
	@cp -a $(expanded_NT_wordtable) ../../OpenBibleData/copiedBibles/English/Berean.Bible/BSB/
	@cp -a $(expanded_NT_wordtable) ../../OpenBibleData/copiedBibles/English/Berean.Bible/MSB/

#=== RV stuff =======================

$(RV_word_tables_sentinel): $(LV_OT_word_tables_sentinel) $(final_LV_OT_word_tables)
	@echo "\n\nCopying OT morpheme and lemma tables from auto_edited_OT_ESFM/ to ReadersVersion/…\n"
	@cp -a ../derivedTexts/auto_edited_OT_ESFM/OET-LV_OT_morpheme_table.tsv ../translatedTexts/ReadersVersion/OET-LV_OT_morpheme_table.tsv
	@cp -a ../derivedTexts/auto_edited_OT_ESFM/OET-LV_OT_lemma_table.tsv ../translatedTexts/ReadersVersion/OET-LV_OT_lemma_table.tsv
	@echo "\n\nCopying final OET OT word table to BSB & MSB folders…\n"
	@cp -a ../translatedTexts/ReadersVersion/OET-LV_OT_word_table.tsv ../../OpenBibleData/copiedBibles/English/Berean.Bible/BSB/
	@cp -a ../translatedTexts/ReadersVersion/OET-LV_OT_word_table.tsv ../../OpenBibleData/copiedBibles/English/Berean.Bible/MSB/
	@touch $@

$(final_RV_OT_word_tables): $(RV_word_tables_sentinel)

# Review table of all RV \mt, \h and \toc lines (the script keeps identical output untouched).
$(RV_titles_table): $(RV_ESFM) create_OET-RV_book_titles_table.py
	@echo "\n\nCreate OET-RV book titles table…\n"
	@$(UVrun) create_OET-RV_book_titles_table.py
	@touch $@

RV_sentinel := ../translatedTexts/ReadersVersion/.connected_sentinel
RV_HTML_sentinel := ../exportedFiles/simpleHTML/ReadersVersion/.html_sentinel

$(RV_sentinel): $(LV_ESFM) $(connector_DC_inputs) $(RV_ESFM) $(CONNECTOR_PY) $(BOS_mapping_data) $(expanded_NT_wordtable) $(final_RV_OT_word_tables) $(BTranslit) $(GreekTranslit)
	@echo "\n\nConnect OET-RV words to OET-LV word numbers (in full mode)…\n"
	@$(UVrun) connect_OET-RV_words_via_OET-LV/connect_OET-RV_words_via_OET-LV.py
	@touch $@

$(RV_HTML_sentinel): $(RV_sentinel) convert_OET-RV_to_simple_HTML.py oet_html_links.py oet_html_alignment.py oet_exports.py $(BOS_mapping_data) $(expanded_NT_wordtable) $(final_RV_OT_word_tables) $(BTranslit) $(GreekTranslit)
	@echo "\n\nConvert OET RV ESFM files to simple HTML…\n"
	@$(UVrun) convert_OET-RV_to_simple_HTML.py
	@touch $@

$(RV_HTML): $(RV_HTML_sentinel)

#=== SILE PDF downloads =======================
# TOML selects parallel OET and RV-only, B5/A4/Letter print and B5 screen.
# The phony entry checks content fingerprints, not just mtimes. Unchanged PDFs
# are left alone; deleted PDFs, changed artwork/config/code, and new books are
# detected too. Wait for the connector AND all LV releases, including with -j.
# TOML puts PDFs in OpenBibleData/htmlPages/OET/Downloads/ and a small link catalogue
# in the OET website's src/data/. No large PDFs are copied into OpenEnglishTranslation.Bible.
TYPESETTER_DIR ?= ../../BibleTypesetter
PDF_PYTHON ?= python3
PDF_CONFIG ?= $(TYPESETTER_DIR)/SILE/settings.toml
PDF_ARGS ?=
PDF: $(RV_sentinel) $(LV_OT_version_file) $(LV_NT_version_file) $(LV_DC_version_file)
	@echo "\n\nMake any necessary OET typeset PDFs…\n"
	@$(PDF_PYTHON) "$(TYPESETTER_DIR)/SILE/build_pdfs.py" --config "$(PDF_CONFIG)" $(PDF_ARGS)

#=== Side-by-side stuff =======================

# Track converter completion as well as edits to individual generated HTML files.
$(sideBySide_sentinel): $(LV_HTML_sentinel) $(RV_HTML_sentinel) $(LV_OT_HTML) $(LV_NT_HTML) $(RV_HTML) pack_HTML_side-by-side.py oet_html_links.py oet_html_alignment.py oet_exports.py $(BOS_mapping_data)
	@echo "\n\nPack LV and RV HTML files side-by-side…\n"
	@$(UVrun) pack_HTML_side-by-side.py
	@touch $@

$(sideBySide_HTML): $(sideBySide_sentinel)

#=== Format conversions =======================

USFM_sentinel := ../exportedFiles/cleanedUSFM/.sentinel

$(USFM_sentinel): $(LV_ESFM) $(RV_ESFM) convert_OET-LV-RV_ESFM_to_USFM.py
	@echo "\n\nCreate clean USFM files…\n"
	@$(UVrun) convert_OET-LV-RV_ESFM_to_USFM.py
	@touch $@

$(derived_USFM): $(USFM_sentinel)

VREF_sentinel := ../exportedFiles/.vref_sentinel

$(VREF_sentinel): $(USFM_sentinel) $(LV_ESFM) $(RV_ESFM) convert_OET-LV-RV_USFM_to_VREF.py convert_OET-LV-RV_USFM_to_VPL.py oet_exports.py $(BOS_mapping_data)
	@echo "\n\nCreate VREF.txt files from USFM…\n"
	@$(UVrun) convert_OET-LV-RV_USFM_to_VREF.py
	@echo "\n\nCreate VPL files from USFM…\n"
	@$(UVrun) convert_OET-LV-RV_USFM_to_VPL.py
	@touch $@

$(derived_VREFs): $(VREF_sentinel)

# The database reads ESFM and these three TSVs directly, not VREF/VPL exports.
# Producer completion stamps also prevent a parallel build from reading tables
# or RV books while another recipe is replacing them as side effects.
MCP: $(MCP_database)
$(MCP_database): $(RV_sentinel) $(RV_word_tables_sentinel) $(expanded_OT_TSV_tables) $(expanded_NT_wordtable) $(LV_ESFM) $(RV_ESFM) $(MCP_word_tables) $(MCP_code)
	@echo "\n\nRebuild OET MCP database…\n"
	@$(UVrun) $(MCP_builder) --output "$@"

$(derived_audio_sections): $(RV_ESFM) export_OET-RV_to_sectionReadings.py
	@echo "\n\nCreate section readings from OET-RV…\n"
	@$(UVrun) export_OET-RV_to_sectionReadings.py


#=== Partial stuff =======================

.PHONY: audio
audio: $(derived_audio_sections)
	@echo "\n\nFinally, just count our progress…\n"
	#@$(UVrun) count_completed_OET-RV_verses.py


#=== Clean up stuff =======================

.PHONY: clean
clean: clean_LV
.PHONY: clean_LV
clean_LT: clean_LV_OT clean_LV_NT

.PHONY: clean_LV_OT
clean_LT_OT:
	@echo "Clean OET LV OT intermediate texts"
	rm -f ../intermediateTexts/modified_source_glossed_OSHB_USFM/*.usfm
	rm -f ../intermediateTexts/modified_source_glossed_OSHB_ESFM/*.ESFM
	rm -f ../intermediateTexts/glossed_OSHB/all_glosses.morphemes.tsv ../intermediateTexts/glossed_OSHB/lemmas.tsv
	rm -f ../intermediateTexts/Clear.Bible_derived_Macula_data/Clear.Bible_MaculaHebrew.OT.morphemes.abbrev.tsv
	rm -f ../intermediateTexts/glossed_OSHB/our_WLC_glosses.morphemes.tsv
	rm -f ../sourceTexts/rawOSHB/OSHB.parsedOriginal.flat.morphemes.tsv

.PHONY: clean_LV_NT
clean_LV_NT:
	@echo "Clean OET LV NT intermediate and derived texts"
	rm -f ../derivedTexts/auto_edited_VLT_ESFM/*.ESFM $(LV_NT_version_file)
	rm -f ../intermediateTexts/modified_source_VLT_ESFM/*.ESFM
