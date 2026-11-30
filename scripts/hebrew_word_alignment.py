# SPDX-License-Identifier: MPL-2.0
"""2026-10-22: validate native OSHB identities before transferring Macula data.

Both Hebrew inputs use original versification. Word numbers can differ around
ketiv/qere readings; they are not cross-source identities. Keep vowel points,
morpheme boundaries and morphology when checking a claimed OSHB ID.
"""
from collections import defaultdict
from functools import lru_cache
import logging
import re

from ot_gloss_fallbacks import normalise_hebrew as _normalise_hebrew
from word_sequence_alignment import certain_matches

normalise_hebrew = lru_cache(maxsize=32768)(_normalise_hebrew)

PART_REF = re.compile(r'([A-Z0-9]{3}_\d+:\d+)w\d+([a-z]?)$')


def compatible_morphology(first, second):
    # OSHB distinguishes the article on a preposition where Macula uses R.
    return first == second or (first, second) in (('Rd', 'R'), ('R', 'Rd'))


def same_morpheme(macula, oshb):
    """Check verse, complete pointed spelling and morphology, including ketiv."""
    source, target = PART_REF.fullmatch(macula['FGRef']), PART_REF.fullmatch(oshb['Ref'])
    return bool(source and target and source[1] == target[1]
                and source[2] == target[2]
                and macula['RowType'] == oshb['RowType'].removesuffix('K')
                and normalise_hebrew(macula['WordOrMorpheme']) == normalise_hebrew(oshb['NoCantillations'])
                and compatible_morphology(macula['Morphology'], oshb['Morphology']))


def matched_morphemes(macula_rows, oshb_rows):
    """Return source index -> target index, never reusing an OSHB occurrence.

    Validate nonempty imported IDs instead of silently replacing a bad ID with
    a nearby word. For an absent ID, accept only reciprocal unique matches in
    the same verse, with spelling, morphology and morpheme suffix agreement.
    """
    by_id, candidates = defaultdict(list), defaultdict(list)
    for n, row in enumerate(oshb_rows):
        match = PART_REF.fullmatch(row['Ref'])
        if not match:
            continue
        if row['OSHBid']:
            by_id[row['OSHBid']].append(n)
        candidates[match[1], match[2], normalise_hebrew(row['NoCantillations'])].append(n)
    proposals, claimants = {}, defaultdict(list)
    for n, row in enumerate(macula_rows):
        match = PART_REF.fullmatch(row['FGRef'])
        if not match:
            raise ValueError(f"Macula: invalid native morpheme reference {row['FGRef']!r}")
        indexes = (by_id[row['OSHBid']] if row.get('OSHBid') else
                   candidates[match[1], match[2], normalise_hebrew(row['WordOrMorpheme'])])
        compatible = [i for i in indexes if same_morpheme(row, oshb_rows[i])]
        if len(compatible) == 1:
            proposals[n] = compatible[0]
            claimants[compatible[0]].append(n)
    return {n:i for n,i in proposals.items() if len(claimants[i]) == 1}


def matched_word_groups(macula_rows, oshb_words):
    """Return target row index -> complete Macula word parts with verified IDs.

    Never join w1 to w10, consume the following word's final morpheme, or shift
    the remainder of a verse after a ketiv. Incomplete, conflicting or ambiguous
    groups remain unassigned. No qere morphology is attached to a ketiv.
    """
    groups = defaultdict(list)
    for row in macula_rows:
        match = PART_REF.fullmatch(row['FGRef'])
        if not match:
            raise ValueError(f"Macula: invalid native word reference {row['FGRef']!r}")
        word_ref = row['FGRef'][:-1] if match[2] else row['FGRef']
        groups[word_ref].append(row)
    by_id = defaultdict(list)
    for ref, parts in groups.items():
        suffixes = ''.join(PART_REF.fullmatch(r['FGRef'])[2] for r in parts)
        if not ((len(parts) == 1 and not suffixes and 'w' in parts[0]['RowType'])
                or (len(parts) > 1 and suffixes == 'abcdefghijklmnopqrstuvwxyz'[:len(parts)]
                    and all('m' in r['RowType'] for r in parts[:-1]) and 'M' in parts[-1]['RowType'])):
            logging.warning('Incomplete Macula word group %s; leaving metadata unassigned', ref)
            continue
        # OSHB word IDs have five characters; their morphemes append a..z.
        identifiers = [r['OSHBid'] for r in parts]
        word_id = identifiers[0][:5]
        expected = [word_id+s for s in suffixes] if suffixes else [word_id]
        if len(word_id) == 5 and identifiers == expected:
            by_id[word_id].append(parts)
    matches, claimed = {}, defaultdict(list)
    for n, row in enumerate(oshb_words):
        if not PART_REF.fullmatch(row['Ref']):
            continue  # Notes and separators have no word metadata.
        parts_list = by_id[row['OSHBid']]
        compatible = []
        for parts in parts_list:
            if row['Ref'].split('w')[0] != parts[0]['FGRef'].split('w')[0]:
                continue
            words = row['NoCantillations'].split(',')
            morphology = row['Morphology'].split(',')
            # LemmaRowList must continue to correspond to MorphemeRowList.
            if len(parts) != len(words) or len(parts) != len(morphology) or len(parts) != len(row['MorphemeRowList'].split(',')):
                continue
            if all(normalise_hebrew(p['WordOrMorpheme']) == normalise_hebrew(w)
                   and compatible_morphology(p['Morphology'], m)
                   for p,w,m in zip(parts, words, morphology)):
                compatible.append(parts)
        if len(compatible) == 1:
            matches[n] = compatible[0]
            claimed[compatible[0][0]['FGRef']].append(n)
    return {n:parts for n,parts in matches.items() if len(claimed[parts[0]['FGRef']]) == 1}


