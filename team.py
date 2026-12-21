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

def ask(role, instruction, data, folder):
    print(">>",role,flush=True)
    prompt = f"你是独立的{role}。禁止使用工具或读写文件。只输出一个JSON对象，无Markdown。中文简洁回答。\n{SPEC}\n{instruction}\n输入资料：{json.dumps(data,ensure_ascii=False)}"
    path = folder/(role+".json")
    proc = subprocess.run([cli(),"exec","--ephemeral","--skip-git-repo-check","-s","read-only","-c",'model_reasoning_effort="low"',"-o",str(path),"-"],input=prompt.encode(),cwd=folder,capture_output=True,timeout=180)
    if proc.returncode:
        raise RuntimeError(proc.stderr.decode(errors="replace")[-1000:])
    obj=json.loads(path.read_text(encoding="utf-8-sig").strip().removeprefix("```json").removesuffix("```"))
    if not isinstance(obj,dict):
        raise ValueError("需要 JSON 对象")
    save(path,obj)
    return obj

def save(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf8")


def build(task, folder):
    with exclusive(folder.parent):
        folder.mkdir()
        record(folder,"task",data=task)
        role, cycle = 0, 1

        def call(number, name, instruction, inputs):
            nonlocal role
            role=number
            record(folder,"start",role,cycle)
            answer=ask(name,instruction,inputs,folder)
            record(folder,"output",role,cycle,answer)
            return answer

        try:
            plan=call(1,"01项目经理","制定分工和验收目标，字段tasks和checks，各3项，总计150字内。",task)
            prd=call(2,"02产品经理","给出可执行的产品需求，字段title,goal,lives,difficulty,acceptance。难度描述明确，200字内。",[task,plan])
            feedback=[]
            for cycle in range(1,4):
                game=call(3,f"03程序员-{cycle}","按照产品需求和反馈实现完整关卡与三个公式，只返回引擎规定的7字段JSON。",[task,prd,feedback])
                role=0
                report=simulate(game)
                save(folder/f"实测-{cycle}.json",report)
                record(folder,"report",0,cycle,report)
                qa=call(4,f"04测试员-{cycle}","审核需求、关卡、公式与引擎实测。仅审查关卡可控制的部分。返回pass布尔值和issues字符串数组。有实测错误必须拒绝，符合要求则通过。",[prd,game,report])
                if not report["errors"] and qa.get("pass") is True:
                    role=0
                    temp=folder/"approved.json"
                    save(temp,game)
                    temp.replace(ROOT/"track.json")
                    record(folder,"done",0,cycle)
                    return
                feedback=[game,report,qa]
                if cycle<3:
                    record(folder,"retry",4,cycle,dict(errors=report["errors"],issues=qa.get("issues")))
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
