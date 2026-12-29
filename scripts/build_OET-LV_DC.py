#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Reproducible, explicitly provisional DC lexical glosses.

fetch downloads checksum-pinned inputs; build is offline; check verifies outputs.
See DC/README.md for the textual basis, limitations, and editorial workflow.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import importlib.metadata
import json
import re
import subprocess
import sys
import tempfile
import tomllib
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from zipfile import ZipFile

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
MANIFEST = SCRIPT_DIR / 'DC/source_manifest.json'
CACHE = ROOT / 'intermediateTexts/DC_sources'
INTERMEDIATE = ROOT / 'intermediateTexts/glossed_DC'
OUTPUT = ROOT / 'derivedTexts/auto_edited_DC_ESFM'
OVERRIDES = SCRIPT_DIR / 'DC/gloss_overrides.tsv'
NAME_ALIASES = SCRIPT_DIR / 'DC/proper_name_aliases.tsv'
LATIN_GLOSSES = SCRIPT_DIR / 'DC/LAO_latin_glosses.tsv'
LATIN_SOURCE = 'Lightfoot-1875.html'
SPELLING_DIR = SCRIPT_DIR / 'ScriptedDCUpdates'
EDITOR = ROOT.parent / 'ScriptedBibleEditor/Rust/scripted_bible_editor/target/release/scripted_bible_editor'
EDITOR_CONTROL = 'ScriptedBibleEditor.control.toml'
SPELLING_TABLE = 'changeFromUSSpelling.commandTable.tsv'
RV = ROOT / 'translatedTexts/ReadersVersion'
TABLE = 'OET-LV_DC_word_table.tsv'

# Explicit source components, in a fixed order. These are NOT verse alignments to RV.
BOOKS = {
    'TOB': ('TOB', 'Tobit', [('TOB', None, None)]),
    'JDT': ('JDT', 'Judith', [('JDT', None, None)]),
    'ESG': ('ESG', 'Esther (Greek)', [('ESG', None, None)]),
    'WIS': ('WIS', 'Wisdom of Solomon', [('WIS', None, None)]),
    'SIR': ('SIR', 'Sirach', [('SIR', None, None)]),
    'BAR': ('BAR', 'Baruch', [('BAR', None, None), ('LJE', None, 6)]),
    'DNG': ('DAG', 'Daniel (Greek)', [('DAG', None, None), ('SUS', None, 13), ('BEL', None, 14)]),
    'MA1': ('1MA', '1 Maccabees', [('1MA', None, None)]),
    'MA2': ('2MA', '2 Maccabees', [('2MA', None, None)]),
    'MA3': ('3MA', '3 Maccabees', [('3MA', None, None)]),
    'MA4': ('4MA', '4 Maccabees', [('4MA', None, None)]),
    'GES': ('1ES', '1 Esdras', [('1ES', None, None)]),
    'MAN': ('MAN', 'Prayer of Manasseh', [('MAN', None, None)]),
    'PS2': ('PS2', 'Psalm 151', [('PSA', 151, 1)]),
    # Append new books so existing DC word numbers remain stable.
    'PSS': ('PSS', 'Psalms of Solomon', []),
    'ODE': ('ODA', 'Biblical Odes', []),
    'LAO': ('LAO', 'Letter to the Laodiceans', []),
}
BOOK_ABBREVIATIONS = {  # For the \toc3 lines
    'TOB': 'Tob', 'JDT': 'Jdt', 'ESG': 'EsG', 'WIS': 'Wis', 'SIR': 'Sir', 'BAR': 'Bar', 'DNG': 'DaG',
    'MA1': '1Ma', 'MA2': '2Ma', 'MA3': '3Ma', 'MA4': '4Ma', 'GES': '1Es', 'MAN': 'Man', 'PS2': 'Ps2',
    'PSS': 'PsS', 'ODE': 'Ode', 'LAO': 'Lao',
}
BOOK_LANGUAGES = {'LAO': 'lat'}  # Other current DC inputs are Ancient Greek (grc).
TEI_SOURCES = {
    'PSS': ('tlg0527.tlg035.1st1K-grc1.xml', 18),
    'ODE': ('tlg0527.tlg028.1st1K-grc1.xml', 14),
}
TEI_NS = '{http://www.tei-c.org/ns/1.0}'
SOURCE_REVIEW_FIELDS = ['Ref', 'SourceWord', 'Reason', 'SourceRef', 'SourceFile']
DRAFT_REVIEW_FIELDS = ['SourceWord', 'Gloss', 'Status', 'Occurrences', 'FirstRef']
SPELLING_REVIEW_FIELDS = ['Ref', 'SourceWord', 'BeforeGloss', 'AfterGloss']
FIELDS = ['Ref', 'SourceWord', 'Lemma', 'Morphology', 'LexiconGloss',
          'OETGlossWords', 'GlossStatus', 'GlossSource', 'Candidates',
          'SourceRef', 'SourceFile', 'Before', 'After']
WORD_RE = re.compile(r"(?:[^\W\d_]|[\u0300-\u036f])+[’ʼ᾽']?", re.UNICODE)
TAGNT_REF = re.compile(r'^[1-3]?[A-Za-z]+\.\d+\.\d+#\d+')
# These headings/colophon are encoded as \p, rather than heading markers, in
# the pinned eBible edition. They are paratext, not translated verse content.
PARAGRAPH_PARATEXT = {
    'SIR': {'ΕΓΚΡΑΤΕΙΑ ΨΥΧΗΣ.', 'ΛΟΓΟΙ ΠΑΡΑΒΟΛΩΝ.', 'ΠΑΙΔΕΙΑ ΣΤΟΜΑΤΟΣ.',
            'ΑΙΝΕΣΙΣ ΣΟΦΙΑΣ.', 'ΠΕΡΙ ΤΕΚΝΩΝ.', 'ΠΕΡΙ ʼΥΓΙΕΙΑΣ.', 'ΠΕΡΙ ΔΟΥΛΩΝ.',
            'ΠΕΡΙ ἩΓΟΥΜΕΝΩΝ.', 'ΠΑΤΕΡΩΝ ὝΜΝΟΣ.', 'ΠΡΟΣΕΥΧΗ ἸΗΣΟΥ ΥΙΟΥ ΣΕΙΡΑΧ.'},
    'ESG': {'Τέλος τῆς Ἐσθήρ.'},
}


def write_if_changed(path: Path, data: str | bytes) -> None:
    """Avoid timestamp churn; commit each completely prepared file atomically."""
    if isinstance(data, str):
        data = data.encode('utf-8')
    if path.exists() and path.read_bytes() == data:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_bytes(data)
    temporary.replace(path)


def json_text(value) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2) + '\n'


def tsv_text(fields, rows) -> str:
    # BibleOrgSys and the existing OET word-table consumers split on literal
    # tabs; CSV quoting would corrupt quoted glosses and JSON candidate fields.
    lines = ['\t'.join(fields)]
    for row in rows:
        values = [str(row[field]) for field in fields]
        if any(any(c in value for c in '\t\r\n') for value in values):
            raise ValueError('A TSV cell contains a tab or newline')
        lines.append('\t'.join(values))
    return '\n'.join(lines) + '\n'


def load_manifest(path: Path) -> dict:
    manifest = json.loads(path.read_text(encoding='utf-8'))
    if manifest.get('schema_version') != 1:
        raise ValueError('Unsupported DC source manifest version')
    for item in manifest['files']:
        if Path(item['filename']).name != item['filename'] or not item['url'].startswith('https://'):
            raise ValueError('Unsafe source filename or non-HTTPS source URL')
    return manifest


def verify_data(data: bytes, item: dict) -> None:
    if len(data) != item['bytes'] or hashlib.sha256(data).hexdigest() != item['sha256']:
        raise ValueError(f"Source checksum mismatch: {item['filename']}. "
                         'Do not accept an upstream change without reviewing and updating the manifest.')


