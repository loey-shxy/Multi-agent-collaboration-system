import staffing
import json, os, subprocess, shutil, sys, time
from pathlib import Path
from journal import exclusive, record
from engine import simulate

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "runs" / time.strftime("%Y%m%d-%H%M%S")
TASK = "开发一款中文霓虹夜景三车道赛车游戏，左右换道躲车，上下加减速，限距离冲线，支持暂停、碰撞扣血和重开。"
SPEC = """现有 Python 引擎负责画面、操作、物理和碰撞。程序员用以下 JSON 编写关卡和实时规则。
title 中文名2-8字, goal 整数1200-3000米, lives 整数2-5, waves 为12-24个整数的循环数组，每个值是三车道的位掩码(1左2中4右，可相加，范围1-6)，覆盖三车道，前3波单车。另有3个字符串字段为实时求值的算术表达式，仅支持数字、变量、括号和 + - * /。变量 p 是进度0到1, v 是速度20到60米/秒。cruise 自动巡航速度30-52，随进度提升至少8，gap 发车间隔1.25-2.5秒，随进度降低至少0.35，points 每秒得分10-200且随速度提高。"""
def cli():
    if os.getenv("CODEX_EXE"):
        return os.environ["CODEX_EXE"]
    paths = sorted((Path.home()/".vscode/extensions").glob("openai.chatgpt-*/bin/*/codex.exe"))
    return shutil.which("codex.exe") or (str(paths[-1]) if paths else "codex")

def ask(role, instruction, data, folder, person, mode):
    print(">>",role,flush=True)
    spec=SPEC if mode=="race" else ""
    prompt = f"""你是{person['name']}。职责：{person['duty']}
{person['prompt']}
禁止使用工具或读写文件。只输出一个JSON对象，无Markdown。中文简洁回答。
{spec}
{instruction}
输入资料：{json.dumps(data,ensure_ascii=False)}"""
    path=folder/(role+".json")
    args=[cli(),"exec","--ephemeral","--skip-git-repo-check","-s","read-only"]
    if person["model"]:
        args.extend(["-m",person["model"]])
    args.extend(["-o",str(path),"-"])
    proc=subprocess.run(args,input=prompt.encode(),cwd=folder,capture_output=True,timeout=180)
    if proc.returncode:
        raise RuntimeError(proc.stderr.decode(errors="replace")[-1000:])
    obj=json.loads(path.read_text(encoding="utf-8-sig").strip().removeprefix("```json").removesuffix("```"))
    if not isinstance(obj,dict):
        raise ValueError("需要 JSON 对象")
    save(path,obj)
    return obj

