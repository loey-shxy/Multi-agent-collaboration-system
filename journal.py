from contextlib import contextmanager
import os
import json
import time


@contextmanager
def exclusive(folder):
    folder.mkdir(parents=True, exist_ok=True)
    with (folder/".build.lock").open("a+b") as f:
        f.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("已有团队任务运行中") from exc
        yield


def record(folder, kind, role=0, cycle=1, data=None):
    event=dict(at=time.time(), kind=kind, role=role, cycle=cycle, data=data)
    with (folder/"events.jsonl").open("a",encoding="utf8") as f:
        f.write(json.dumps(event,ensure_ascii=False)+"\n")


def history(folder):
    path=folder/"events.jsonl"
    if path.exists():
        lines=path.read_bytes().splitlines(keepends=True)
        return [json.loads(line) for line in lines if line.endswith(b"\n")]
    # 第一版只有岗位输出，按文件修改时间还原交接，不推断开始时间或发布动作。
    events=[]
    for path in sorted(folder.glob("*.json"),key=lambda p:p.stat().st_mtime):
        prefix,_,suffix=path.stem.partition("-")
        role={"01项目经理":1,"02产品经理":2,"03程序员":3,"04测试员":4,"实测":0}.get(prefix)
        if role is None:
            continue
        try:
            data=json.loads(path.read_text(encoding="utf-8-sig"))
            events.append(dict(at=path.stat().st_mtime,kind="output" if role else "report",
                               role=role,cycle=int(suffix or 1),data=data))
        except ValueError:
            continue
    return events
