#!/usr/bin/env -S uv run
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: MPL-2.0
#
# join_OET-RV_multi_source_word_numbers.py
#
# One-off (re-runnable) script to mark OET-RV words that translate SEVERAL
#   source words with '+'-joined word numbers, e.g., 'Israelis¦25551+25552'
#   for בְּנֵי יִשְׂרָאֵל, 'never¦116249+116250' for οὐ μή.
#
# Rule A: an extra number parked on a preceding 'the/of/a/an', e.g.,
#   'the¦25551 Israelis¦25552' -> 'the Israelis¦25551+25552'
#   (only construct בְּנֵי/בֵּית/אִישׁ + Israeli(s)/Levite(s), and אֶרֶץ + place name).
# Rule B: a known idiom whose other (adjacent) source word is untagged, e.g.,
#   'angry¦193979' (וַיִּחַר אַף) -> 'angry¦193977+193979'.
# Lines that seem to translate the other source word separately are skipped,
#   as are \rem and \zalt_… lines and deuterocanonical books.
#
# Run without arguments for a dry run; with --apply to rewrite the ESFM files
#   (bumping the \id version unless it's already bumped relative to git HEAD).
#
# CHANGELOG:
#   2026-12-08 v1.0.0 Created (converted 316 links in 33 books)
#   2026-12-15 v1.0.1 Count Aramaic (RowType 'A') rows as words, so DAN 2–7, EZR 4–7, JER 10:11 aren't skipped
import re, glob, os, sys, collections
D=os.path.join(os.path.dirname(os.path.abspath(__file__)),'../translatedTexts/ReadersVersion')
APPLY='--apply' in sys.argv
NTB='MAT MRK LUK JHN ACT ROM CO1 CO2 GAL EPH PHP COL TH1 TH2 TI1 TI2 TIT PHM HEB JAM PE1 PE2 JN1 JN2 JN3 JDE REV'.split()
DCB=set('TOB JDT ESG WIS SIR BAR LJE MA1 MA2 MA3 MA4 ES1 ES2 MAN PS2 LAO DAG GES LES DNG PAZ SUS BEL'.split())
def load(fn, nt):
    rows={}
    with open(os.path.join(D,fn),encoding='utf-8') as f:
        next(f)
        for i,l in enumerate(f,1):
            c=l.rstrip('\n').split('\t')
            if nt: rows[i]=dict(ref=c[0].split('w')[0], word=c[1], lemma=c[3], morph=c[9], isword='w' in c[0] and c[7]=='X') # Only words in the SR GNT text
            else:  rows[i]=dict(ref=c[0].split('w')[0], word=c[6], lemma=c[7].replace(',',''), morph=c[5], isword=c[1] in ('','A') and 'w' in c[0]) # RowType A = Aramaic word (K/AK ketiv rows are skipped)
    return rows
NT=load('OET-LV_NT_word_table.tsv',True); OT=load('OET-LV_OT_word_table.tsv',False)
def cons(s): return re.sub(r'[֑-ׇ]','',s)
def adjacent(t,a,b):
    """True if source words a<b are neighbours in the same verse (skipping maqqef/note rows)."""
    if a>b: a,b=b,a
    if t[a]['ref']!=t[b]['ref']: return False
    return all(not t[k]['isword'] for k in range(a+1,b))
def plain_noun(t,n,nt):
    """Source word is a bare noun/adjective (no prefixed preposition/conjunction/article)."""
    if nt: return t[n]['morph'] in ('N','A') and False  # NT parked cases are few: leave for manual review
    ms=t[n]['morph'].split(',')
    return len(ms)>=1 and ms[0][:1] in ('N','A') and all(m[:1]=='S' for m in ms[1:])