def sources(manifest: dict, cache: Path, download: bool = False) -> None:
    for item in manifest['files']:
        path = cache / item['filename']
        if path.exists():
            verify_data(path.read_bytes(), item)
        elif download:
            print(f"Downloading {item['filename']}…", flush=True)
            # eBible serves the documented ZIP download to browser User-Agents.
            request = urllib.request.Request(item['url'], headers={'User-Agent': 'Mozilla/5.0 (OET DC source downloader)'})
            with urllib.request.urlopen(request, timeout=60) as response:
                data = response.read(item['bytes'] + 1)
            verify_data(data, item)
            write_if_changed(path, data)
        else:
            raise ValueError(f'Missing {path}; run make -C scripts DC_sources first.')


def normalise(word: str, *, unaccented: bool = False) -> str:
    """Keep breathings and accents, except contextual grave→acute; never stem."""
    word = word.strip().replace('’', "'").replace('ʼ', "'").replace('᾽', "'")
    word = unicodedata.normalize('NFD', word.lower()).replace('\u0300', '\u0301')
    if unaccented:
        word = ''.join(c for c in word if unicodedata.category(c) != 'Mn')
    return unicodedata.normalize('NFC', word).replace('ς', 'σ')


def clean_gloss(gloss: str) -> str:
    gloss = html.unescape(re.sub(r'<[^>]+>', '', gloss)).strip()
    return re.sub(r'\s+', ' ', gloss)


@dataclass(frozen=True, order=True)
class Candidate:
    lemma: str
    gloss: str
    source: str
    morphology: str = ''
    proper_name: bool = False


def greek_transliterator():
    """Use the same installed implementation as the NT build, without copying it."""
    try:
        import bible_transliterations
    except ImportError as error:
        raise ValueError('The NT bible-transliterations dependency is required. Run make -C scripts LV_DC '
                         'with the project Python environment (or set DC_PYTHON).') from error
    return bible_transliterations.transliterate_Greek


def transliteration_info() -> dict:
    greek_transliterator()  # Give the same actionable error if unavailable.
    from bible_transliterations import bible_transliterations as implementation
    return dict(package='bible-transliterations', version=importlib.metadata.version('bible-transliterations'),
                implementation_sha256=hashlib.sha256(Path(implementation.__file__).read_bytes()).hexdigest())


def usable_gloss(gloss: str) -> bool:
    return bool(re.search('[A-Za-z]', gloss)) and not re.search(r'[=+\u0370-\u03ff\u1f00-\u1fff]', gloss)


def optional_nu_form(word: str, morphology: str) -> str | None:
    """Omit movable nu only in supported attested morphology, never stem blindly."""
    bare = normalise(word, unaccented=True)
    verb = morphology.startswith('V-') and morphology.endswith(('3S', '3P'))
    dative_plural = bool(re.fullmatch(r'(?:N|A|T|P)-DP[MFN](?:-[A-Z]+)?', morphology))
    if (bare.endswith('εν') and verb) or (bare.endswith('σιν') and (verb or dative_plural)):
        return word[:-1]
    return None


def name_inflections(lemma: str) -> set[str]:
    """Limited name-form candidates; used only behind ordinary lexical evidence.

    This is name recognition, not a contextual morphology or identity assignment.
    Every generated form retains the dictionary headword and a candidate status.
    """
    bare = normalise(lemma, unaccented=True)
    if bare.endswith('οσ'):
        return {bare[:-2] + ending for ending in ('ου', 'ω', 'ον', 'ε', 'οι', 'ων', 'οισ', 'ουσ')}
    if bare.endswith('ησ'):
        return {bare[:-2] + ending for ending in ('ου', 'η', 'ην', 'αι', 'ων', 'αισ', 'ασ')}
    if bare.endswith('ασ'):
        return {bare[:-2] + ending for ending in ('ου', 'α', 'αν', 'αι', 'ων', 'αισ', 'ασ')}
    if bare.endswith('α'):
        return {bare[:-1] + ending for ending in ('ασ', 'α', 'αν', 'αι', 'ων', 'αισ')}
    return set()


