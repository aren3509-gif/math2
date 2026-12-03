"""B、C、E实际运行。例题和学生响应均为隔离测试；不调用任何课堂写入命令。"""
from pathlib import Path
import argparse
import hashlib
import json
import tempfile
from datetime import date
from 教学判断 import (read, teaching_route, diagnose, domain_mark, reserve_reviews, knowledge, formal_events,
                     next_action, exam_next, verify_exam)


HERE=Path(__file__).resolve().parent


def confirm(test, message):
    if not test:
        raise AssertionError(message)


def suite(root):
    ev=read(root/"系统原件/学习记录/系统状态.json")["formalEvidence"]
    plan=read(root/"进度/方法体系工作/首讲试行/17天应试日表.json")
    cases={c["题号"]:c for c in read(HERE/"补救任务.json")["任务"]}
    profiles=[]
    for topic,source,marker in [("复合函数","F017","输入链"),("极限条件","F004","极限式"),
                                ("矩阵","F043","行列配对"),("推导依据","F007","理由栏")]:
        result=teaching_route(topic,ev)
        control=teaching_route(topic,[])
        confirm(source in result["依据"] and marker in result["首个动作"] and result["首个动作"]!=control["首个动作"],topic)
        confirm(teaching_route(topic,ev,already_independent=True)["首个动作"]!=result["首个动作"],"应按已证实的保持调整")
        counter=[dict(e,result="无提示全对，条件和依据完整",support="无提示独立完成") if e["id"]==result["最近原答"] else e for e in ev]
        new=teaching_route(topic,counter)
        confirm(new["首个动作"]!=result["首个动作"],"同一编号下帮助和作答改变时应及时撤助")
        profiles.append(dict(result,无历史对照=control["首个动作"],同号帮助改变的隔离对照=new["首个动作"]))
    confirm(len({p["首个动作"] for p in profiles})==4,"四类应有不同动作")
    repair=[]
    corrected_answers={"链-1":["u=x^2","sin(u);2x*cos(x^2)"],"域-1":["2x<5","(-∞,5/2)"],
                       "法-1":["直接积分","[x^4/4+x]从-1到1","2"],"算-1":["8-3","5"],
                       "证-1":["闭连续、开可导、端值等","存在c∈(0,1),f'(c)=0"],
                       "写-1":["lim sin(2x)/x=2 lim sin(2x)/(2x)","2x→0;sin(u)/u→1;2"]}
    slots={("2026-12-05","提取"):16,("2026-12-05","交错与修复"):32}
    for number,answer,index,kind in [
        ("链-1",["u=2x"],1,"概念错误"),("域-1",["5-2x>=0","x<5/2"],1,"条件遗漏"),
        ("法-1",["整个函数为奇函数","2"],1,"方法选择错误"),("算-1",["8-3","11"],2,"计算错误"),
        ("证-1",["闭连续、开可导、端值等","任意c∈(0,1),f'(c)=0"],2,"证明逻辑错误"),
        ("写-1",["lim sin(2x)/x=2 sin(2x)/(2x)"],1,"书写不规范")]:
        case=cases[number]
        fault=diagnose(case,answer)
        confirm(fault["最早断点"]==index and fault["类别"]==kind and fault["返回"]==number,number)
        corrected=corrected_answers[number]
        confirm(diagnose(case,corrected)["最早断点"] is None,"原问返回未通过")
        booking=reserve_reviews("2026-12-04",plan,slots)
        confirm(booking[0]["已预约分钟"]==8 and booking[0]["到期"]=="2026-12-05"
                and booking[1]["容量槽"]=="未获容量","复验预约")
        repair.append({"题号":number,"实际输入":answer,"判断":fault,"返回原答":corrected,"复验":booking})
    confirm(diagnose(cases["域-1"],["不清楚"])["类别"]=="待核","不可猜测原因")
    confirm(all(v==0 for v in slots.values()),"六个不同复验共享16+32分钟，实际只扣一次")
    confirm(diagnose(cases["法-1"],["直接积分","2"])["最早断点"]==2,"只写选法和末答不得跳过推导")
    confirm(diagnose(cases["算-1"],["不清楚","11"])["最早断点"]==1,"多错先处理第一处")
    overflow=reserve_reviews("2026-12-19",plan,{})
    confirm(all(r["已预约分钟"]==0 for r in overflow),"过期不结转")

    log=[]
    transcript=[]
    with tempfile.TemporaryDirectory(prefix="math2-teacher-only-") as tmp:
        ledger=Path(tmp)/"隔离模拟.json"
        def keep(action,**more):
            transcript.append({"动作":action,**more})
        def observe(e):
            e["证据"]=f"SIM-{len(log)+1:02d}"
            log.append(e)
            ledger.write_text(json.dumps(log,ensure_ascii=False),encoding="utf-8")
            return knowledge(read(ledger))
        def answer(parent,raw,ok,helped,novel,**facts):
            return dict(行为="作答",日期="2026-12-04",母题=parent,原答=raw,正确=ok,有帮助=helped,看过答案=False,此前未见=novel,**facts)
        from 首讲放行 import checked_lesson
        lesson=checked_lesson("A01",repository=root)
        keep(next_action(log),实际备课=lesson["path"],签发指纹=lesson["sha256"])
        demo=(HERE/lesson["path"]).read_text(encoding="utf-8")
        confirm("分母有时为负" in demo and "撤掉提示" in demo,"取到实际示范及分步撤助材料")
        keep("完整示范",依据=lesson["path"],实读要点="先判根号与分母，按临界点分区间，分别核端点")
        teach=observe(dict(行为="讲解",日期="2026-12-04"))
        confirm(teach==["正在学习"],"讲过不等于掌握")
        keep(next_action(log),状态=teach)
        attempt="1,3"
        assisted=observe(answer("A01撤助改式","我在数轴上圈出 "+attempt,set(attempt.split(","))=={"1","3"},True,False))
        confirm("即时独立完成" not in assisted,"受助混成独立")
        keep(next_action(log),状态=assisted)
        case=cases["域-1"]
        fault=diagnose(case,["5-2x>=0","(-∞,5/2)"])
        observe(answer("域-1","5-2x>=0，区间写成开端",fault["最早断点"] is None,False,True))
        keep(next_action(log,repair=fault),最初提交=log[-1]["原答"],诊断=fault)
        confirm(fault["类别"]=="条件遗漏" and "回原题" in next_action(log,repair=fault),"独做失败进入原题补救")
        corrected=["5-2x>0","x<5/2"]
        confirm(diagnose(case,corrected)["最早断点"] is None,"返回原题")
        levels=observe(answer("域-1","；".join(corrected),diagnose(case,corrected)["最早断点"] is None,True,False))
        keep(next_action(log),原题=case["题面"],补交=corrected,状态=levels)
        # 新母题一：对数的内层严格正。新母题二：反正弦约束与线性不等式相交。
        from sympy import symbols, solve_univariate_inequality as solve, Interval, oo, Rational
        x=symbols("x",real=True)
        confirm(solve(7-3*x>0,x,relational=False)==Interval.open(-oo,Rational(7,3)),"独立题核答")
        submitted=["-∞","7/3",True,True]
        confirm(not domain_mark("对数",-3,7,["7/3","∞",True,True]),"反向区间必须判错")
        levels=observe(answer("对数的定义域",submitted,domain_mark("对数",-3,7,submitted),False,True))
        keep(next_action(log),实际原笔=log[-1]["原答"],状态=levels)
        confirm("即时独立完成" in levels and "延迟保持" not in levels,"即时不等于保持")
        bounds=solve(2*x-1>=-1,x,relational=False).intersect(solve(2*x-1<=1,x,relational=False))
        confirm(bounds==Interval(0,1),"陌生题核答")
        submitted=["0","1",False,False]
        confirm(not domain_mark("反正弦",2,-1,["0","1",True,False]),"漏端点不能转为迁移正确")
        levels=observe(answer("反三角输入条件",submitted,domain_mark("反正弦",2,-1,submitted),False,True,不同母题核实=True))
        confirm("陌生题迁移" in levels and "延迟保持" not in levels,"迁移与保持分开")
        slots={("2026-12-05","提取"):12,("2026-12-07","提取"):8,("2026-12-11","间隔提取"):8}
        book=reserve_reviews("2026-12-04",plan,slots)
        confirm(sum(b["已预约分钟"] for b in book)==24,"三次预约须逐一有容量")
        for i,b in enumerate(book):
            b["编号"]=f"SIM-复验-{i+1}"
        log[-1]["复验预约"]=book
        ledger.write_text(json.dumps(log,ensure_ascii=False),encoding="utf-8")
        keep(next_action(log),迁移原笔=log[-1]["原答"],状态=levels,预约=book)
        confirm("延迟保持" not in knowledge(read(ledger)),"预约本身不能认证")
        mixed=answer("混合选法新源","无标签题组中识别根式倒数的严格条件，独立解出",True,False,True,
                     到期复验=True,复验到期日=book[0]["到期"],复验编号=book[0]["编号"],复验原证=log[-1]["证据"],混合无标签=True,自主选法=True,实测秒=100,限时秒=120)
        mixed["日期"]="2026-12-05"
        mixed["开始时间"]="2026-12-05T09:00:00+08:00"
        mixed["提交时间"]="2026-12-05T09:01:40+08:00"
        delayed=knowledge(read(ledger)+[dict(mixed,证据="SIM-对照")])
        confirm({"混合选法","限时完成","延迟保持"}<=set(delayed),"八类状态正对照")
        premature=dict(mixed,证据="SIM-早",复验到期日="2026-12-07",实测秒=150)
        premature_state=knowledge(read(ledger)+[premature])
        confirm("延迟保持" not in premature_state and "限时完成" not in premature_state,"提前或超时不能认证")
        misplaced=dict(mixed,证据="SIM-错场",开始时间="2025-03-03T09:00:00+08:00",提交时间="2025-03-03T09:01:40+08:00")
        confirm("限时完成" not in knowledge(read(ledger)+[misplaced]),"另一日期场次的计时不得签为本题限时")
        lecture=dict(行为="讲解",日期="2026-12-05",证据="SIM-只讲解")
        forged=dict(mixed,证据="SIM-错源",复验原证=lecture["证据"],复验到期日="2026-12-01")
        confirm("延迟保持" not in knowledge(read(ledger)+[lecture,forged]),"不能以讲解和倒填日期认证保持")
        confirm("延迟保持" not in knowledge(read(ledger)+[dict(mixed,证据="SIM-错号",复验编号="无此预约")]),"复验号必须与原预约相符")
        keep("隔离次日正对照，与主线预约分开",次日证据="SIM-对照",状态=delayed)
        # 再走正式F的嵌套格式、原件定位和恢复函数；模拟文件都在临时沙盒。
        wrapped=[]
        for row in read(ledger):
            loc=f"模拟原件/{row['证据']}.json"
            path=Path(tmp)/loc
            path.parent.mkdir(exist_ok=True)
            path.write_text(json.dumps(row.get("原答","教师示范"),ensure_ascii=False),encoding="utf-8")
            wrapped.append({"id":row["证据"],"path":loc,"应试能力观察":dict(row,知识点="复合函数",原答=loc)})
        saved=Path(tmp)/"模拟系统状态.json"
        saved.write_text(json.dumps({"formalEvidence":wrapped},ensure_ascii=False),encoding="utf-8")
        restored=formal_events(read(saved)["formalEvidence"],"复合函数")
        confirm(knowledge(restored)==levels and next_action(restored)==next_action(log),"正式结构恢复后的水平与接续动作")
        keep("按正式F结构从隔离磁盘重新读取",归档原件数=len(wrapped),复得状态=knowledge(restored),下次动作=next_action(restored))
    mock=verify_exam(root,2021,"2026-12-04")
    confirm(mock is None,"尚无可报告的正式成绩")
    loss={"定理条件":8,"矩阵位置":2}
    choices=[{"任务":"重建定理使用条件","失分项":"定理条件","分钟":12,"先修就绪":True,"已独立保持":False},
             {"任务":"矩阵位置复验","失分项":"矩阵位置","分钟":8,"先修就绪":True,"已独立保持":False}]
    a=exam_next(140,loss,choices,12)
    b=exam_next(140,{"定理条件":2,"矩阵位置":8},choices,12)
    confirm(a["任务"]==["重建定理使用条件"] and b["任务"]==["矩阵位置复验"],"不同失分改变调度")
    return {"版本":"1.0","样本身份":"教师隔离演练，无新增真实学习事实","B":profiles,"C":repair,"E":transcript,
            "考试调度":{"真实入口无成绩":exam_next(mock,{},[],0),"同分不同失分结构的隔离对照":[a,b]}}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--repo",type=Path,required=True)
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    if args.out:
        from 报告输出 import safe_output
        safe_output(args.out,args.repo.resolve())
    result=suite(args.repo.resolve())
    if args.out:
        from 报告输出 import write_report
        write_report(args.out,result,args.repo.resolve())
    print("B 4类、C 6类、E全链路与考试调度通过。")
