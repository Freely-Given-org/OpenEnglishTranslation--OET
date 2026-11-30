# SPDX-License-Identifier: MPL-2.0
"""Reorder complete Macula subject phrases through verified OSHB identities.

Nesting contains rule paths, not unique tree IDs. Match adjacent constituents
of the same clause, within one verse; never collect all rows with a shared
path. Keep complete Hebrew words together, including articles and suffixes.
Only GlossOrder, sentence capitalisation (S), and GlossInsert are changed.
"""
from collections import Counter
import re
from itertools import groupby

from hebrew_word_alignment import PART_REF, matched_morphemes


# Clause constituents that may stand between a verb and its subject. Macula
# rule names end with the role, e.g. Np2O, Adjp2O, Pp2PP, NP2PP, Np2ADV, Np2O2.
BETWEEN_ROLES = frozenset(('O', 'O2', 'PP', 'ADV'))
BETWEEN_RULE_ENDINGS = tuple('2' + role for role in BETWEEN_ROLES)


def _word_ref(row):
    ref = row['FGRef']
    match = PART_REF.fullmatch(ref)
    return ref[:-1] if match and match[2] else ref


def _word_spans(rows):
    """Index complete words; incomplete morpheme groups cannot be moved."""
    spans = {}
    for _, items in groupby(enumerate(rows), lambda item: _word_ref(item[1])):
        group = list(items)
        parts = [r for _, r in group]
        suffixes = ''.join(PART_REF.fullmatch(r['FGRef'])[2] for r in parts)
        if ((len(parts) == 1 and not suffixes and 'w' in parts[0]['RowType'])
                or (len(parts) > 1 and suffixes == 'abcdefghijklmnopqrstuvwxyz'[:len(parts)]
                    and all('m' in r['RowType'] for r in parts[:-1])
                    and 'M' in parts[-1]['RowType'])):
            span = (group[0][0], group[-1][0] + 1)
            spans.update((i, span) for i, _ in group)
    return spans