class Lexicon:
    def __init__(self):
        self.forms: dict[str, set[Candidate]] = defaultdict(set)
        self.lemmas: dict[str, set[Candidate]] = defaultdict(set)
        self.bare_forms: dict[str, set[Candidate]] = defaultdict(set)
        self.bare_lemmas: dict[str, set[Candidate]] = defaultdict(set)
        self.nu_forms: dict[str, set[Candidate]] = defaultdict(set)
        self.bare_nu_forms: dict[str, set[Candidate]] = defaultdict(set)
        self.names: dict[str, set[Candidate]] = defaultdict(set)
        self.inflected_names: dict[str, set[Candidate]] = defaultdict(set)
        self.transliterate = None

    def add(self, word: str, candidate: Candidate, *, form=False) -> None:
        (self.forms if form else self.lemmas)[normalise(word)].add(candidate)
        (self.bare_forms if form else self.bare_lemmas)[normalise(word, unaccented=True)].add(candidate)
        if candidate.proper_name:
            self.names[normalise(word, unaccented=True)].add(candidate)
        if form and (short := optional_nu_form(word, candidate.morphology)):
            self.nu_forms[normalise(short)].add(candidate)
            self.bare_nu_forms[normalise(short, unaccented=True)].add(candidate)

    def add_name(self, word: str, lemma: str, source: str) -> None:
        candidate = Candidate(lemma, '', source, proper_name=True)
        self.names[normalise(word, unaccented=True)].add(candidate)
        for form in name_inflections(lemma):
            self.inflected_names[form].add(candidate)

    @classmethod
    def load(cls, cache: Path, name_aliases: Path = NAME_ALIASES) -> Lexicon:
        lexicon = cls()
        lexicon.transliterate = greek_transliterator()
        text = (cache / 'GreekWordList.js').read_text(encoding='utf-8-sig')
        # Data only: never execute downloaded JavaScript.
        data = json.loads(text.split('greekWordList = ', 1)[1].strip().removesuffix(';'))
        proper_keys = {normalise(e['lemma'], unaccented=True) for e in data.values() if e.get('pos') == 'Np'}
        def is_name(lemma, morphology=''):
            # The upstream lemma's case matters: Ως is a name, ὡς is not;
            # Στέφανος is Stephen, στέφανος is a crown. TAGNT has an occasional
            # erroneous proper-name morphology flag on a lower-case common lemma.
            return any(part.strip() and part.strip()[0].isupper()
                       and (bool(re.fullmatch(r'N-[A-Z]+-(?:P|L|PG)', morphology))
                            or normalise(part, unaccented=True) in proper_keys)
                       for part in lemma.split(','))
        count = 0
        for line in (cache / 'TBESG.txt').read_text(encoding='utf-8-sig').splitlines():
            if not re.match(r'^G\d+\t', line):
                continue
            fields = line.split('\t')
            if len(fields) < 8:
                raise ValueError('Unexpected TBESG row format')
            for lemma in fields[3].split(','):
                lemma = lemma.strip()
                if lemma:
                    lexicon.add(lemma, Candidate(lemma, clean_gloss(fields[6]), 'STEPBible TBESG',
                                                proper_name=is_name(lemma)))
            count += 1
        if count < 5000:
            raise ValueError('TBESG lexicon is unexpectedly small')
        count = 0
        for name in ('TAGNT-Mat-Jhn.txt', 'TAGNT-Act-Rev.txt'):
            for line in (cache / name).read_text(encoding='utf-8-sig').splitlines():
                if not TAGNT_REF.match(line):
                    continue
                fields = line.split('\t')
                if len(fields) < 5 or '=' not in fields[4] or '=' not in fields[3]:
                    raise ValueError('Unexpected TAGNT row format')
                # Only the lexical gloss is reused. NT contextual translations and
                # semantic/person identifications do not transfer to a DC occurrence.
                greek = fields[1].split(' (', 1)[0].strip()
                words = list(WORD_RE.finditer(greek))
                if len(words) != 1:
                    continue
                lemma, gloss = fields[4].split('=', 1)
                morphology = fields[3].split('=', 1)[1]
                candidate = Candidate(lemma, clean_gloss(gloss), 'STEPBible TAGNT lexical gloss',
                                      morphology, is_name(lemma, morphology))
                lexicon.add(words[0].group(), candidate, form=True)
                # Only explicit single-word spelling variants share this analysis.
                # Meaning variants in the preceding field require separate parsing.
                if len(fields) > 7:
                    for variant in fields[7].split(';'):
                        spelling = variant.split(':', 1)[-1].strip()
                        variant_words = list(WORD_RE.finditer(spelling))
                        if ':' in variant and len(variant_words) == 1 and not re.search('[A-Za-z]', spelling):
                            lexicon.add(variant_words[0].group(), Candidate(
                                lemma, clean_gloss(gloss), 'STEPBible TAGNT spelling variant',
                                morphology, candidate.proper_name), form=True)
                count += 1
        if count < 130000:
            raise ValueError('TAGNT form inventory is unexpectedly small')
        for entry in data.values():
            lemma = entry.get('lemma')
            target, visited = entry, set()
            while target.get('v') and not target.get('def'):
                key = target['v']
                if key in visited or key not in data:
                    break
                visited.add(key)
                target = data[key]
            proper = entry.get('pos', target.get('pos')) == 'Np'
            if lemma and proper:
                lexicon.add_name(lemma, lemma, 'Open Scriptures Greek Word List: Np')
            if lemma and target.get('def') and normalise(lemma) not in lexicon.lemmas:
                lexicon.add(lemma, Candidate(target['lemma'], clean_gloss(target['def']),
                                             'Open Scriptures Greek Word List', proper_name=proper))
        with name_aliases.open(encoding='utf-8', newline='') as source:
            reader = csv.DictReader(source, delimiter='\t', quoting=csv.QUOTE_NONE)
            if reader.fieldnames != ['GreekWord', 'Lemma', 'Note']:
                raise ValueError('Unexpected proper-name alias columns')
            seen = set()
            for row in reader:
                key = normalise(row['GreekWord'], unaccented=True)
                if key in seen or not all(row.values()) or None in row:
                    raise ValueError('Duplicate or incomplete proper-name alias')
                seen.add(key)
                lexicon.add_name(row['GreekWord'], row['Lemma'], 'OET name recognition: ' + row['Note'])
        return lexicon

    def lookup(self, word: str) -> dict:
        key = normalise(word)
        bare = normalise(word, unaccented=True)
        candidates = self.forms.get(key)
        method = 'form-lexical'
        if not candidates:
            candidates = self.nu_forms.get(key)
            method = 'movable-nu-candidate'
        if not candidates:
            candidates = self.lemmas.get(key)
            method = 'headword-lexical'
        if not candidates:
            # Missing accents, particularly all-capital openings, are common in
            # Brenton. Candidates remain marked as inference even when unique.
            candidates = self.bare_forms.get(bare) or self.bare_nu_forms.get(bare) or self.bare_lemmas.get(bare)
            method = 'unaccented-candidate'
        candidates = set(candidates or ())
        name_candidates = self.names.get(bare, set())
        name_method = 'name-transliteration'
        if not name_candidates and word[0].isupper():
            name_candidates = self.inflected_names.get(bare, set())
            name_method = 'name-transliteration-candidate'
        # Capitalisation alone is never evidence of a name. A proposed name
        # inflection must not displace an ordinary attested word/gloss.
        if (name_candidates and word[0].isupper() and not any(not c.proper_name for c in candidates)
                and not re.search('[A-Za-z]', word)):
            candidates.update(name_candidates)
            transliterate = self.transliterate or greek_transliterator()
            spelling = word.capitalize() if word.isupper() else word
            gloss = transliterate(unicodedata.normalize('NFC', spelling))
            if re.search(r'[\u0370-\u03ff\u1f00-\u1fff]', gloss):
                raise ValueError(f'Incomplete Greek name transliteration: {word}')
            return self.result(candidates, gloss, name_method,
                               extra_source='bible_transliterations.transliterate_Greek (NT system)',
                               name=True)
        if not candidates:
            return dict(Lemma='', Morphology='', LexiconGloss='', OETGlossWords='',
                        GlossStatus='missing', GlossSource='', Candidates='')
        usable = {c for c in candidates if usable_gloss(c.gloss)}
        ordinary = {c for c in usable if not c.proper_name}
        if not word[0].isupper() and ordinary and ordinary != usable:
            usable = ordinary
            method = 'common-word-candidate'
        if not usable:
            # A compound TAGNT analysis is not an English gloss, but a whole-word
            # dictionary entry may supply one. Keep the original evidence too.
            fallback = self.lemmas.get(key, set())
            usable = {c for c in fallback if usable_gloss(c.gloss)}
            if usable:
                candidates.update(fallback)
                method = 'headword-fallback-candidate'
        pairs = {(normalise(c.lemma), c.gloss) for c in usable}
        glosses = sorted({c.gloss for c in usable})
        # Supply readable draft alternatives rather than hiding known English.
        # No majority vote or contextual sense selection is implied by the order.
        gloss = '/'.join(glosses)
        status = method if len(pairs) == 1 else 'draft-alternatives' if usable else 'unusable-gloss'
        return self.result(candidates, gloss, status)

    @staticmethod
    def result(candidates, gloss, status, *, extra_source='', name=False) -> dict:
        candidates = sorted(candidates)
        pairs = {(normalise(c.lemma), c.gloss) for c in candidates}
        unambiguous = len(pairs) == 1 and bool(gloss) and not name
        sources = {c.source for c in candidates}
        if extra_source:
            sources.add(extra_source)
        return dict(Lemma=candidates[0].lemma if unambiguous else '',
                    Morphology=' | '.join(sorted({c.morphology for c in candidates if c.morphology})) if unambiguous else '',
                    LexiconGloss='' if name else gloss, OETGlossWords=gloss,
                    GlossStatus=status, GlossSource='; '.join(sorted(sources)),
                    Candidates=json.dumps([dict(lemma=c.lemma, gloss=c.gloss, morphology=c.morphology,
                                                source=c.source, proper_name=c.proper_name)
                                           for c in candidates], ensure_ascii=False))


@dataclass
class Verse:
    book: str
    chapter: int
    verse: str
    text: str
    source_ref: str
    source_file: str


def parse_usfm(text: str, filename: str) -> list[Verse]:
    """Read the simple pinned Brenton USFM, failing on unsupported content."""
    book = ''
    chapter = 0
    verses = []
    seen = set()
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        marker, _, value = line.partition(' ')
        if marker == '\\id':
            book = value.split()[0]
        elif marker == '\\c':
            chapter = int(value)
        elif marker == '\\v':
            label, _, content = value.partition(' ')
            if not book or not chapter or not re.fullmatch(r'\d+[a-z]?', label) or not content:
                raise ValueError(f'Malformed verse in {filename}: {line[:80]}')
            ref = f'{book}_{chapter}:{label}'
            if ref in seen:
                raise ValueError(f'Duplicate source verse: {ref}')
            seen.add(ref)
            verses.append(Verse(book, chapter, label, content.strip(), ref, filename))
        elif marker in {'\\p', '\\nb'}:
            if value:
                if value in PARAGRAPH_PARATEXT.get(book, set()):
                    continue
                if not verses or verses[-1].chapter != chapter:
                    raise ValueError(f'Paragraph text without a verse in {filename}')
                verses[-1].text += ' ' + value
        elif marker in {'\\h', '\\toc1', '\\toc2', '\\toc3', '\\mt1', '\\s1', '\\is1', '\\d'}:
            # Titles (including Psalm superscriptions) are paratext, not verses.
            continue
        elif marker.startswith('\\'):
            raise ValueError(f'Unsupported USFM marker {marker} in {filename}')
        elif verses:
            verses[-1].text += ' ' + line
        else:
            raise ValueError(f'Unexpected text before first verse in {filename}')
    if not verses:
        raise ValueError(f'No verses in {filename}')
    if any('\\' in v.text for v in verses):
        raise ValueError(f'Unsupported inline markup in {filename}')
    return verses


def tei_text(element: ET.Element) -> str:
    """Extract verse text, never manuscript sigla or apparatus readings.

    Line boundaries become spaces, including adjacent <l> elements without
    whitespace in the XML. Reject unknown markup rather than lose content.
    """
    def extract(node):
        if node.tag in {TEI_NS + tag for tag in ('note', 'pb', 'lb')}:
            return ''
        if node.tag not in {TEI_NS + tag for tag in ('div', 'p', 'lg', 'l')}:
            raise ValueError(f'Unsupported TEI verse markup: {node.tag}')
        parts = [node.text or '']
        for child in node:
            parts += [extract(child), child.tail or '']
        return ''.join(parts) + (' ' if node.tag.endswith(('}l', '}p', '}lg')) else '')
    return ' '.join(extract(element).split())