def save(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf8")


def roster(mode, selected=None, stages=None):
    rows=staffing.load(ROOT)["roles"]
    by_id={p["id"]:p for p in rows}
    if selected is None:
        selected=list(staffing.DEFAULT_IDS) if mode=="race" else list(by_id)
    if mode not in ("race","plan") or not isinstance(selected,list) or not selected or any(type(i)!=int or i not in by_id for i in selected):
        raise ValueError("请选择有效的参与岗位")
    participants=list(dict.fromkeys(selected))
    if mode=="race":
        if len(participants)<3:
            raise ValueError("此模板需要三个不同的岗位分别负责规划、实现和验收")
        if stages is None:
            available=participants.copy()
            stages=[]
            for name in ("项目经理","程序员","测试工程师"):
                candidate=next((i for i in available if staffing.key(by_id[i]["name"])==staffing.key(name)),None)
                stages.append(candidate)
                if candidate is not None:
                    available.remove(candidate)
            stages=[i or available.pop(0) for i in stages]
        if (not isinstance(stages,list) or len(stages)!=3 or
            any(type(i)!=int or i not in participants for i in stages) or len(set(stages))!=3):
            raise ValueError("请为三个环节选择不同的参与岗位")
        order=[stages[0]]+[i for i in participants if i not in stages]+stages[1:]
    else:
        priority={"项目经理":0,"程序员":2,"测试员":3}
        order=sorted(participants,key=lambda i:priority.get(staffing.key(by_id[i]["name"]),1))
    return [by_id[i] for i in order]


def build(task, folder, mode="race", people=None):
    people=list(roster(mode) if people is None else people)
    by_id={p["id"]:p for p in people}
    if mode=="race":
        lead,implementer,reviewer=(people[i]["id"] for i in (0,-2,-1))
    else:
        lead,implementer,reviewer=1,None,None
    stages=dict(lead=lead,implementer=implementer,reviewer=reviewer)
    with exclusive(folder.parent):
        folder.mkdir()
        assignments={}
        outputs=[]
        dispatch_count=0
        initial={p["id"] for p in people}

        def snapshot():
            tmp=folder/"team.tmp"
            save(tmp,dict(mode=mode,roles=people,stages=stages,managerOnly=lead not in initial and lead not in assignments,assignments=list(assignments.values())))
            tmp.replace(folder/"team.json")

        snapshot()
        record(folder,"task",data=task)
        role, cycle = 0, 1

        def register(description="",requests=None,context=None):
            nonlocal role,dispatch_count
            added,found=staffing.resolve(ROOT,description,requests)
            existing={staffing.key(r["name"]) for r in people}
            recruits=[r for r in found if r["id"] not in by_id and staffing.key(r["name"]) not in existing]
            if not recruits:
                return
            if len(assignments)+len(recruits)>24:
                raise RuntimeError("补岗超过 24 人，已停止自动扩员，请检查是否重复拆分职责")
            source=role
            if lead not in by_id and not any(r["id"]==1 for r in recruits):
                manager=next((r for r in staffing.load(ROOT)["roles"] if r["id"]==1),staffing.defaults()[0])
                by_id[1]=manager
                people.insert(0,manager)
            if mode=="race" and source in (0,lead,reviewer):
                index=people.index(by_id[implementer])
            elif source:
                index=people.index(by_id[source])+1
            else:
                index=next((j for j,r in enumerate(people) if r["id"]!=1),len(people))
            people[index:index]=recruits
            by_id.update({r["id"]:r for r in recruits})
            snapshot()
            record(folder,"staff",source,cycle,dict(added=added,joined=[r["name"] for r in recruits]))
            role=lead
            dispatch_count+=1
            record(folder,"dispatch",lead,cycle,[r["name"] for r in recruits])
            brief=dict(project=task,source=by_id[source]["name"] if source else "项目需求",
                       request=requests,context=context,team=[r["name"] for r in people],
                       recruits=[{k:r[k] for k in ("id","name","duty")} for r in recruits])
            instruction=("你是项目经理。为 recruits 中每一人分配当前项目的具体任务，按岗位专长拆分，"
                         "明确输入、交付物及可检查的验收标准。仅返回 assignments 数组所在的 JSON 对象。"
                         "数组每项含 id（原整数）、task、deliverable、acceptance（后三项均为非空中文字符串）。")
            orders={}
            for attempt in range(2):
                try:
                    result=ask(f"dispatch-{dispatch_count}-{attempt}",instruction,brief,folder,by_id[lead],mode)
                except ValueError:
                    result={}
                rows=result.get("assignments")
                for row in rows if isinstance(rows,list) else []:
                    if isinstance(row,dict) and type(row.get("id")) is int and all(
                            isinstance(row.get(k),str) and row[k].strip() for k in ("task","deliverable","acceptance")):
                        orders[row["id"]]={k:row[k] for k in ("id","task","deliverable","acceptance")}
                missing=[r["id"] for r in recruits if r["id"] not in orders]
                if not missing:
                    break
                instruction+=f"上次以下岗位的派单缺失或格式错误，请按要求补全：{missing}"
            if missing:
                raise RuntimeError(f"项目经理未提供有效派单，岗位编号 {missing}，未发布不完整成果")
            for r in recruits:
                assignments[r["id"]]=orders[r["id"]]
            snapshot()
            for r in recruits:
                record(folder,"assignment",lead,cycle,assignments[r["id"]])
            role=source

        def call(number, name, instruction, inputs):
            nonlocal role
            role=number
            record(folder,"start",role,cycle)
            can_request=mode=="plan" or role!=implementer
            if role in assignments:
                inputs=dict(assignment=assignments[role],context=inputs)
                instruction+="优先完成项目经理派单，交付具体成果并逐条回应验收标准。"
            if mode=="plan" and by_id[role]["name"]=="项目经理":
                instruction+="同时交付产品需求、范围、用户路径、验收条件及分工。"
            if mode=="plan" and by_id[role]["name"]=="程序员":
                instruction=instruction.replace("500字内","1200字内")+"按需交付架构、前后端、部署运维和集成验证方案。"
            if can_request:
                known=[r["name"] for r in people]
                instruction+=f"\n本项目已有 {known}。项目经理兼管产品，程序员承担架构、前端、后端、部署和运维，不再为这些职责增岗。若确实缺少完成本项目必需的专长，可附加 missing_roles 数组，每项含 name 和 duty。已覆盖或无缺口时省略，避免重复拆分岗位。"
            answer=ask(name,instruction,inputs,folder,by_id[role],mode)
            if role in assignments and not any(answer.get(k) for k in ("summary","deliverables")):
                raise ValueError(f"{by_id[role]['name']}未提交派单成果")
            record(folder,"output",role,cycle,answer)
            if can_request:
                register(requests=answer.get("missing_roles"),context=answer)
            return answer

        executed=set()
        def specialists():
            while True:
                person=next((p for p in people if p["id"] not in executed and
                             (p["id"] not in stages.values() if mode=="race" else p["id"] in initial or p["id"] in assignments)),None)
                if not person:
                    break
                i=person["id"]
                if mode=="plan":
                    result=call(i,f"role-{i}","基于项目需求和前序成果，完成你的专业部分。输出 summary 摘要、deliverables 具体交付清单及细节、handoff 交接建议，500字内。",dict(task=task,previous=outputs))
                else:
                    result=call(i,f"role-{i}","根据你的岗位职责提出本关卡专业建议。返回 summary、deliverables 和 handoff 字段，300字内。",[task,prd,outputs,feedback])
                executed.add(i)
                outputs.append(dict(name=person["name"],result=result))

        try:
            register(description=task)
            if mode=="plan":
                specialists()
                save(folder/"project.json",dict(task=task,outputs=outputs,assignments=list(assignments.values())))
                record(folder,"done",data="项目方案已汇总，各岗位成果可在沟通记录展开查看。")
                return
            plan=call(lead,"planning","兼任产品经理，制定任务分工 tasks、验收目标 checks 和产品需求 prd。prd 为含 title、goal、lives、difficulty、acceptance 的对象，写明难度和验收条件。",task)
            prd=plan.get("prd",plan)
            feedback=[]
            specialists()
            failures=0
            while failures<3:
                game=call(implementer,f"implementation-{cycle}","承担本次实现环节，核算起点、终点和速度边界，检查每波可通行车道。按照需求、专业交付和反馈实现完整关卡与三个公式，只返回引擎规定的7字段JSON。",[task,prd,outputs,feedback])
                role=0
                report=simulate(game)
                save(folder/f"实测-{cycle}.json",report)
                record(folder,"report",0,cycle,report)
                qa=call(reviewer,f"review-{cycle}","承担本次验收环节，审核需求、关卡、公式与引擎实测。仅审查关卡可控制的部分。返回pass布尔值和issues字符串数组。有实测错误必须拒绝，符合要求则通过。",[prd,game,report])
                if any(i not in executed for i in assignments):
                    feedback=[game,report,qa]
                    record(folder,"retry",reviewer,cycle,dict(issues=["整合新增岗位交付后重新验收"]))
                    specialists()
                    cycle+=1
                    continue
                if not report["errors"] and qa.get("pass") is True:
                    role=0
                    temp=folder/"approved.json"
                    save(temp,game)
                    temp.replace(ROOT/"track.json")
                    record(folder,"done",0,cycle)
                    return
                feedback=[game,report,qa]
                failures+=1
                if failures<3:
                    record(folder,"retry",reviewer,cycle,dict(errors=report["errors"],issues=qa.get("issues")))
                cycle+=1
            raise RuntimeError("三轮未通过，保留原关卡")
        except Exception as exc:
            msg=str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__+" "+str(exc)
            if isinstance(exc,subprocess.TimeoutExpired):
                msg="模型响应超过 180 秒，请检查连接后重试"
            record(folder,"error",role,cycle,msg[-600:])
            raise


def main():
    print(OUT,flush=True)
    build(" ".join(sys.argv[1:]) or TASK,OUT)
    print("验收通过，运行 python game.py 开始游戏")


if __name__=="__main__":
    main()