def reorder_subject_phrases(oshb_rows, macula_rows):
    """Mutate gloss metadata in place and return counts by VS/VOS/VXS pattern.

    Use Np2S at the predicate's clause depth, so construct chains, determiners,
    appositions, coordinated nouns and embedded modifiers travel as a unit.
    The subject may follow the verb directly (VS), after an object (VOS), or
    after any run of object, prepositional and adverbial constituents (VXS,
    e.g. 'and he said to him YHWH'); those constituents stay after the verb.
    The verb word may end with pronoun suffixes (e.g. an object 'him').
    Leave missing/ambiguous alignments, partial words, copulas, existing manual
    orders/inserts and unrecognised clause constituents alone.

    For a prefixed verb, subjects sort before the whole verb word and each subject
    word gets GlossInsert='_'. The ESFM exporter places that buffered phrase
    between the verb's prefix and stem, preserving e.g. 'And ... he_said'.
    """
    matches = matched_morphemes(macula_rows, oshb_rows)
    spans = _word_spans(macula_rows)
    counts = Counter()
    for v, verb in enumerate(macula_rows):
        path = tuple(verb['Nesting'].split('/'))
        if (verb['PartOfSpeech'] != 'v' or len(path) < 3
                or path[-2:] != ('Vp2V', 'V2VP')
                or verb['EnglishGloss'] in ('be', 'was', 'there_was')):
            continue
        roles = path[-3].split('=')[-1].split('-')
        if roles.count('V') != 1:
            continue
        following = roles[roles.index('V') + 1:]
        if 'S' not in following:
            continue
        between = following[:following.index('S')]
        if any(role not in BETWEEN_ROLES for role in between):
            continue
        pattern = 'VS' if not between else 'VOS' if between == ['O'] else 'VXS'
        if v not in spans or any(not macula_rows[i]['Morphology'].startswith('Sp')
                                 for i in range(v + 1, spans[v][1])):
            continue  # Only pronoun suffixes may follow the verb stem in its word.
        start, verb_end = spans[v]
        # The supported insertion point is immediately before the verb stem.
        if v - start > 2:
            continue
        clause = path[:-2]
        verse = verb['FGRef'].split('w')[0]

        def end_of_phrase(begin, rule):
            prefix = clause + (rule,)
            end = begin
            while end < len(macula_rows):
                row = macula_rows[end]
                if tuple(row['Nesting'].split('/'))[:len(prefix)] != prefix:
                    break
                if row['FGRef'].split('w')[0] != verse:
                    # Do not move a truncated phrase across a verse boundary.
                    return None
                end += 1
            if (end == begin or begin not in spans or end - 1 not in spans
                    or spans[begin][0] != begin or spans[end - 1][1] != end):
                return None
            return end

        # A suffix on the verb is a clause constituent of its own: usually an
        # object (Np2O), which stays with the verb. A suffix subject (an
        # infinitive's 'he', Np2S) cannot be moved out of its word.
        suffix_rules = []
        for i in range(v + 1, verb_end):
            rule = tuple(macula_rows[i]['Nesting'].split('/'))
            rule = rule[len(clause)] if len(rule) > len(clause) and rule[:len(clause)] == clause else ''
            if not rule.endswith(BETWEEN_RULE_ENDINGS):
                break
            if rule not in suffix_rules:
                suffix_rules.append(rule)
        else:
            rule = None
        if rule is not None:
            continue
        subject_start, skipped = verb_end, len(suffix_rules)
        while subject_start is not None and subject_start < len(macula_rows):
            # Skip whole constituents (Np2O, Pp2PP, Np2ADV, ...) up to the subject.
            rule = tuple(macula_rows[subject_start]['Nesting'].split('/'))
            if len(rule) <= len(clause) or rule[:len(clause)] != clause:
                subject_start = None
            elif rule[len(clause)] == 'Np2S':
                break
            elif rule[len(clause)].endswith(BETWEEN_RULE_ENDINGS):
                subject_start = end_of_phrase(subject_start, rule[len(clause)])
                skipped += 1
            else:
                subject_start = None
        # Adjacent constituents with the same rule (e.g. PP PP) form one run.
        if (subject_start is None or subject_start >= len(macula_rows)
                or bool(skipped) != bool(between) or skipped > len(between)):
            continue
        if re.fullmatch(r'[NA][a-z]+c', macula_rows[subject_start - 1]['Morphology']):
            # A construct noun needs the following noun: Macula sometimes splits
            # 'by the spirit of YHWH' into a PP and a subject.
            continue
        end = end_of_phrase(subject_start, 'Np2S')
        if end is None or any(i not in matches or i not in spans for i in range(start, end)):
            continue
        target_indexes = [matches[i] for i in range(start, end)]
        if target_indexes != sorted(target_indexes):
            continue
        # Maqqef separators have no English output. Other gaps (including
        # unmatched ketiv/qere words and notes) make the proposed move unsafe.
        selected = set(target_indexes)
        if any(i not in selected and not (oshb_rows[i]['RowType'] == 'seg'
                   and oshb_rows[i]['Morphology'] == 'x-maqqef'
                   and not oshb_rows[i]['GlossPunctuation'])
               for i in range(target_indexes[0], target_indexes[-1] + 1)):
            continue
        rows = [oshb_rows[i] for i in target_indexes]
        if any(r['Ref'].split('w')[0] != verse for r in rows):
            continue
        if any(not (r['ContextualMorphemeGloss'] or r['MorphemeGloss']).strip(' ,_=?~')
               for r in rows[:v - start]):
            # E.g. an interrogative prefix glossed only '?' disappears during
            # export, leaving no visible morpheme boundary for an insertion.
            continue
        orders = [r['GlossOrder'] for r in rows]
        numbers = [int(order) for order in orders]
        # A clause inside a subject that an earlier verb has already buffered
        # (every word flagged '_') can still be reordered when its own verb has
        # no prefix: only GlossOrder changes, and the words stay buffered.
        buffered = start == v and all(oshb_rows[matches[i]]['GlossInsert'] == '_'
                                      for i in range(start, end) if spans[i][0] == i)
        if (numbers != sorted(set(numbers))
                or (any(r['GlossInsert'] for r in rows) and not buffered)
                or any('S' in r['GlossCapitalisation'] for r in rows[v - start + 1:])):
            continue
        subjects = [oshb_rows[matches[i]] for i in range(subject_start, end)]
        before_subject = [oshb_rows[matches[i]] for i in range(start, subject_start)]
        for row, order in zip(subjects + before_subject, orders):
            row['GlossOrder'] = order
        if start < v:
            for i in range(subject_start, end):
                if spans[i][0] == i:
                    oshb_rows[matches[i]]['GlossInsert'] = '_'
        else:
            # S belongs to the sentence position; other flags and intrinsic
            # capitals (God, Bāⱱel, I, etc.) belong to their original word.
            first = before_subject[0]
            if 'S' in first['GlossCapitalisation']:
                first['GlossCapitalisation'] = first['GlossCapitalisation'].replace('S', '')
                subjects[0]['GlossCapitalisation'] += 'S'
        counts[pattern] += 1
        if len({_word_ref(macula_rows[i]) for i in range(subject_start, end)}) > 1:
            counts['multiword_subjects'] += 1
    return counts


def mark_infinitive_subject_suffixes(oshb_rows, macula_rows):
    """Flag a word whose infinitive has a subject suffix (GlossInsert='<' on its
    first morpheme) and return the count.

    Macula marks e.g. 'after returned÷he' (Np2S on the verb's own suffix). The
    ESFM exporter moves such a pronoun before the verb stem when the gloss pieces
    line up with the morphemes ('after he÷returned'). Run after
    reorder_subject_phrases, so a word buffered there ('_') is never also flagged.
    """
    matches = matched_morphemes(macula_rows, oshb_rows)
    spans = _word_spans(macula_rows)
    count = 0
    for v, verb in enumerate(macula_rows[:-1]):
        path = tuple(verb['Nesting'].split('/'))
        if (verb['PartOfSpeech'] != 'v' or path[-2:] != ('Vp2V', 'V2VP')
                or not re.fullmatch(r'V.c', verb['Morphology'])
                or v not in spans or spans[v][1] != v + 2):
            continue
        suffix = macula_rows[v + 1]
        rule = tuple(suffix['Nesting'].split('/'))
        clause = path[:-2]
        if (not suffix['Morphology'].startswith('Sp') or rule[:len(clause)] != clause
                or len(rule) <= len(clause) or rule[len(clause)] != 'Np2S'):
            continue
        word = range(spans[v][0], spans[v][1])
        if any(i not in matches for i in word):
            continue
        targets = [matches[i] for i in word]
        if targets != list(range(targets[0], targets[0] + len(targets))):
            continue
        if any(oshb_rows[i]['GlossInsert'] for i in targets):
            continue
        # Word-level fields come from a word's non-final morphemes.
        oshb_rows[targets[0]]['GlossInsert'] = '<'
        count += 1
    return count