#=== Ketiv/qere bridge (2026-11-30) =========================================
# Macula follows the qere; the OSHB text is the ketiv, with each qere kept only
# as a 'variant note' after its ketiv. Parse those notes into synthetic qere
# rows so Macula can be matched to them, then map a match back to the ketiv
# only when both are spellings of the same word.

QERE_WORD = re.compile(r"'([^']+)': lemma=(.*?) (?:n=\S+ )?morph=([HA])(\S+) id=(\w+)")
WORD_REF = re.compile(r'([A-Z0-9]{3}_\d+:\d+)w(\d+)[a-z]?$')
QERE_WORD_NUMBER = 900  # Synthetic qere word numbers start above any real verse length.


def parse_qere_note(text):
    """Return the qere words in an OSHB variant note (none for ketiv-only notes)."""
    if '(x-qere)' not in text:
        return []
    return [dict(parts=word.split('/'), lemmas=[l.replace(' ', '') for l in lemma.split('/')],
                 language=language, morphology=morph.split('/'), id=identifier)
            for word, lemma, language, morph, identifier in QERE_WORD.findall(text)]


def ketiv_qere_groups(rows, text_field):
    """Yield (ketiv word groups, qere words) for each OSHB qere note.

    Each ketiv group lists the row indexes of one ketiv word (one row in the
    word table; one row per morpheme in the morpheme table). Only the K rows
    immediately before the note in the same verse are its ketiv.
    """
    for n, row in enumerate(rows):
        if row['RowType'] != 'variant note':
            continue
        qere = parse_qere_note(row[text_field])
        if not qere:
            continue
        groups, i = {}, n - 1
        while i >= 0 and rows[i]['RowType'] == 'seg':
            i -= 1
        while i >= 0 and 'K' in rows[i]['RowType'] and rows[i]['Ref'].startswith(row['Ref'] + 'w'):
            groups.setdefault(WORD_REF.fullmatch(rows[i]['Ref'])[2], []).insert(0, i)
            i -= 1
        yield [groups[k] for k in reversed(groups)], qere


def same_lexeme(ketiv_strongs, qere):
    """True when a one-word ketiv and qere have the same morphemes by lexeme.

    Same morpheme count and the same Strong's number for every part (suffixes
    have none). The grammar may still differ (e.g. singular ketiv, plural
    qere), but the word fills the same place in the clause.
    """
    count = len(qere['parts'])
    lemmas = qere['lemmas'] + [''] * (count - len(qere['lemmas']))
    return (len(ketiv_strongs) == count == len(lemmas)
            and all(k.replace(' ', '') == q for k, q in zip(ketiv_strongs, lemmas)))


def same_word_spelled_differently(ketiv_strongs, ketiv_morphology, qere):
    """True when a one-word ketiv and qere differ only in spelling.

    same_lexeme() plus compatible morphology for every part. Then the qere's
    glosses and lemmas also describe the ketiv; otherwise they may not.
    """
    return (same_lexeme(ketiv_strongs, qere) and len(ketiv_morphology) == len(qere['morphology'])
            and all(compatible_morphology(k, q) for k, q in zip(ketiv_morphology, qere['morphology'])))