def parse_swete_tei(text: str, book: str, filename: str) -> list[Verse]:
    """Read the pinned First1KGreek edition, with explicit Swete references.

    Swete IV(a)/IV(b) share chapter 4 with suffixed verse labels. Ode XIV has
    line numbers instead of verses: its 47 XML poetry lines become local segments.
    These are not Rahlfs Odes references or mappings to any RV edition.
    """
    root = ET.fromstring(text)
    editions = root.findall(f'./{TEI_NS}text/{TEI_NS}body/{TEI_NS}div')
    expected_urn = 'urn:cts:greekLit:' + filename.removesuffix('.xml')
    if len(editions) != 1 or editions[0].get('n') != expected_urn:
        raise ValueError(f'Unexpected TEI edition in {filename}')
    chapters = []
    for node in editions[0]:
        if node.tag == TEI_NS + 'div' and node.get('subtype') == 'chapter':
            chapters.append(node)
        elif node.tag not in {TEI_NS + tag for tag in ('head', 'note', 'pb')}:
            raise ValueError(f'Unexpected TEI book content in {filename}: {node.tag}')
    expected = [str(n) for n in range(1, TEI_SOURCES[book][1] + 1)]
    if book == 'ODE':
        expected[3:4] = ['iva', 'ivb']
    if [c.get('n') for c in chapters] != expected:
        raise ValueError(f'Unexpected {book} chapter sequence in {filename}')
    verses = []
    for chapter in chapters:
        if (chapter.text and chapter.text.strip()) or any(node.tail and node.tail.strip() for node in chapter):
            raise ValueError(f'Unmarked TEI chapter text in {filename}')
        source_chapter = chapter.get('n')
        suffix = source_chapter[-1] if source_chapter in ('iva', 'ivb') else ''
        target_chapter = 4 if suffix else int(source_chapter)
        if book == 'ODE' and source_chapter == '14':
            # The first <l> is the heading. XML <l> boundaries cease to agree
            # with the marginal line numbers after 35. Preserve all XML lines
            # and explicitly identify their ordinal positions, not printed refs.
            lines = []
            anchors = []
            for node in chapter:
                if node.tag == TEI_NS + 'lg':
                    for child in node:
                        if child.tag == TEI_NS + 'l':
                            lines.append(tei_text(child))
                        elif child.tag == TEI_NS + 'lb':
                            anchors.append((int(child.get('n')), len(lines)))
                        elif child.tag != TEI_NS + 'note':
                            raise ValueError('Unexpected Ode XIV line-group content')
                elif node.tag == TEI_NS + 'lb':
                    anchors.append((int(node.get('n')), len(lines)))
                elif node.tag not in {TEI_NS + tag for tag in ('head', 'note', 'pb')}:
                    raise ValueError('Unexpected Ode XIV content')
            if len(lines) != 48 or lines[0] != 'Ὕμνος ἑωθινός.':
                raise ValueError('Unexpected Ode XIV heading/line count')
            if anchors != [(n, n) for n in range(5, 36, 5)] + [(40, 42), (45, 47)]:
                raise ValueError('Ode XIV marginal line-number anchors changed')
            for number, content in enumerate(lines[1:], 1):
                verses.append(Verse(book, 14, str(number), content,
                                    f'{book}_14:xml-line{number}', filename))
            continue
        found_verse = False
        for node in chapter:
            if node.tag == TEI_NS + 'div' and node.get('subtype') == 'verse':
                found_verse = True
                label = node.get('n', '')
                content = tei_text(node)
                if not re.fullmatch(r'[1-9]\d*', label) or not content:
                    raise ValueError(f'Malformed TEI verse in {filename}')
                verses.append(Verse(book, target_chapter, label + suffix, content,
                                    f'{book}_{source_chapter}:{label}', filename))
            elif node.tag in {TEI_NS + tag for tag in ('head', 'note', 'pb')}:
                continue
            elif not found_verse and node.tag in {TEI_NS + tag for tag in ('l', 'lg', 'p')}:
                # Unnumbered superscriptions, including IV(b)'s duplicate heading.
                continue
            else:
                raise ValueError(f'Unexpected TEI chapter content in {filename}: {node.tag}')
        if not found_verse:
            raise ValueError(f'No verses in {book} chapter {source_chapter}')
    refs = [(v.chapter, v.verse) for v in verses]
    if len(set(refs)) != len(refs):
        raise ValueError(f'Duplicate TEI verse in {filename}')
    return verses


def load_verses(cache: Path) -> dict[str, list[Verse]]:
    result = {}
    with ZipFile(cache / 'grcbrent_usfm.zip') as archive:
        source_books = {}
        for name in archive.namelist():
            match = re.fullmatch(r'\d+-(\w{3})grcbrent\.usfm', name)
            if match:
                source_books[match[1]] = name
        for book, (_, _, components) in BOOKS.items():
            if book in TEI_SOURCES or book == 'LAO':
                continue
            result[book] = []
            for source_book, only_chapter, target_chapter in components:
                name = source_books[source_book]
                for v in parse_usfm(archive.read(name).decode('utf-8-sig'), name):
                    if only_chapter is not None and v.chapter != only_chapter:
                        continue
                    chapter, label = target_chapter or v.chapter, v.verse
                    if book == 'SIR' and v.chapter == 1:
                        # eBible places the prologue at 1:1–1g and actual 1:1 at 1h.
                        # Preserve the prologue separately, with explicit source refs.
                        if label in ('1', '1a', '1b', '1c', '1d', '1e', '1f', '1g'):
                            chapter = 0
                            label = str(1 if label == '1' else ord(label[1]) - ord('a') + 2)
                        elif label == '1h':
                            label = '1'
                    result[book].append(Verse(book, chapter, label, v.text, v.source_ref, name))
            refs = [(v.chapter, v.verse) for v in result[book]]
            if not refs or len(set(refs)) != len(refs):
                raise ValueError(f'Missing or duplicate target verses in {book}')
    for book, (filename, _) in TEI_SOURCES.items():
        result[book] = parse_swete_tei((cache / filename).read_text(encoding='utf-8'), book, filename)
    result['LAO'] = parse_lightfoot_lao((cache / LATIN_SOURCE).read_text(encoding='utf-8'))
    return result


def parse_lightfoot_lao(text: str) -> list[Verse]:
    """Extract only Lightfoot's Latin text (pp. 353–355), never his retroversion.

    Retain editorial [reliquum]. Repair the transcription's broken verse-13
    link, and split the final clause of printed 16 into OET 17 (James's labels).
    This changes no Latin words and keeps both halves' source references explicit.
    """
    start = "<h3 class='c019'>AD LAODICENSES.</h3>"
    if text.count(start) != 1:
        raise ValueError('Missing/duplicate Lightfoot Latin heading')
    section = text.split(start)[1].split("<p class='c021'>", 1)[0]
    paragraphs = re.findall(r"<p class='c000'>(.*?)</p>", section, re.DOTALL)
    if len(paragraphs) != 8:
        raise ValueError('Unexpected Lightfoot Latin paragraph count')
    body = ' '.join(paragraphs)
    body = re.sub(r"<span class='pageno' id='Page_35[45]'>35[45]</span>", '', body)
    if body.count('#<sup>13</sup>al_13#') != 1:
        raise ValueError('Lightfoot verse-13 transcription anchor changed')
    body = body.replace('#<sup>13</sup>al_13#', '<sup>13</sup>')
    body = re.sub(r'<sup>(\d+)</sup>', r'\n\1|', body)
    body = re.sub(r'</?(?:span|a)\b[^>]*>', '', body)
    if '<' in body or '>' in body or '#' in body:
        raise ValueError('Unsupported Lightfoot Latin markup')
    parts = re.split(r'\n(\d+)\|', html.unescape(body))
    printed = {'1': ' '.join(parts[0].split())}
    for number, content in zip(parts[1::2], parts[2::2]):
        if number in printed:
            raise ValueError('Duplicate Lightfoot verse')
        printed[number] = ' '.join(content.split())
    if list(printed) != [str(n) for n in range(1, 21) if n != 17]:
        raise ValueError('Unexpected Lightfoot Latin verse sequence')
    split = 'et erit vobis pax.'
    if not printed['16'].endswith('; ' + split):
        raise ValueError('Lightfoot 16/17 boundary changed')
    verses = []
    for number in range(1, 21):
        source_ref = f'LAO_1:{number}'
        if number == 16:
            content = printed['16'][:-len(split)].rstrip()
            source_ref = 'LAO_1:16a'
        elif number == 17:
            content, source_ref = split, 'LAO_1:16b'
        else:
            content = printed[str(number)]
        if not content or not re.fullmatch(r'[A-Za-z ,.;:\[\]]+', content):
            raise ValueError(f'Unexpected Latin source text at {source_ref}')
        verses.append(Verse('LAO', 1, str(number), content, source_ref, LATIN_SOURCE))
    return verses


