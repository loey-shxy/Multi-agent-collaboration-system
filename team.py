import company, economy, miniapp, codeproject
from concurrent.futures import ThreadPoolExecutor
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

def ask(role, instruction, data, folder, person, mode, lean=None):
    print(">>",role,flush=True)
    spec=SPEC if mode=="race" else ""
    profile=folder/"team.json"
    if profile.exists():
        lean=json.loads(profile.read_text(encoding="utf8"))["economy"]
    elif lean is None:
        with company.database(ROOT) as db:
            lean=company.settings(db)["economy"]
    context=company.context(ROOT,folder,person,lean)
    if lean:
        if role.startswith(("dispatch-","review-staff-")):
            spec=""
        prompt=economy.compose(person,instruction,data,spec,context,role)
    else:
        prompt = f"""你是{person['name']}。职责：{person['duty']}
    {person['prompt']}
    禁止使用工具或读写文件。只输出一个JSON对象，无Markdown。中文简洁回答。
    {spec}
    {instruction}
    输入资料：{json.dumps(data,ensure_ascii=False)}"""
        prompt+="\n共享资料（仅参考与本任务有关的记录）："+context
    path=folder/(role+".json")
    args=[cli(),"exec","--ephemeral","--skip-git-repo-check","-s","read-only"]
    if lean:
        args.extend(economy.CLI)
    if person["model"]:
        args.extend(["-m",person["model"]])
    args.extend(["--json","-o",str(path),"-"])
    ticket=company.reserve(ROOT,folder,person)
    status="失败"
    stdout=b""
    try:
        proc=subprocess.run(args,input=prompt.encode(),cwd=folder,capture_output=True,timeout=300)
        stdout=proc.stdout
        if proc.returncode:
            raise RuntimeError(proc.stderr.decode(errors="replace")[-600:] or "模型调用失败，请检查模型配置")
        obj=json.loads(path.read_text(encoding="utf-8-sig").strip().removeprefix("```json").removesuffix("```"))
        if not isinstance(obj,dict):
            raise ValueError("需要 JSON 对象")
        save(path,obj)
        status="完成"
        return obj
    finally:
        company.finish(ROOT,ticket,status,stdout)

