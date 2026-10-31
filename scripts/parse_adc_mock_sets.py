"""Parse questions/ADC_Style_Mock_Exam_Set_*.docx into scripts/adc-mock-sets.json.

    python -I scripts/parse_adc_mock_sets.py

Handles the format variants in the source files:
  - "Scenario N: title" followed by one or more scenario paragraphs
  - "N.M stem" or "N.M" on its own line with the stem on the next line
  - options labelled "A. ..." or unlabelled (assigned a..e in order)
  - "Correct answer: X" with the explanation either inline or on an "Explanation:" line
Domains are inferred from scenario/question keywords (best match among the exam blueprint).
"""
import json, re, sys, zipfile, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / 'questions'
OUT = ROOT / 'scripts' / 'adc-mock-sets.json'

DOMAINS = [
    ('Medical Conditions & Emergencies', r'anticoag|warfarin|diabet|cardiac|angina|asthma|anaphyla|syncope|emergenc|medical history|bisphosph|pregnan|epilep|hypertens|stroke|medication|drug|bleeding disorder|renal|liver|chemo|radiother|osteonecrosis|allerg'),
    ('Infection Control & Safety', r'infection control|steril|needlestick|sharps|hand hygiene|\bppe\b|reprocess|waterline|radiation safety|cross-infection|autoclav'),
    ('Professional Practice & Ethics', r'consent|ethic|records?\b|complain|confidential|mandatory|notif|privacy|communicat|interpret|capacity|ahpra|scope of practice|behaviour change|motivational|cultural|safeguard'),
    ('Paediatric Dentistry, Trauma & Orthodontics', r'child|paediatric|primary molar|deciduous|avuls|trauma|luxation|orthodont|malocclu|crossbite|overbite|overjet|eruption|adolescen|hall technique|\d+-year-old (girl|boy)'),
    ('Periodontics, Oral Surgery & Pain Management', r'periodont|gingiv|extraction|third molar|surgical|local anaest|analges|pain|implant|dry socket|alveolar osteitis|scaling|calculus|pocket'),
    ('Restorative Dentistry & Endodontics', r'caries|restor|endodon|pulp|root canal|crown|wear|erosion|attrition|fluorid|composite|amalgam|sealant|denture|prosthod|sensitiv|rpd|impression|vertical dimension'),
    ('Diagnosis & Oral Pathology', r'lesion|ulcer|biopsy|patholog|radiograph|cancer|leukoplak|swelling|cyst|candid|lichen|mucosa|diagnos'),
]

QNUM = re.compile(r'^(\d+\.\d+)(?:\s+(.*))?$')
SCENARIO = re.compile(r'^Scenario\s+(\d+)\s*[:.\-–—]\s*(.*)$')
CORRECT = re.compile(r'(?i)^correct answer\s*:\s*([A-E])(?![a-z])[.):]?\s*(.*)$')
EXPLAIN = re.compile(r'(?i)^explanation\s*:\s*(.*)$')
OPTION = re.compile(r'^([A-E])[.)]\s+(.*)$')
PREFIX = re.compile(r'(?i)^clinical (stem|scenario)\s*:\s*')


def paras(path):
    x = zipfile.ZipFile(path).read('word/document.xml').decode('utf8')
    out = []
    for p in re.findall(r'<w:p[ >].*?</w:p>', x, re.S):
        t = ''.join(re.findall(r'<w:t[^>]*>([^<]*)</w:t>', p))
        t = (t.replace('&lt;', '<').replace('&gt;', '>').replace('&quot;', '"')
              .replace('&apos;', "'").replace('&amp;', '&')).strip()
        if t:
            out.append(t)
    return out


def domain_for(text):
    best, score = DOMAINS[-1][0], 0
    for name, rx in DOMAINS:
        n = len(re.findall(rx, text, re.I))
        if n > score:
            best, score = name, n
    return best


def parse(path):
    ps = paras(path)
    scen_title = scen_text = ''
    qs, cur = [], None
    i = 0
    while i < len(ps):
        t = ps[i]
        if len(t) < 60 and re.search(r'(?i)answer key', t):
            break
        m = SCENARIO.match(t)
        if m:
            scen_title, body = m.group(2).strip(), []
            i += 1
            while i < len(ps) and not QNUM.match(ps[i]):
                body.append(PREFIX.sub('', ps[i]))
                i += 1
            scen_text = '\n'.join(body)
            continue
        m = QNUM.match(t)
        if m:
            q = (m.group(2) or '').strip()
            if not q and i + 1 < len(ps):
                i += 1
                q = ps[i]
            cur = {'num': m.group(1), 'scenarioTitle': scen_title, 'scenario': scen_text,
                   'question': q, 'options': [], 'correct': None, 'explanation': ''}
            qs.append(cur)
            i += 1
            continue
        if cur is not None:
            m = CORRECT.match(t)
            if m:
                cur['correct'] = m.group(1).lower()
                rest = m.group(2).strip()
                opt = next((o['text'] for o in cur['options'] if o['id'] == cur['correct']), '')
                if rest and rest.rstrip('.') != opt.rstrip('.'):
                    cur['explanation'] = rest
                i += 1
                continue
            m = EXPLAIN.match(t)
            if m:
                cur['explanation'] = m.group(1).strip()
                i += 1
                continue
            if cur['correct'] is None and len(cur['options']) < 5:
                m = OPTION.match(t)
                cur['options'].append({'id': 'abcde'[len(cur['options'])], 'text': (m.group(2) if m else t).strip()})
        i += 1
    return qs


def main():
    sets, errors = [], []
    for f in sorted(SRC.glob('*.docx')):
        m = re.search(r'Set_(\d+)', f.name)
        if not m:
            errors.append(f'{f.name}: no set number')
            continue
        n = int(m.group(1))
        out = []
        for q in parse(f):
            ids = {o['id'] for o in q['options']}
            if len(q['options']) not in (4, 5) or q['correct'] not in ids or not q['explanation']:
                errors.append(f'{f.name} Q{q["num"]}: opts={len(q["options"])} correct={q["correct"]} expl={bool(q["explanation"])}')
                continue
            out.append({
                'stem': f"Clinical Scenario: {q['scenarioTitle']}\n{q['scenario']}\n\nQuestion: {q['question']}",
                'options': q['options'],
                'correct': [q['correct']],
                'explanation': q['explanation'],
                'domain': domain_for(' '.join([q['scenarioTitle'], q['scenario'], q['question']])),
            })
        sets.append({'set': n, 'source': f.name, 'questions': out})
    sets.sort(key=lambda s: s['set'])
    for s in sets:
        print(f"Set {s['set']:>2}: {len(s['questions'])} questions")
    OUT.write_text(json.dumps(sets, ensure_ascii=False, indent=1), encoding='utf8')
    print(f'Wrote {sum(len(s["questions"]) for s in sets)} questions in {len(sets)} sets')
    if errors:
        print(f'{len(errors)} ERRORS, first 6:')
        print('\n'.join('  ' + e for e in errors[:6]))
        sys.exit(1)


main()