def read_latin_glosses(path: Path) -> dict:
    """Occurrence glosses are OET editorial work, not downloaded annotations."""
    result = {}
    with path.open(encoding='utf-8', newline='') as source:
        reader = csv.DictReader(source, delimiter='\t', quoting=csv.QUOTE_NONE)
        if reader.fieldnames != ['Ref', 'LatinWord', 'Gloss', 'Note']:
            raise ValueError('Unexpected Latin gloss columns')
        for row in reader:
            if (None in row or any(not value or not value.strip() for value in row.values())
                    or not re.fullmatch(r'LAO_1:[1-9]\d?w[1-9]\d*', row['Ref'])
                    or not re.fullmatch('[A-Za-z]+', row['LatinWord'])
                    or not usable_gloss(row['Gloss'])
                    or any(c in row['Gloss'] for c in '\\¦\t\r\n⟦⟧')):
                raise ValueError(f'Malformed Latin occurrence gloss: {row}')
            key = (row['Ref'], row['LatinWord'])
            if key in result:
                raise ValueError(f'Duplicate Latin occurrence gloss: {key}')
            result[key] = row
    return result


def tokenise(text: str):
    matches = list(WORD_RE.finditer(text))
    if not matches:
        raise ValueError('Verse has no words')
    for i, match in enumerate(matches):
        before = text[:match.start()] if i == 0 else ''
        after = text[match.end():matches[i + 1].start() if i + 1 < len(matches) else len(text)]
        yield match.group(), before, after


def read_overrides(path: Path) -> dict:
    overrides = {}
    with path.open(encoding='utf-8-sig', newline='') as source:
        reader = csv.DictReader(source, delimiter='\t', quoting=csv.QUOTE_NONE)
        if reader.fieldnames != ['Ref', 'GreekWord', 'Gloss', 'Note']:
            raise ValueError(f'Unexpected override columns in {path}')
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError('Malformed override row')
            if not row['GreekWord'] or not row['Gloss'].strip() or not row['Note'].strip():
                raise ValueError('Overrides need GreekWord, Gloss, and an editorial Note')
            if any(c in row['Gloss'] for c in '\\¦\t\n\r'):
                raise ValueError('Use plain text glosses; ESFM markers and word numbers are generated')
            key = (row['Ref'], row['GreekWord'] if row['Ref'] != '*' else normalise(row['GreekWord']))
            if key in overrides:
                raise ValueError(f'Duplicate override: {key}')
            overrides[key] = row
    return overrides


def make_rows(verses: dict, lexicon: Lexicon, overrides: dict, latin_glosses: dict | None = None) -> list[dict]:
    rows = []
    used = set()
    latin_used = set()
    if latin_glosses is None:
        latin_glosses = read_latin_glosses(LATIN_GLOSSES) if 'LAO' in verses else {}
    for book_verses in verses.values():
        for verse in book_verses:
            for index, (word, before, after) in enumerate(tokenise(verse.text), 1):
                ref = f'{verse.book}_{verse.chapter}:{verse.verse}w{index}'
                if BOOK_LANGUAGES.get(verse.book, 'grc') == 'lat':
                    key = (ref, word)
                    if key not in latin_glosses:
                        raise ValueError(f'Missing/stale Latin occurrence gloss: {key}')
                    gloss = latin_glosses[key]
                    rows.append(dict(Ref=ref, SourceWord=word, Lemma='', Morphology='', LexiconGloss='',
                                     OETGlossWords=gloss['Gloss'], GlossStatus='latin-editorial-draft',
                                     GlossSource='OET Latin occurrence gloss: ' + gloss['Note'], Candidates='[]',
                                     SourceRef=verse.source_ref, SourceFile=verse.source_file, Before=before, After=after))
                    latin_used.add(key)
                    continue
                row = dict(Ref=ref, SourceWord=word, **lexicon.lookup(word),
                           SourceRef=verse.source_ref, SourceFile=verse.source_file, Before=before, After=after)
                # Apply a global form override, then a more specific occurrence.
                for key in [('*', normalise(word)), (ref, word)]:
                    if key in overrides:
                        row.update(OETGlossWords=overrides[key]['Gloss'].strip(), GlossStatus='editorial',
                                   GlossSource='OET override: ' + overrides[key]['Note'])
                        used.add(key)
                rows.append(row)
    unused = set(overrides) - used
    if unused:
        raise ValueError(f'Unused/stale overrides (including changed Greek source words): {sorted(unused)[:10]}')
    if set(latin_glosses) != latin_used:
        raise ValueError('Unused/stale Latin occurrence glosses')
    return rows


def render_word(row: dict, number: int) -> str:
    unresolved = not row['OETGlossWords']
    gloss = row['OETGlossWords'] or row['SourceWord']
    if any(c in gloss for c in '\\¦\t\n\r'):
        raise ValueError(f"Unsafe gloss at {row['Ref']}")
    # The existing ESFM convention repeats the word link on each English component.
    components = []
    for part in re.split(r'[ _]+', gloss):
        if part:
            match = re.fullmatch(r'(.*?)([.!?:;]*)', part)
            components.append(f'{match[1]}¦{number}{match[2]}')
    gloss = '_'.join(components)
    if unresolved:
        gloss = '⟦' + gloss + '⟧'
    if row.get('Ref', '').startswith('LAO_'):
        return row['Before'] + gloss + row['After']
    punct = lambda s: s.replace('·', ';').replace('·', ';').replace(';', '?')
    # Ordinary ASCII semicolon in a Greek source is also a question mark.
    before = punct(row['Before'].replace(';', '?'))
    after = punct(row['After'].replace(';', '?'))
    return before + gloss + after


