"""Validate standalone text-source projects without executing model-generated code."""
import json
from pathlib import PurePosixPath
import re
import subprocess

PROMPT="""按用户指定平台与技术栈实现完整可运行项目。只输出 JSON 对象 {summary:启动与验证说明,files:{"README.md":"文件内容","src/...":"完整源码"}}。文件路径相对于工程根目录，内容均为文本字符串，路径使用英文字母、数字、下划线、短横线、点和正斜线。必须提供 README.md（依赖、启动方法、验收步骤和限制）、实际入口、业务源码、必要配置和依赖清单。禁止只返回规划、占位或伪代码。未指定平台时优先无依赖、可离线运行的浏览器工程，分离 HTML、CSS、JS。优先可运行、易验证的简洁实现。禁止写入密钥。previous 有源码时保留既有技术栈，基于现有项目只返回有变化的完整文件，未修改文件自动保留。"""
LANGUAGES=set("js mjs cjs ts tsx jsx vue svelte html htm py java kt go rs c cpp cs php dart swift rb lua gd cc kts scala m mm wxml axaml fs ex exs r sh".split())

def safe_path(name):
    return isinstance(name,str) and len(name)<=180 and all(
        re.fullmatch(r"[a-zA-Z0-9_@-][a-zA-Z0-9_.@-]*",part) and not part.endswith(".") and
        not re.fullmatch(r"con|prn|aux|nul|(?:com|lpt)[0-9]",part.split('.')[0],re.I)
        for part in name.split("/"))

def checks(files):
    passed=[]
    try:
        if not isinstance(files,dict) or not 1<=len(files)<=150:
            raise ValueError("必须交付 files 源码对象，最多150个文件")
        if any(not safe_path(n) or not isinstance(v,str) or len(v)>500000 for n,v in files.items()):
            raise ValueError("文件路径或内容格式不合法")
        if len(set(k.lower() for k in files))!=len(files):
            raise ValueError("文件名大小写冲突")
        if not files.get("README.md","").strip() or not any(n.split(".")[-1].lower() in LANGUAGES and v.strip() for n,v in files.items()):
            raise ValueError("缺少 README.md 或可运行源码")
        passed.append("源码与运行说明")
        for n,v in files.items():
            ext=PurePosixPath(n).suffix.lower()
            if ext==".json":
                json.loads(v)
            if ext==".py":
                compile(v,n,"exec")
            if ext in (".js",".cjs",".mjs"):
                r=subprocess.run(["node","--check","--input-type="+("commonjs" if ext==".cjs" else "module")],
                                 input=v.encode(),capture_output=True,timeout=10)
                if r.returncode:
                    raise ValueError(n+" "+r.stderr.decode(errors="replace")[:400])
            if ext in (".json",".py",".js",".cjs",".mjs") and ext+" 语法" not in passed:
                passed.append(ext+" 语法")
        return dict(errors=[],passed=passed)
    except (ValueError,TypeError,OSError,SyntaxError,subprocess.TimeoutExpired) as exc:
        return dict(errors=[str(exc)],passed=passed)

def export(files):
    return {"source/"+n:v for n,v in files.items() if safe_path(n)}
