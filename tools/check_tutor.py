"""Independent Simpson-rule values for exact degree-one and degree-two polynomials."""
from fractions import Fraction
from pathlib import Path
from datetime import datetime, timezone
import argparse, json, sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from step_tutor import problem,inspect,worked_example,CHOICES

def verify():
    unique=set()
    passed=wrong=negative=0
    for focus in CHOICES:
        for index in range(120):
            p=problem(index,focus,"trial")
            a,b,lo,hi,n=p["coeff"]
            unique.add(tuple(p["coeff"]))
            f=lambda x:(a*x+b)**n
            total=Fraction(hi-lo,6)*(f(lo)+4*f(Fraction(lo+hi,2))+f(hi))
            good=dict(question_id="trial",bounds=f"{a*lo+b},{a*hi+b}",factor=str(Fraction(1,a)),total=str(total))
            assert inspect(p,good)["ok"]
            lines=worked_example(p)
            assert len(lines)==3 and Fraction(lines[2].rsplit(" = ",1)[1])==total
            assert lines[1].endswith(f"{good['factor']} × du。")
            passed+=1
            if a<0:negative+=1
            for arg,bad,cause in zip(("bounds","factor","total"),(f"{a*hi+b},{a*lo+b}",str(a),str(total+1)),CHOICES):
                report=inspect(p,good|{arg:bad})
                assert report["suggestion"]==cause and not report["ok"]
                assert len([c for c in report["checks"] if not c["ok"]])==1
                wrong+=1
    return dict(at=datetime.now(timezone.utc).isoformat(),cases=passed,worked_examples=passed,unique_coefficients=len(unique),negative_slope=negative,
                single_step_mutations=wrong,scope="一次与二次多项式。用辛普森公式精确核对总值，逐一交换端点、颠倒系数或改错总值。五种关注点间会重复题目，非真人试用。")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--report",type=Path)
    args=p.parse_args()
    data=verify()
    print(data)
    if args.report:args.report.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n","utf-8")