def render_books(verses: dict, rows: list[dict]) -> dict[str, str]:
    by_verse = defaultdict(list)
    for number, row in enumerate(rows, 1):
        by_verse[row['Ref'].rsplit('w', 1)[0]].append((number, row))
    rendered = {}
    for book, book_verses in verses.items():
        usfm, title, _ = BOOKS[book]
        source = ('H. B. Swete, volume III (1905); Open Greek and Latin / First1KGreek, CC BY-SA 4.0.'
                  if book in TEI_SOURCES else 'Brenton Greek Septuagint (eBible.org), Public Domain.')
        lines = [f'\\id {usfm}', '\\usfm 3.1', '\\ide UTF-8',
                 f'\\rem ESFM v0.7 {book}', f'\\rem WORDTABLE {TABLE}',
                 '\\rem DRAFT: automatic dictionary glosses in Greek order; grammar and context are unreviewed.',
                 '\\rem Unresolved words are enclosed in ⟦ ⟧. These files are not publication-ready translations.',
                 '\\rem Names use the NT Greek transliterator; slash-separated gloss alternatives need contextual review.',
                 '\\rem Source: ' + source,
                 '\\rem Glosses/forms: STEPBible.org (Tyndale House Cambridge), CC BY 4.0;',
                 '\\rem additional headwords and name recognition: Open Scriptures Septuagint Project, CC BY 4.0.',
                 '\\rem Changes: lexical lookup, source-based book assembly, OET overrides, ScriptedBibleEditor spelling, ESFM conversion.',
                 '\\rem Source verse labels are retained except documented book assembly and Sirach prologue handling.',
                 '\\rem No verse or word alignment to OET-RV is asserted. See build_report.json and scripts/DC/README.md.',
                 f'\\h {title}', f'\\toc1 {title}', f'\\toc2 {title}', f'\\toc3 {BOOK_ABBREVIATIONS[book]}', f'\\mt1 {title}']
        if book in TEI_SOURCES:
            lines[13:13] = [
                '\\rem Digitisation: Harvard College Library; Digital Divide Data. See scripts/DC/source_manifest.json for the pinned XML.',
                '\\rem Source transcription needs review; OCR errors are preserved, not silently corrected.',
            ]
        if book == 'ODE':
            lines[13:13] = [
                '\\rem Swete Odes order: IV(a)/IV(b) are chapter 4 with a/b verse suffixes.',
                '\\rem Chapter 14 uses XML hymn lines 1-47 as local verse segments. This is not Rahlfs numbering.',
            ]
        if book == 'LAO':
            lines[5:14] = [
                '\\rem DRAFT: OET occurrence glosses in Latin order; contextual translation requires editorial review.',
                '\\rem Source: J. B. Lightfoot (1875), pp. 353-355, Latin text; public domain, via Project Gutenberg.',
                '\\rem Source language: Latin (lat). Lightfoot\'s reconstructed Greek is not used.',
                '\\rem Glosses: scripts/DC/LAO_latin_glosses.tsv; original OET draft work, not STEP annotations.',
                '\\rem Names use explicit OET editorial spellings; no Greek transliteration is applied to Latin.',
                '\\rem Changes: HTML extraction, documented 16/17 verse split, occurrence glosses, ScriptedBibleEditor spelling, ESFM conversion.',
                '\\rem Verses 16 and 17 split Lightfoot 16 (SourceRef 16a/16b), following James (1924); all Latin words retained.',
                '\\rem Square brackets in verse 13 retain Lightfoot\'s editorial supplement [reliquum].',
                '\\rem No automatic word alignment to OET-RV is asserted. See scripts/DC/README.md.',
            ]
        chapter = None
        for v in book_verses:
            if chapter != v.chapter:
                chapter = v.chapter
                if chapter == 0:
                    lines.append("\\is1 Translator's prologue (draft glosses)")
                else:
                    lines += [f'\\c {chapter}', '\\p']
                    if book == 'PS2':
                        lines.insert(-1, '\\cp 151')
            rendered_words = ''.join(render_word(row, n) for n, row in by_verse[f'{book}_{v.chapter}:{v.verse}'])
            lines.append(('\\ip ' if chapter == 0 else f'\\v {v.verse} ') + rendered_words)
        rendered[book] = '\n'.join(lines) + '\n'
    return rendered


def audit_rv(verses: dict, rv_dir: Path) -> list[dict]:
    """Label inventory only. Equal labels must never imply equivalent content."""
    differences = []
    for book, items in verses.items():
        source_refs = {f'{v.chapter}:{v.verse}' for v in items if v.chapter}
        path = rv_dir / f'OET-RV_{book}.ESFM'
        if not path.is_file():
            differences.append(dict(Book=book, Ref='', Status='RV file unavailable'))
            continue
        chapter = None
        rv_refs = set()
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            if line.startswith('\\c '):
                chapter = line.split()[1]
            elif line.startswith('\\v '):
                rv_refs.add(f'{chapter}:{line.split()[1]}')
        for ref in sorted(source_refs - rv_refs):
            differences.append(dict(Book=book, Ref=ref, Status='source label only; alignment required'))
        for ref in sorted(rv_refs - source_refs):
            differences.append(dict(Book=book, Ref=ref, Status='RV label only; alignment required'))
    return differences


def source_review(rows: list[dict]) -> list[dict]:
    """Flag visible transcription problems without guessing a corrected word."""
    return [dict(Ref=r['Ref'], SourceWord=r['SourceWord'],
                 Reason='Latin letter in Greek source token; inspect the printed edition',
                 SourceRef=r['SourceRef'], SourceFile=r['SourceFile'])
            for r in rows if not r['Ref'].startswith('LAO_') and re.search('[A-Za-z]', r['SourceWord'])]


def draft_review(rows: list[dict]) -> list[dict]:
    """Keep filled but uncertain glosses and every transliteration reviewable."""
    counts, first_refs = Counter(), {}
    for row in rows:
        status = row['GlossStatus']
        if row['OETGlossWords'] and ('candidate' in status or status.startswith('name-') or status in {'draft-alternatives', 'latin-editorial-draft'}):
            key = (row['SourceWord'], row['OETGlossWords'], status)
            counts[key] += 1
            first_refs.setdefault(key, row['Ref'])
    return [dict(SourceWord=word, Gloss=gloss, Status=status, Occurrences=count, FirstRef=first_refs[(word, gloss, status)])
            for (word, gloss, status), count in counts.most_common()]


def spelling_inputs(editor: Path, folder: Path) -> dict:
    """Validate the spelling-only contract before handing files to the editor."""
    control = tomllib.loads((folder / EDITOR_CONTROL).read_text(encoding='utf-8'))
    expected = dict(inputFolder='input', outputFolder='output',
                    inputFilenameTemplate='BBB_gloss.ESFM', outputFilenameTemplate='OET-LV_BBB.ESFM',
                    clearOutputFolder=False, createOutputFolder=True, insertSBEditorRemLine=False,
                    handleESFMWordNumbers=True, applyOrder='AllTablesFirst',
                    commandTables={'changeFromUSSpelling': SPELLING_TABLE})
    if any(control.get(key) != value for key, value in expected.items()):
        raise ValueError('DC spelling control must retain its staging paths, templates, and spelling-only table')
    table = (folder / SPELLING_TABLE).read_text(encoding='utf-8')
    header = 'Tags IBooks EBooks IMarkers EMarkers IRefs ERefs PreText SCase Search PostText RCase Replace Name Comment'.split()
    lines = [line for line in table.splitlines() if line and not line.startswith('#')]
    if not lines or lines[0].split('\t') != header:
        raise ValueError('Unexpected DC spelling command-table header')
    for line in lines[1:]:
        fields = line.split('\t')
        if (len(fields) != 15 or fields[3] != 'v,ip'
                or any(fields[i] for i in (0, 1, 2, 4, 5, 6, 7, 8, 10, 11))
                or not all(re.fullmatch('[A-Za-z]+', fields[i]) for i in (9, 12))):
            raise ValueError('DC spelling rules must be literal English letter substitutions on v,ip lines')
    if not editor.is_file():
        raise ValueError(f'Missing ScriptedBibleEditor: {editor}; run make -C scripts LV_DC to build it')
    return dict(editor='ScriptedBibleEditor', editor_sha256=hashlib.sha256(editor.read_bytes()).hexdigest(),
                control_sha256=hashlib.sha256((folder / EDITOR_CONTROL).read_bytes()).hexdigest(),
                table=SPELLING_TABLE, table_sha256=hashlib.sha256((folder / SPELLING_TABLE).read_bytes()).hexdigest(),
                rules=len(lines) - 1)


def run_spelling_editor(rendered: dict[str, str], rows: list[dict], editor: Path, folder: Path) -> dict[str, str]:
    """Run the actual OT/NT editor, without exposing final files to partial edits."""
    spelling_inputs(editor, folder)
    with tempfile.TemporaryDirectory(prefix='oet-dc-spelling-') as temporary:
        staging = Path(temporary)
        for name in (EDITOR_CONTROL, SPELLING_TABLE):
            (staging / name).write_bytes((folder / name).read_bytes())
        (staging / 'input').mkdir()
        (staging / 'output').mkdir()
        for book, text in rendered.items():
            (staging / 'input' / f'{book}_gloss.ESFM').write_text(text, encoding='utf-8')
            # The Rust editor deliberately emits only changed books.
            (staging / 'output' / f'OET-LV_{book}.ESFM').write_text(text, encoding='utf-8')
        (staging / 'input' / TABLE).write_text(tsv_text(FIELDS, rows), encoding='utf-8')
        result = subprocess.run([str(editor.resolve()), str(staging / EDITOR_CONTROL), '--silent', '--errors'],
                                capture_output=True, text=True)
        if result.returncode:
            raise ValueError(f'ScriptedBibleEditor failed ({result.returncode}): {result.stderr[-2000:]}')
        return {book: (staging / 'output' / f'OET-LV_{book}.ESFM').read_text(encoding='utf-8')
                for book in rendered}