# Rule set B: an RV word whose neighbouring source word is untagged and forms a known idiom with it
IDIOMS=[ # (testament, RV word regex, lemma test on (first,second) source words, untagged-English words that would show the other word IS translated)
 ('OT',r'Israelis?|Israelites?',lambda a,b: cons(a['lemma']) in ('בני','בית') and cons(b['lemma'])=='ישראל', r'\b(Yisrael|Israel|sons|descendants|children|people|family|house|household)\b'),
 ('OT',r'temple',               lambda a,b: cons(a['lemma'])=='בית' and cons(b['lemma']) in ('יהוה','האלהים','אלהים'), r'\b(Yahweh|God|god)\b'),
 ('OT',r'angry|furious',  lambda a,b: cons(a['lemma']).endswith('יחר') and cons(b['lemma'])=='אף', r'\bnose'),
 ('NT',r"never|won't|can't|wouldn't|didn't|don't|certainly|definitely|not",lambda a,b: a['lemma']=='οὐ' and b['lemma']=='μή', None),
 ('NT',r'except|unless',        lambda a,b: a['lemma'] in ('εἰ','ἐάν') and b['lemma']=='μή', None),
]
TOK=re.compile(r"(?P<pre>[^\s\\¦]*?)(?P<word>[A-Za-z][A-Za-z'’]*)¦(?P<num>\d+(?:\+\d+)*)")
report=collections.Counter(); samples=collections.defaultdict(list); changedFiles=collections.Counter()
for fn in sorted(glob.glob(D+'/OET-RV_*.ESFM')):
    bk=os.path.basename(fn)[7:10]
    if bk in DCB: continue
    nt=bk in NTB; t=NT if nt else OT; tab='NT' if nt else 'OT'
    lines=open(fn,encoding='utf-8').read().split('\n'); nChanged=0
    for li,line in enumerate(lines):
        if line.startswith(('\\rem','\\zalt_')) or '¦' not in line: continue
        body=re.sub(r'\\f .*?\\f\*|\\x .*?\\x\*',lambda m:'\0'*len(m[0]),line)   # same length: keeps offsets
        toks=[m for m in TOK.finditer(body) if '+' not in m['num']]
        nums=collections.Counter(int(m['num']) for m in TOK.finditer(body) for _ in [0] if '+' not in m['num'])
        tagged=set(nums)
        edits=[]  # (start,end,replacement)
        # Rule A: parked number on a preceding 'the/of/a/an'
        for i,m in enumerate(toks[:-1]):
            a=int(m['num']); nxt=toks[i+1]; b=int(nxt['num'])
            if m['word'].lower() not in ('the','of','a','an') or nums[a]!=1 or a not in t or b not in t: continue
            if body[m.end():nxt.start()].strip() or nxt['pre']: continue        # must be directly followed by the RV word
            if a==b or not adjacent(t,a,b) or not plain_noun(t,a,nt): continue
            if nums[b]!=1: continue
            head=cons(t[a]['lemma']); plain=re.sub(r'\S*¦\S*','',body)
            if (head in ('בני','בית') and re.fullmatch(r"Israel(?:i|is|ite|ites)|Levites?",nxt['word'])) or (head=='איש' and nxt['word']=='Israelis'):
                if re.search(r'\b(Yisrael|Israel|sons|descendants|children|people|family|house|household|men)\b',plain): continue
            elif head=='ארץ' and nxt['word'][:1].isupper() and m['word'].lower()=='of':
                if re.search(r'\b(land|country|region|territory)\b',plain,re.I): continue
            else: continue
            lo,hi=sorted((a,b))
            edits.append((m.start('word')+len(m['word']), m.end(), ''))   # drop ¦a from the/of
            edits.append((nxt.start('num'), nxt.end(), f'{lo}+{hi}'))
            key=('A',tab,cons(t[a]['lemma']) if not nt else t[a]['lemma'],nxt['word'].lower()); report[key]+=1
            if len(samples[key])<2: samples[key].append(f"{bk} {t[a]['ref']}: «{body[m.start():nxt.end()]}» → «{m['pre']}{m['word']} {nxt['pre']}{nxt['word']}¦{lo}+{hi}»")
        # Rule B: known idioms with the other source word untagged
        for m in toks:
            n=int(m['num'])
            if n not in t or nums[n]!=1: continue
            for ti,(tb,rx,test,shown) in enumerate(IDIOMS):
                if tb!=tab or not re.fullmatch(rx,m['word'],re.I): continue
                for o in (n-1,n+1,n-2,n+2):
                    if o not in t or o in tagged or not t[o]['isword'] or not adjacent(t,n,o): continue
                    a,b=sorted((n,o))
                    if not test(t[a],t[b]): continue
                    if shown and re.search(shown, re.sub(r'\S*¦\S*','',body)): continue
                    edits.append((m.start('num'),m.end(),f'{a}+{b}'))
                    key=('B',tab,rx.split('|')[0],m['word'].lower()); report[key]+=1
                    if len(samples[key])<2: samples[key].append(f"{bk} {t[n]['ref']}: «{m['word']}¦{n}» → «{m['word']}¦{a}+{b}»  [{t[a]['word']} {t[b]['word']}]")
                    break
                else: continue
                break
        if edits:
            # drop overlapping edits (keep first)
            edits.sort(); keep=[]; lastEnd=-1
            for e in edits:
                if e[0]>=lastEnd: keep.append(e); lastEnd=e[1]
            for s,e,r in reversed(keep): line=line[:s]+r+line[e:]
            lines[li]=line; nChanged+=len(keep)
    if nChanged:
        changedFiles[os.path.basename(fn)]=nChanged
        if APPLY:
            import subprocess
            headId=subprocess.run(['git','-C',D,'show',f'HEAD:./{os.path.basename(fn)}'],capture_output=True,text=True).stdout.split('\n',1)[0]
            if headId==lines[0]: # Not already bumped by uncommitted work
                m=re.match(r'(\\id .* v\d+\.\d+\.)(\d+)$',lines[0]); assert m, lines[0]
                lines[0]=f'{m[1]}{int(m[2])+1}'
            open(fn,'w',encoding='utf-8').write('\n'.join(lines))
for k,v in sorted(report.items(),key=lambda kv:-kv[1]): print(v,k,'|',' || '.join(samples[k]))
print('TOTAL', sum(report.values()), 'in', len(changedFiles), 'files')
