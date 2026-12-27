"""Apply Sol's source readings as revisioned draft edits. Preserve manual edits and estimates."""
from pathlib import Path
from references import commit, digest, ids, latest, original, read, save, sha, validate

ROOT = Path('data/production')

def apply():
    decisions = read(ROOT/'ai-review-decisions.json')
    triage = read(ROOT/'triage.json')
    results = {}
    for i, decision in decisions['photos'].items():
        baseline = original(i)
        page = latest(i)
        key = digest(decision)
        if i in ids or page['approved']:
            raise ValueError(f'{i} is an approved reference')
        if sha(f'cache/source/{i}.jpg')!=page['source']['derivatives'][f'cache/source/{i}.jpg']:
            raise ValueError(f'{i} source image changed')
        edits = {f'{i}-{n}':t for n,t in decision['edits'].items()}
        raw = {s['id']:s for s in baseline['segments']}
        if set(edits)-raw.keys():
            raise ValueError(f'{i} unknown segment')
        skipped = []
        segments = []
        for segment in page['segments']:
            line = segment['id']
            if line in edits and not segment['checked'] and segment['text']==raw[line]['text']:
                if edits[line] is None:
                    continue
                segment = dict(segment,text=edits[line])
            elif line in edits and segment['text']!=edits[line]:
                skipped.append(line)
            segments.append(segment)
        if page.get('ai_review',{}).get('decision_digest')!=key:
            page['segments'] = segments
            if page['title']==baseline['title'] and 'title' in decision:
                page['title'] = decision['title']
            page['ai_review'] = dict(decision_digest=key,reader=decisions['reader'],note=decision['note'],
                                     companions=decision.get('companions',[]),estimates=decision.get('research',[]),
                                     retained_manual_edits=skipped)
            validate(page,page.copy())
            commit(page)
        results[i] = dict(revision=page['revision'],source_sha256=page['source']['source_sha256'],decision_digest=key)
    save(ROOT/'ai-review-results.json',results)
    # The quick list is for family questions. Automatic candidates remain available for AI work.
    triage['starter'] = [i for i in decisions['photos'] if decisions['photos'][i].get('family_question')]
    triage['ai_reviewed'] = sorted(results)
    triage['version'] = digest({k:v for k,v in triage.items() if k!='version'})[:16]
    save(ROOT/'triage.json',triage)
    print(len(results),'source reviews recorded;',len(triage['starter']),'family questions')

if __name__=='__main__':
    apply()
