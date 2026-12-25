"""Short formative tasks. Inputs must be actual, currently authorized goal facts."""
if __package__:
    from .track_memory import parse_answer
else:
    from track_memory import parse_answer

GOALS=("数列极限","线性代数","平面向量")
PROMPT="按当前目标练习"


def build(row):
    goal,ref=row["value"],row["ref"]
    a=2+int(ref[-2:],16)%7
    b=2+int(ref[-4:-2],16)%4
    if goal=="数列极限":
        skill="比较最高次项"
        question=f"当 n 趋向正无穷，({a}n + 1) / ({b}n + 2) 的极限是多少？"
        expected=f"{a}/{b}"
        clue="把分子、分母同时除以 n，再看常数项。"
        why=f"分子趋近 {a}，分母趋近 {b}，所以极限是 {a}/{b}。"
    elif goal=="线性代数":
        skill="计算二阶行列式"
        question=f"两行分别为 ({a}, 1) 和 (2, {b})，这个二阶行列式的值是多少？"
        expected=str(a*b-2)
        clue="主对角线乘积减去副对角线乘积。"
        why=f"{a} × {b} − 1 × 2 = {expected}。"
    elif goal=="平面向量":
        skill="计算向量内积"
        question=f"向量 ({a}, 1) 与 (2, {b}) 的数量积是多少？"
        expected=str(2*a+b)
        clue="两个横坐标相乘，两个纵坐标相乘，再相加。"
        why=f"{a} × 2 + 1 × {b} = {expected}。"
    else:
        raise ValueError("这个目标暂无专属练习。")
    return dict(topic=goal,skill=skill,exercise=question,question_id=ref),expected,clue,why


def lesson(hits,grade=None):
    row=next((r for r in hits if r["slot"]=="目标" and r["value"] in GOALS),None)
    if grade is not None and (not row or grade.get("question_id")!=row["ref"]):
        raise ValueError("未核验当前学习目标，这次不评分。")
    if not row:return {}
    task,expected,clue,why=build(row)
    result={"short_task":task}
    if grade is not None:
        correct=parse_answer(grade.get("value",""),expected)
        result["feedback"]=dict(correct=correct,message=why if correct else clue)
    return result
