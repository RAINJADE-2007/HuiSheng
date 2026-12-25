"""Record a newly challenged behavior before and after a change. No external service."""
from pathlib import Path
import sys,unittest,hashlib,json,datetime,io,contextlib
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))


def main():
    number,phase=sys.argv[1:]
    assert number.isdigit() and phase in ('before','after')
    module='test_forty' if int(number)>=31 else 'test_thirty' if int(number)>=21 else 'test_iterations'
    case=f'{module}.Round{int(number):02}'
    suite=unittest.defaultTestLoader.loadTestsFromName(case)
    ids=[test.id() for test in suite]
    stream=io.StringIO()
    with contextlib.redirect_stdout(stream):
        result=unittest.TextTestRunner(verbosity=1,stream=stream).run(suite)
    failed={t.id():next((line for line in msg.splitlines() if line.startswith(("AssertionError","ValueError","PermissionError","KeyError","AttributeError"))),msg.rstrip().splitlines()[-1])[:300] for t,msg in result.failures+result.errors}
    unsuccessful={getattr(t,'test_case',t).id() for t,msg in result.failures+result.errors}
    if not unsuccessful.issubset(ids): raise RuntimeError("Unknown failing case")
    print(case,phase,result.testsRun,'failed',len(unsuccessful),flush=True)
    if failed: print(json.dumps(failed,ensure_ascii=False)[:1300],flush=True)
    if phase=='after' and not result.wasSuccessful():print(stream.getvalue()[:3500]);return 1
    if any(x.startswith('unittest.') for x in ids):print(stream.getvalue());return 1
    target=root/'docs/proof/rounds'/f'{int(number):02}-{phase}.json'
    target.parent.mkdir(exist_ok=True,parents=True)
    if target.exists():
        print('Evidence already exists. Review verified by replay only.')
        return 0
    payload={'id':case,'phase':phase,'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'scope':'offline','cases':ids,'failed':failed,'ran':result.testsRun,'passed':result.testsRun-len(unsuccessful),
        'failed_methods':sorted(unsuccessful),
        'runtime_files':{f.relative_to(root).as_posix():hashlib.sha256(f.read_bytes()).hexdigest()
          for f in sorted([*root.glob('*.py'),*root.glob('demo/*')]) if f.is_file()}}
    target.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return 0


if __name__=='__main__':raise SystemExit(main())