def with_qere_rows(rows, *, words=False, same_lexeme_only=False):
    """Return (targets, origin) with synthetic qere rows replacing ketiv rows.

    targets keeps every other row in order and puts the qere rows where the
    ketiv was, so sequence alignment sees the text Macula follows.
    origin[i] is the original row index for target i: for a qere row, the
    matching ketiv row when same_word_spelled_differently() holds, else None.
    With same_lexeme_only=True the ketiv only needs same_lexeme(); use that
    for syntax data such as Role and Nesting, never for glosses or lemmas.
    With words=True rows are word-table rows (comma-joined morphemes);
    otherwise they are morpheme-table rows.
    """
    text_field = 'Word' if words else 'WordOrMorpheme'
    replacements, counter = {}, QERE_WORD_NUMBER
    for ketiv, qere in ketiv_qere_groups(rows, text_field):
        position = ketiv[0][0] if ketiv else None
        verse = rows[position]['Ref'].split('w')[0] if ketiv else None
        if position is None:
            continue  # A qere with no written ketiv has no word to receive data.
        equivalent = None
        if len(ketiv) == len(qere) == 1:
            k = [rows[i] for i in ketiv[0]]
            strongs = k[0]['Strongs'].split(',') if words else [r['Strongs'] for r in k]
            morphology = k[0]['Morphology'].split(',') if words else [r['Morphology'] for r in k]
            if (same_lexeme(strongs, qere[0]) if same_lexeme_only
                    else same_word_spelled_differently(strongs, morphology, qere[0])):
                equivalent = ketiv[0]
        synthetic = []
        for word in qere:
            ref, counter = f"{verse}w{counter}", counter + 1
            prefix = 'A' if word['language'] == 'A' else ''
            if words:
                synthetic.append((dict(Ref=ref, OSHBid=word['id'], RowType=prefix + 'w',
                    NoCantillations=','.join(word['parts']), Morphology=','.join(word['morphology']),
                    MorphemeRowList=','.join('' for _ in word['parts'])),
                    equivalent[0] if equivalent else None))
                continue
            single = len(word['parts']) == 1
            for p, (part, morph) in enumerate(zip(word['parts'], word['morphology'], strict=True)):
                letter = '' if single else 'abcdefghij'[p]
                kind = 'w' if single else 'M' if p == len(word['parts']) - 1 else 'm'
                synthetic.append((dict(Ref=ref + letter, OSHBid=word['id'] + letter,
                    RowType=prefix + kind, WordOrMorpheme=part, NoCantillations=part, Morphology=morph),
                    equivalent[p] if equivalent else None))
        for group in ketiv:
            for i in group:
                replacements[i] = []
        replacements[position] = synthetic
    targets, origin = [], []
    for n, row in enumerate(rows):
        for new_row, source in replacements.get(n, [(row, n)]):
            targets.append(new_row)
            origin.append(source)
    return targets, origin


def align_morphemes_by_verse(macula_rows, oshb_rows):
    """Assign IDs before import using complete-word sequences in native org verses.

    Unlike an offset search, insertion/deletion alignment cannot drift into the
    next verse. Ketiv spelling/morphology is checked like every other word;
    qere substitutions require a separate explicit note policy.
    """
    def groups(rows, field):
        words = defaultdict(list)
        seen = set()
        for n, row in enumerate(rows):
            match = PART_REF.fullmatch(row[field])
            if not match:
                if field == 'Ref':
                    continue  # OSHB notes and punctuation.
                raise ValueError(f"Macula: invalid native reference {row[field]!r}")
            if row[field] in seen:
                raise ValueError(f"Duplicate native word/morpheme reference {row[field]}")
            seen.add(row[field])
            word_ref = row[field][:-1] if match[2] else row[field]
            words[word_ref].append(n)
        verses = defaultdict(list)
        for ref, indexes in words.items():
            suffixes = ''.join(PART_REF.fullmatch(rows[n][field])[2] for n in indexes)
            if ((len(indexes) == 1 and not suffixes and 'w' in rows[indexes[0]]['RowType'])
                    or (len(indexes) > 1 and suffixes == 'abcdefghijklmnopqrstuvwxyz'[:len(indexes)]
                        and all('m' in rows[n]['RowType'] for n in indexes[:-1])
                        and 'M' in rows[indexes[-1]]['RowType'])):
                verses[ref.split('w')[0]].append(indexes)
        return verses
    source, target = groups(macula_rows, 'FGRef'), groups(oshb_rows, 'Ref')
    matches = {}
    for verse, source_groups in source.items():
        target_groups = target.get(verse, [])
        matrix = [[1 if len(sg) == len(tg) and all(same_morpheme(macula_rows[s], oshb_rows[t])
                         for s,t in zip(sg,tg)) else None for tg in target_groups] for sg in source_groups]
        for s,t in certain_matches(matrix).items():
            matches.update(zip(source_groups[s],target_groups[t]))
    return matches
