"""Report editorial coverage separately from structural/range validation."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.reviews import validate_pack


def audit(root=ROOT):
    report={'tests':[], 'questions':[], 'total':0,'verified':0,'sourceConflict':0,'missing':0,'invalid':0,
            'note':'Range/structure checks do not establish semantic correctness; editorial verification is recorded separately.'}
    for file in sorted((root/'library/tests').glob('*.json')):
        test=json.loads(file.read_text(encoding='utf-8'))
        key=json.loads((root/'library/keys'/file.name).read_text(encoding='utf-8'))
        path=root/'library/explanations'/file.name
        pack=None;error=None
        if path.exists():
            try:pack=validate_pack(json.loads(path.read_text(encoding='utf-8')),test,key)
            except (ValueError,KeyError,TypeError,UnicodeError) as e:error=str(e)
        status='invalid' if error else 'verified' if pack else 'missing'
        report['tests'].append({'id':test['id'],'status':status,'error':error,
                                'sourceConflicts':pack['verification'].get('sourceConflicts',[]) if pack else []})
        for p in test['passages']:
            for g in p['groups']:
                for q in g['questions']:
                    entry=pack['entries'][str(q['number'])] if pack else {}
                    question_status='sourceConflict' if entry.get('sourceWarning') else status
                    report['questions'].append({'testId':test['id'],'number':q['number'],'type':g['type'],'status':question_status,
                                                'sourceWarning':entry.get('sourceWarning'),
                                                'evidenceCount':len(entry.get('evidence',[])),
                                                'optionAnalysisCount':len(entry.get('optionExplanations',{}))})
                    report['total']+=1;report[question_status]+=1
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--write',action='store_true');parser.add_argument('--require-complete',action='store_true')
    args=parser.parse_args();report=audit()
    if args.write:(ROOT/'library/preparation/reading-explanations-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('tests','questions')},ensure_ascii=False))
    if report['invalid'] or (args.require_complete and report['missing']):raise SystemExit(1)