def reconcile_spelling(rendered: dict[str, str], edited: dict[str, str], rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """Recover edited glosses using the unchanged word links and punctuation.

    Only English letter runs within an existing gloss may change. Source Greek,
    names, separators, links, verse labels, headers and word order must agree.
    This reads the editor's result; it does not reimplement its substitutions.
    """
    if set(rendered) != set(edited):
        raise ValueError('ScriptedBibleEditor book inventory changed')
    output = [dict(row) for row in rows]
    audit = []
    by_book = defaultdict(list)
    for number, row in enumerate(rows, 1):
        by_book[row['Ref'].split('_', 1)[0]].append((number, row))
    for book, original in rendered.items():
        revised = edited[book]
        if revised == original:
            continue
        old_pos = new_pos = 0
        for number, row in by_book[book]:
            word = render_word(row, number)
            start = original.find(word, old_pos)
            if start < 0:
                raise ValueError(f'Cannot locate rendered word: {row["Ref"]}')
            prefix = original[old_pos:start]
            if not revised.startswith(prefix, new_pos):
                raise ValueError(f'Spelling edit changed structure before {row["Ref"]}')
            new_pos += len(prefix)
            if revised.startswith(word, new_pos):
                new_pos += len(word)
            else:
                if not row['OETGlossWords'] or row['GlossStatus'].startswith('name-transliteration'):
                    raise ValueError(f'Spelling edit changed protected Greek/name at {row["Ref"]}')
                pattern = '([A-Za-z]+)'.join(re.escape(part) for part in re.split('[A-Za-z]+', word))
                match = re.compile(pattern).match(revised, new_pos)
                if not match:
                    raise ValueError(f'Spelling edit changed word links, separators or punctuation at {row["Ref"]}')
                letters = iter(match.groups())
                if len(match.groups()) != len(re.findall('[A-Za-z]+', row['OETGlossWords'])):
                    raise ValueError(f'Spelling edit outside English gloss at {row["Ref"]}')
                gloss = re.sub('[A-Za-z]+', lambda _: next(letters), row['OETGlossWords'])
                output[number - 1]['OETGlossWords'] = gloss
                output[number - 1]['GlossSource'] += '; spelling: ScriptedBibleEditor/' + SPELLING_TABLE
                audit.append(dict(Ref=row['Ref'], SourceWord=row['SourceWord'],
                                  BeforeGloss=row['OETGlossWords'], AfterGloss=gloss))
                new_pos = match.end()
            old_pos = start + len(word)
        if revised[new_pos:] != original[old_pos:]:
            raise ValueError(f'Spelling edit changed the end of {book}')
    return output, audit


def build(args) -> None:
    manifest = load_manifest(args.manifest)
    sources(manifest, args.cache)
    verses = load_verses(args.cache)
    rows = make_rows(verses, Lexicon.load(args.cache, args.name_aliases), read_overrides(args.overrides),
                     read_latin_glosses(args.latin_glosses))
    rendered = render_books(verses, rows)
    spelling = spelling_inputs(args.editor, args.spelling_dir)
    print('Applying the DC spelling table with ScriptedBibleEditor…', flush=True)
    edited = run_spelling_editor(rendered, rows, args.editor, args.spelling_dir)
    rows, spelling_changes = reconcile_spelling(rendered, edited, rows)
    rendered = render_books(verses, rows)
    if rendered != edited:
        raise ValueError('Edited ESFM and synchronised DC word table disagree')
    spelling['changed_words'] = len(spelling_changes)
    spelling['changed_books'] = len({row['Ref'].split('_', 1)[0] for row in spelling_changes})
    differences = audit_rv(verses, args.rv_dir)
    per_book = {}
    for book in BOOKS:
        selected = [r for r in rows if r['Ref'].startswith(book + '_')]
        glossed = sum(bool(r['OETGlossWords']) for r in selected)
        per_book[book] = dict(words=len(selected), glossed=glossed, unresolved=len(selected) - glossed,
                              source_language=BOOK_LANGUAGES.get(book, 'grc'),
                              draft_coverage_percent=round(100 * glossed / len(selected), 2),
                              statuses=dict(Counter(r['GlossStatus'] for r in selected)),
                              chapters=len({v.chapter for v in verses[book] if v.chapter}),
                              verse_segments=sum(v.chapter != 0 for v in verses[book]),
                              prologue_segments=sum(v.chapter == 0 for v in verses[book]))
    report = dict(schema_version=2, status='lexical/editorial draft; not a completed translation',
                  source_manifest_sha256=hashlib.sha256(args.manifest.read_bytes()).hexdigest(),
                  overrides_sha256=hashlib.sha256(args.overrides.read_bytes()).hexdigest(),
                  name_aliases_sha256=hashlib.sha256(args.name_aliases.read_bytes()).hexdigest(),
                  latin_glosses_sha256=hashlib.sha256(args.latin_glosses.read_bytes()).hexdigest(),
                  transliteration=transliteration_info(),
                  spelling=spelling,
                  books=per_book, words=len(rows), glossed=sum(bool(r['OETGlossWords']) for r in rows),
                  statuses=dict(Counter(r['GlossStatus'] for r in rows)),
                  unsupported_books={'LES': 'No complete Greek source in Brenton. English 2 Esdras (Latin 4 Esdras) needs a separately selected witness and glossing pipeline; LXX Esdras B is Ezra-Nehemiah, not this book.'},
                  rv_label_differences=len(differences),
                  source_review_tokens=len(source_review(rows)),
                  limitations=['Lexical glosses do not supply inflection, syntax, or contextual sense.',
                               'TAGNT form analyses are candidates transferred from NT forms, not DC morphology annotations.',
                               'Unaccented matches are explicitly marked candidates, not verified lemmatisation.',
                               'Names use the NT Greek transliterator on the source form; inferred name endings remain candidates, without assigning contextual morphology or person identity.',
                               'Draft coverage includes transliterations and slash-separated dictionary alternatives, not just single lexical glosses.',
                               'Brenton source spelling and verse labels are not silently corrected.',
                               'PSS/ODE use an unreviewed Swete/First1KGreek transcription, with visible OCR errors retained.',
                               'ODE keeps Swete order: IV(a)/IV(b) use chapter 4 with a/b suffixes; XIV uses 47 XML lines as local verse segments, not Rahlfs references or printed line numbers.',
                               'LAO uses Lightfoot Latin and original OET occurrence glosses requiring human review, not Greek lexical data. Lemma, Morphology and LexiconGloss are deliberately empty for Latin.',
                               'LAO 16/17 split Lightfoot 16 into source references 16a/16b without changing words; verse 13 retains his editorial [reliquum]. Verse 5 has difficult Latin syntax.',
                               'Equal RV/source verse labels do not prove content alignment.',
                               'Word numbers are 1-based data rows, excluding the header, and rebuild with the complete fixed book order.'],
                  source_files=manifest['files'])
    table = tsv_text(FIELDS, rows)
    unresolved = [dict(Ref=r['Ref'], SourceWord=r['SourceWord'], Status=r['GlossStatus'], Candidates=r['Candidates']) for r in rows if not r['OETGlossWords']]
    frequency = Counter((r['SourceWord'], r['GlossStatus']) for r in rows if not r['OETGlossWords'])
    first_refs = {}
    for r in unresolved:
        first_refs.setdefault((r['SourceWord'], r['Status']), r['Ref'])
    review = [dict(SourceWord=word, Status=status, Occurrences=count, FirstRef=first_refs[(word, status)])
              for (word, status), count in frequency.most_common()]
    # All source parsing, rendering, and override validation precedes any writes.
    write_if_changed(args.intermediate / TABLE, table)
    write_if_changed(args.output / TABLE, table)
    for book, content in rendered.items():
        write_if_changed(args.output / f'OET-LV_{book}.ESFM', content)
    write_if_changed(args.output / 'build_report.json', json_text(report))
    write_if_changed(args.intermediate / 'unresolved_words.tsv', tsv_text(['Ref', 'SourceWord', 'Status', 'Candidates'], unresolved))
    write_if_changed(args.intermediate / 'review_by_frequency.tsv', tsv_text(['SourceWord', 'Status', 'Occurrences', 'FirstRef'], review))
    write_if_changed(args.intermediate / 'rv_verse_label_differences.tsv', tsv_text(['Book', 'Ref', 'Status'], differences))
    write_if_changed(args.intermediate / 'source_text_review.tsv', tsv_text(SOURCE_REVIEW_FIELDS, source_review(rows)))
    write_if_changed(args.intermediate / 'draft_gloss_review.tsv', tsv_text(DRAFT_REVIEW_FIELDS, draft_review(rows)))
    write_if_changed(args.intermediate / 'spelling_changes.tsv', tsv_text(SPELLING_REVIEW_FIELDS, spelling_changes))
    source_rows = [dict(Ref=f'{v.book}_{v.chapter}:{v.verse}', SourceRef=v.source_ref,
                        SourceFile=v.source_file, SourceText=v.text)
                   for items in verses.values() for v in items]
    write_if_changed(args.intermediate / 'source_verses.tsv', tsv_text(['Ref', 'SourceRef', 'SourceFile', 'SourceText'], source_rows))
    check(args)
    for book, summary in per_book.items():
        print(f"{book}: {summary['glossed']:,}/{summary['words']:,} words have draft glosses/names ({summary['draft_coverage_percent']}%)")
    print('LES: no output; requires a separately selected source witness and glossing pipeline.')


def check(args) -> None:
    sources(load_manifest(args.manifest), args.cache)
    with (args.output / TABLE).open(encoding='utf-8', newline='') as source:
        reader = csv.DictReader(source, delimiter='\t', quoting=csv.QUOTE_NONE)
        if reader.fieldnames != FIELDS:
            raise ValueError('Unexpected DC word table columns')
        rows = list(reader)
    refs = [r['Ref'] for r in rows]
    if len(refs) != len(set(refs)):
        raise ValueError('Duplicate DC word references')
    # Independently reconstruct every source verse, including all punctuation.
    by_verse = defaultdict(list)
    for row in rows:
        by_verse[row['Ref'].rsplit('w', 1)[0]].append(row)
    verses = load_verses(args.cache)
    expected_refs = set()
    for items in verses.values():
        for verse in items:
            key = f'{verse.book}_{verse.chapter}:{verse.verse}'
            expected_refs.add(key)
            selected = by_verse[key]
            if ''.join(r['Before'] + r['SourceWord'] + r['After'] for r in selected) != verse.text:
                raise ValueError(f'Source reconstruction failed: {key}')
            if [r['Ref'] for r in selected] != [f'{key}w{i}' for i in range(1, len(selected) + 1)]:
                raise ValueError(f'Non-sequential word references: {key}')
            if any(r['SourceRef'] != verse.source_ref or r['SourceFile'] != verse.source_file for r in selected):
                raise ValueError(f'Incorrect source provenance: {key}')
    if set(by_verse) != expected_refs:
        raise ValueError('Extra or missing verses in word table')
    for book, expected in render_books(verses, rows).items():
        text = (args.output / f'OET-LV_{book}.ESFM').read_text(encoding='utf-8')
        if text != expected:
            raise ValueError(f'ESFM does not match word table: {book}; save edits in gloss_overrides.tsv')
        actual = {int(n) for n in re.findall(r'¦(\d+)', text)}
        wanted = {i for i, r in enumerate(rows, 1) if r['Ref'].startswith(book + '_')}
        if actual != wanted:
            raise ValueError(f'Missing or incorrect ESFM word links: {book}')
    report = json.loads((args.output / 'build_report.json').read_text(encoding='utf-8'))
    if report['words'] != len(rows) or report['glossed'] != sum(bool(r['OETGlossWords']) for r in rows):
        raise ValueError('Coverage report does not match word table')
    if report.get('statuses') != dict(Counter(r['GlossStatus'] for r in rows)):
        raise ValueError('Gloss status report does not match word table')
    if (args.intermediate / TABLE).read_bytes() != (args.output / TABLE).read_bytes():
        raise ValueError('Intermediate and final DC word tables disagree')
    if set(report['books']) != set(verses) or any(
            report['books'][book]['chapters'] != len({v.chapter for v in items if v.chapter})
            for book, items in verses.items()):
        raise ValueError('Book/chapter inventory does not match source texts')
    if report['source_review_tokens'] != len(source_review(rows)):
        raise ValueError('Source transcription review count does not match word table')
    if (args.intermediate / 'source_text_review.tsv').read_text(encoding='utf-8') != tsv_text(SOURCE_REVIEW_FIELDS, source_review(rows)):
        raise ValueError('Source transcription review does not match word table')
    if (args.intermediate / 'draft_gloss_review.tsv').read_text(encoding='utf-8') != tsv_text(DRAFT_REVIEW_FIELDS, draft_review(rows)):
        raise ValueError('Draft gloss review does not match word table')
    if report['source_manifest_sha256'] != hashlib.sha256(args.manifest.read_bytes()).hexdigest() or report['overrides_sha256'] != hashlib.sha256(args.overrides.read_bytes()).hexdigest():
        raise ValueError('Outputs are stale: sources or overrides changed; rebuild LV_DC')
    if report.get('latin_glosses_sha256') != hashlib.sha256(args.latin_glosses.read_bytes()).hexdigest():
        raise ValueError('Outputs are stale: Latin occurrence glosses changed; rebuild LV_DC')
    if any(report['books'][book].get('source_language') != BOOK_LANGUAGES.get(book, 'grc') for book in verses):
        raise ValueError('Incorrect book source language in report')
    # Unlike inferred Greek lexical candidates, LAO has a complete editable
    # occurrence table: validate its source identities even on check-only runs.
    make_rows({'LAO': verses['LAO']}, Lexicon(), {}, read_latin_glosses(args.latin_glosses))
    if (report.get('name_aliases_sha256') != hashlib.sha256(args.name_aliases.read_bytes()).hexdigest()
            or report.get('transliteration') != transliteration_info()):
        raise ValueError('Outputs are stale: name recognition or NT transliterator changed; rebuild LV_DC')
    spelling = report.get('spelling', {})
    if any(spelling.get(key) != value for key, value in spelling_inputs(args.editor, args.spelling_dir).items()):
        raise ValueError('Outputs are stale: spelling table, control or ScriptedBibleEditor changed; rebuild LV_DC')
    with (args.intermediate / 'spelling_changes.tsv').open(encoding='utf-8', newline='') as source:
        reader = csv.DictReader(source, delimiter='\t', quoting=csv.QUOTE_NONE)
        if reader.fieldnames != SPELLING_REVIEW_FIELDS:
            raise ValueError('Unexpected spelling audit columns')
        changes = list(reader)
    indexed = {row['Ref']: row for row in rows}
    changed_refs = {row['Ref'] for row in changes}
    if (len(changed_refs) != len(changes) or spelling.get('changed_words') != len(changes)
            or spelling.get('changed_books') != len({ref.split('_', 1)[0] for ref in changed_refs})
            or changed_refs != {row['Ref'] for row in rows if '; spelling: ScriptedBibleEditor/' in row['GlossSource']}):
        raise ValueError('Spelling audit coverage does not match word table')
    for change in changes:
        row = indexed[change['Ref']]
        if (change['SourceWord'] != row['SourceWord'] or change['AfterGloss'] != row['OETGlossWords']
                or change['BeforeGloss'] == change['AfterGloss']):
            raise ValueError(f'Spelling audit does not match {change["Ref"]}')
    print(f'Checked {len(BOOKS)} DC ESFM files, {len(rows):,} source words, and all word-table links.')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['fetch', 'build', 'check'])
    for name, default in [('manifest', MANIFEST), ('cache', CACHE), ('intermediate', INTERMEDIATE),
                          ('output', OUTPUT), ('overrides', OVERRIDES), ('name-aliases', NAME_ALIASES), ('rv-dir', RV),
                          ('latin-glosses', LATIN_GLOSSES),
                          ('editor', EDITOR), ('spelling-dir', SPELLING_DIR)]:
        parser.add_argument('--' + name, type=Path, default=default)
    args = parser.parse_args()
    try:
        if args.command == 'fetch':
            sources(load_manifest(args.manifest), args.cache, download=True)
            print('All pinned DC source files are present and verified.')
        else:
            (build if args.command == 'build' else check)(args)
    except (ValueError, OSError, KeyError, ET.ParseError) as error:
        print(f'DC build failed: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