def save(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf8")


def project_target(task,project):
    repo=company.repository(ROOT,project)
    spec=repo/"project.json"
    prior=json.loads(spec.read_text(encoding="utf8")) if project and spec.is_file() else {}
    if miniapp.wants_mini(task):
        return "mini"
    if prior.get("target") in ("mini","code","web"):
        return prior["target"]
    if miniapp.wants_mini(prior.get("task","")):
        return "mini"
    if project and (repo/"index.html").exists():
        return "web"
    return "code"


def roster(mode, selected=None, stages=None):
    rows=staffing.load(ROOT)["roles"]
    by_id={p["id"]:p for p in rows}
    if selected is None:
        selected=list(staffing.DEFAULT_IDS) if mode=="race" else list(by_id)
    if mode not in ("race","plan","web","mini","code") or not isinstance(selected,list) or not selected or any(type(i)!=int or i not in by_id for i in selected):
        raise ValueError("请选择有效的参与岗位")
    participants=list(dict.fromkeys(selected))
    if mode in ("web","mini","code") and 3 not in participants:
        raise ValueError("代码交付请勾选程序员")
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


def apply_edits(source, edits):
    if not isinstance(edits,list) or not edits:
        raise ValueError("请提交非空 edits 数组")
    changes=[]
    for edit in edits:
        if not isinstance(edit,dict):
            raise ValueError("每个修改须有 old 和 new")
        old,new=edit.get("old"),edit.get("new")
        if not isinstance(old,str) or not old or source.count(old)!=1 or not isinstance(new,str):
            raise ValueError("old 必须在原文中唯一匹配，new 必须是字符串")
        start=source.index(old)
        changes.append((start,start+len(old),new))
    if sum(end-start for start,end,_ in changes)>len(source)*0.65:
        raise ValueError("替换范围过大，请缩小到必要片段")
    end_limit=len(source)
    result=source
    for start,end,new in sorted(changes,reverse=True):
        if end>end_limit:
            raise ValueError("修改片段不能重叠")
        result=result[:start]+new+result[end:]
        end_limit=start
    if result==source:
        raise ValueError("未产生有效修改")
    return result


def build(task, folder, mode="race", people=None, project="", base_commit="", lean=None):
    people=list(roster(mode) if people is None else people)
    by_id={p["id"]:p for p in people}
    if mode=="race":
        lead,implementer,reviewer=(people[i]["id"] for i in (0,-2,-1))
    else:
        lead,implementer,reviewer=1,None,None
    stages=dict(lead=lead,implementer=implementer,reviewer=reviewer)
    with exclusive(folder.parent):
        folder.mkdir()
        project=project.strip() or folder.name
        (folder/"project-name.txt").write_text(project,encoding="utf8")
        with company.database(ROOT) as db:
            workers=company.settings(db)["parallel"]
            if lean is None:
                lean=company.settings(db)["economy"]
            if base_commit:
                lean=False
        repo=company.repository(ROOT,project)
        parent=""
        baseline=""
        requirements=[]
        source_files=None
        def release(summary):
            info=company.publish(ROOT,folder,task,mode,summary,source_files)
            record(folder,"release",data=info)

        assignments={}
        outputs=[]
        dispatch_count=0
        initial={p["id"] for p in people}

        def snapshot():
            tmp=folder/"team.tmp"
            save(tmp,dict(project=project,baseCommit=parent,economy=bool(lean),mode=mode,roles=people,stages=stages,managerOnly=lead not in initial and lead not in assignments,assignments=list(assignments.values())))
            tmp.replace(folder/"team.json")

        snapshot()
        record(folder,"task",data=task)
        role, cycle = 0, 1

        def register(requests=None,context=None):
            nonlocal role,dispatch_count
            if not requests or not isinstance(requests,list):
                return
            library=staffing.load(ROOT)["roles"]
            proposed=staffing.candidates(requests,library)
            new=[r for r in proposed if "id" not in r]
            if new and role!=lead:
                manager=by_id.get(lead) or next((r for r in library if r["id"]==lead),staffing.defaults()[0])
                record(folder,"review",role,cycle,[r["name"] for r in new])
                review=ask(f"review-staff-{role}-{cycle}",staffing.POLICY+
                    "你是项目经理。复核申请，优先由已有成员承担。返回 matched（复用岗位原名数组）和 roles（必须新增的综合岗位数组，包含缺口与交付物）。无需新增则 roles 为空。",
                    dict(task=task,requests=requests,available=[[r["name"],r["duty"]] for r in library]),
                    folder,manager,"plan")
                if not isinstance(review.get("roles"),list):
                    raise ValueError("项目经理复核结果缺少岗位列表")
                matched=review.get("matched",[])
                reuse=[r for r in library if isinstance(matched,list) and r["name"] in matched]
                approved=review.get("roles",[])
                requests=[r for r in proposed if "id" in r]+reuse+approved
                record(folder,"reviewed",lead,cycle,dict(reuse=[r["name"] for r in reuse],proposals=approved))
            added,found=staffing.resolve(ROOT,requests=requests)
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

        def call(number, name, instruction, inputs, pool=None):
            nonlocal role
            role=number
            record(folder,"start",role,cycle)
            can_request=mode=="plan" or role!=implementer
            if role in assignments:
                inputs=dict(assignment=assignments[role],context=inputs)
                instruction+="优先完成项目经理派单，交付具体成果并逐条回应验收标准。"
            if mode in ("plan","web","mini","code") and by_id[role]["name"]=="项目经理":
                instruction+="同时交付产品需求、范围、用户路径、验收条件及分工。附加 assignments 数组，按以下成员逐一分工，给出整数 id、task、deliverable、acceptance 字符串。"+str([(p["id"],p["name"]) for p in people if p["id"]!=role])
            if mode=="plan" and by_id[role]["name"]=="程序员":
                instruction=instruction.replace("500字内","1200字内")+"按需交付架构、前后端、部署运维和集成验证方案。"
            if can_request:
                if lean:
                    other=[r["name"] for r in staffing.load(ROOT)["roles"] if r["id"] not in by_id]
                    instruction+="\n"+economy.GAPS+" 成员："+",".join(r["name"] for r in people)
                    if other:
                        instruction+=" 可调配："+",".join(other)
                else:
                    known=[(r["name"],r["duty"]) for r in staffing.load(ROOT)["roles"]]
                    instruction+=f"\n{staffing.POLICY}\n本项目成员 {[r['name'] for r in people]}，可用岗位库 {known}。"
                    instruction+="仅当本项目成员确实无法完成时才附加 missing_roles 数组。可复用的未参与岗位使用原名和 duty，否则按上述缺口格式。"
            if pool:
                return pool.submit(ask,name,instruction,inputs,folder,by_id[role],mode)
            return complete(number,ask(name,instruction,inputs,folder,by_id[role],mode))

        def complete(number,answer):
            nonlocal role
            role=number
            can_request=mode!="race" or role!=implementer
            if role in assignments and not any(answer.get(k) for k in ("summary","deliverables")):
                raise ValueError(f"{by_id[role]['name']}未提交派单成果")
            record(folder,"output",role,cycle,{k:v for k,v in answer.items() if k!="html"})
            if mode in ("web","plan","mini","code") and role==lead and isinstance(answer.get("assignments"),list):
                for item in answer["assignments"]:
                    if not isinstance(item,dict):
                        continue
                    target=item.get("id")
                    if type(target) is int and target!=lead and target in initial and all(isinstance(item.get(k),str) and item[k].strip() for k in ("task","deliverable","acceptance")):
                        assignments[target]=item
                        record(folder,"assignment",lead,cycle,item)
                snapshot()
            if can_request:
                register(requests=answer.get("missing_roles"),context=answer)
            return answer

        executed=set()
        def specialists():
            nonlocal role
            while True:
                ready=[p["id"] for p in people if p["id"] not in executed and
                       (p["id"] not in stages.values() if mode=="race" else
                        (p["id"] in initial or p["id"] in assignments) and (mode=="plan" or p["id"]!=3))]
                if not ready:
                    break
                # 规划先行，独立专业岗位读取同一份上游快照，集成与最终审核随后执行。
                tail={1,3,4} if mode=="plan" else {1,3}
                group=[i for i in ready if i not in tail][:workers]
                if ready[0]==1 or not group:
                    group=ready[:1]
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    jobs={}
                    for i in group:
                        if mode=="race":
                            text="根据你的岗位职责提出本关卡专业建议。返回 summary、deliverables 和 handoff 字段，300字内。"
                            data=[task,prd,list(outputs),feedback]
                        else:
                            text="基于项目需求和前序成果，完成你的专业部分。输出 summary 摘要、deliverables 具体交付清单及细节、handoff 交接建议，500字内。"
                            if mode=="web":
                                text+="为单文件离线 HTML 应用提供可实施的规格。测试岗位给出验收路径，不得声称已经运行。"
                            if mode in ("mini","code"):
                                text+="为完整项目代码提供可实现的规格和验收条件，不得声称已运行。"
                                if mode=="mini":
                                    text+="目标为微信原生小程序。"
                            data=dict(task=task,previous=list(outputs))
                            if parent:
                                text+="仅评估本次增量需求和回归风险，沿用已有设计与分工，不重新规划项目。"
                                data.update(requirements=requirements,base=parent)
                        jobs[i]=call(i,f"role-{i}",text,data,pool)
                    from concurrent.futures import as_completed
                    mapping={v:k for k,v in jobs.items()}
                    for future in as_completed(mapping):
                        role=mapping[future]
                        answer=complete(role,future.result())
                        executed.add(role)
                        outputs.append(dict(name=by_id[role]["name"],result=answer))

        try:
            if base_commit and (mode!="web" or not (repo/".git").exists()):
                raise RuntimeError("找不到指定的应用版本，已停止优化")
            if mode=="web" and not lean and (repo/".git").exists():
                def git_read(*args):
                    return subprocess.check_output(["git",*args],cwd=repo,timeout=15).decode("utf8").replace("\r\n","\n")
                parent=git_read("rev-parse","HEAD").strip()
                if base_commit and parent!=base_commit:
                    raise RuntimeError("交付版本已变化，请刷新后重新选择")
                if not (repo/"index.html").exists() or git_read("status","--porcelain","--","index.html"):
                    raise RuntimeError("最新版本缺少应用源码或存在未提交改动，已停止优化")
                baseline=git_read("show",parent+":index.html")
                prior_spec=json.loads(git_read("show",parent+":project.json"))
                requirements=prior_spec.get("requirements") or [prior_spec["task"]]
                snapshot()
            if mode in ("plan","web","mini","code"):
                specialists()
                if mode in ("mini","code"):
                    target=miniapp if mode=="mini" else codeproject
                    prior=repo/"project.json"
                    previous={}
                    if prior.exists():
                        spec=json.loads(prior.read_text(encoding="utf8"))
                        requirements=spec.get("requirements") or [spec["task"]]
                        prefix="miniprogram/" if mode=="mini" else "source/"
                        if spec.get("target")==mode:
                            for n in spec.get("sourcePaths",[]):
                                if n.startswith(prefix) and codeproject.safe_path(n) and (repo/n).resolve().is_relative_to(repo.resolve()):
                                    previous[n.removeprefix(prefix)]=(repo/n).read_text(encoding="utf8")
                    baseline_files=previous
                    feedback=[]
                    role=3
                    for cycle in range(1,4):
                        record(folder,"start",role,cycle)
                        answer=ask(f"app-{cycle}",target.PROMPT,dict(task=task,requirements=requirements,
                                   assignment=assignments.get(3),spec=outputs,previous=previous,feedback=feedback),folder,by_id[3],mode)
                        patch=answer.get("files")
                        files={**previous,**patch} if isinstance(patch,dict) and patch else {}
                        record(folder,"output",role,cycle,dict(summary=answer.get("summary","提交项目源码")))
                        record(folder,"testing",0,cycle)
                        result=target.checks(files)
                        if files==baseline_files and files:
                            result["errors"].append("未产生源码变更")
                        save(folder/"tests.json",result)
                        record(folder,"check",0,cycle,result)
                        if not result["errors"]:
                            source_files=target.export(files)
                            outputs.append(dict(name=by_id[3]["name"],result=dict(summary=answer.get("summary","项目代码已生成"))))
                            break
                        feedback=result["errors"]
                        if files and all(codeproject.safe_path(k) and isinstance(v,str) for k,v in files.items()):
                            previous=files
                    else:
                        raise RuntimeError("工程检查未通过，未交付："+str(feedback)[:400])
                if mode=="web":
                    feedback=[]
                    for cycle in range(1,4):
                        record(folder,"start",3,cycle)
                        role=3
                        previous=folder/"index.html"
                        source=previous.read_text(encoding="utf8") if previous.exists() else ""
                        if parent:
                            source=source or baseline
                        elif not source:
                            prior=repo/"index.html"
                            if prior.exists():
                                source=prior.read_text(encoding="utf8")
                        if parent:
                            app=ask(f"app-{cycle}","在 previous 源码上仅做本次必要优化，保留其他功能、设计、离线运行和 data-smoke 按钮。禁止整页重写或外链。只返回 JSON 对象，含 summary 和 edits 数组，每项 old 为当前源码中唯一、精确、不重叠的短片段，new 为替换文本。所有片段均基于同一份 previous。",
                                    dict(task=task,requirements=requirements,assignment=assignments.get(3),spec=outputs,previous=source,feedback=feedback),folder,by_id[3],mode)
                            try:
                                html=apply_edits(source,app.get("edits"))
                                if html==baseline:
                                    raise ValueError("未保留任何优化")
                            except ValueError as exc:
                                feedback=[str(exc)]
                                record(folder,"retry",3,cycle,dict(errors=feedback,issues=[]))
                                continue
                        else:
                            app=ask(f"app-{cycle}","开发完整可运行且视觉精美的响应式单文件离线 HTML 应用。只返回 JSON 对象，其中 summary 为使用说明，html 为含 html、title、内嵌 CSS 和 JS 的完整源码。禁止外链、网络、远程资源。给一个首次打开时可直接点击并使 DOM 发生可见变化的按钮添加 data-smoke 属性，便于自动测试。若提供上一版源码，请按需求迭代。",dict(task=task,assignment=assignments.get(3),spec=list(outputs),previous=source,feedback=feedback),folder,by_id[3],mode)
                            html=app.get("html","")
                        if isinstance(html,str):
                            previous.write_text(html,encoding="utf8")
                        record(folder,"output",3,cycle,dict(summary=app.get("summary","已生成源码")))
                        record(folder,"testing",0,cycle)
                        result=company.checks(html, folder)
                        save(folder/"tests.json",result)
                        record(folder,"check",0,cycle,result)
                        if not result["errors"]:
                            outputs.append(dict(name=by_id[3]["name"],result=dict(summary=app.get("summary",""))))
                            break
                        feedback=result["errors"]
                    else:
                        raise RuntimeError("三次修改或浏览器测试未通过，未发布")
                save(folder/"project.json",dict(task=task,target=mode,sourcePaths=list(source_files or {}),baseCommit=parent,requirements=requirements+[task],outputs=outputs,assignments=list(assignments.values())))
                summary="\n\n".join(str(o["name"])+" · "+str(o["result"].get("summary",o["result"]))[:600] for o in outputs)
                if mode=="mini":
                    summary="解压后在微信开发者工具导入含 project.config.json 的根目录，选择测试号或填写自己的 AppID。源码位于 miniprogram/。仅本机存储，不含云同步。已检查："+ "、".join(result["passed"])+"。请在开发者工具中预览、真机验收。\n\n"+summary
                if mode=="code":
                    summary="工程在 source/ 目录，参见 README.md。已检查："+ "、".join(result["passed"])+"。尚未验证目标环境运行。\n\n"+summary
                release(summary)
                record(folder,"done",data="完整工程已检查并打包。" if source_files else "应用已通过浏览器冒烟测试并打包。" if mode=="web" else "项目方案已汇总并打包。")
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
                    save(folder/"tests.json",report)
                    release("运行 python game.py 开始游戏。"+str(game["title"]))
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
                msg="模型响应超过 300 秒，请检查连接后重试"
            record(folder,"error",role,cycle,msg[-600:])
            raise


def main():
    print(OUT,flush=True)
    build(" ".join(sys.argv[1:]) or TASK,OUT)
    print("验收通过，运行 python game.py 开始游戏")


if __name__=="__main__":
    main()
