"""Native WeChat projects. Model responses are data, never build commands."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

PROMPT="""交付可直接导入微信开发者工具的原生微信小程序。只输出 JSON 对象 {summary:中文使用说明,files:{"app.js":"完整源码字符串",...}}。所有文件内容包括 JSON 配置必须为字符串，不得仅交付计划。
必须有 app.js、app.json、app.wxss 和 pages 下每个页面同名的 .js .json .wxml .wxss，允许 utils/*.js。目录名和文件名只用英文字母数字下划线短横线。无需 project.config.json，平台生成。仅使用原生 Page、App、wx API 和本机同步存储，无网络、外链、云服务、插件或外部资源。WXML 不调用函数，使用简单表达式与 bindtap 等事件。按需采用单页多视图。精美专业、中文、适配窄屏，有空态、表单校验、保存失败提示和确认删除。数据跨启动保留。日期按本地年月日，天数按自然日含首日，刷新跨日。previous 有源码时只返回新增或修改的文件，未修改文件自动保留。"""

def wants_mini(task):
    return bool(re.search(r"微信\s*小程序|小程序|weixin\s*mini\s*program|wechat\s*mini\s*program",task,re.I))

def config():
    return json.dumps(dict(appid="touristappid",compileType="miniprogram",projectname="miniapp",
                           miniprogramRoot="miniprogram/",setting=dict(es6=True,minified=False)),indent=2)

def validate(files):
    if not isinstance(files,dict) or not files or len(files)>100:
        raise ValueError("必须提供 files 源码对象，最多 100 个文件")
    if len(set(k.lower() for k in files))!=len(files):
        raise ValueError("文件名大小写冲突")
    for name,body in files.items():
        if not re.fullmatch(r"app\.(js|json|wxss)|(?:pages|utils)/(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+\.(js|json|wxml|wxss)",name) or any(
                re.fullmatch(r"con|prn|aux|nul|(?:com|lpt)[0-9]",part.split('.')[0],re.I) for part in name.split('/')):
            raise ValueError("不支持的源码路径 "+name[:120])
        if not isinstance(body,str) or not body.strip() or len(body)>300000:
            raise ValueError(name+" 应为非空源码字符串")
        if name.endswith(".json") and not isinstance(json.loads(body),dict):
            raise ValueError(name+" 需要 JSON 对象")
    for name in ("app.js","app.json","app.wxss"):
        if name not in files:
            raise ValueError("缺少 "+name)
    if not re.search(r"\bApp\s*\(",files["app.js"]):
        raise ValueError("app.js 未注册 App")
    pages=json.loads(files["app.json"]).get("pages")
    if not isinstance(pages,list) or not pages:
        raise ValueError("app.json 需要 pages 数组")
    for p in pages:
        if not isinstance(p,str) or not p.startswith("pages/"):
            raise ValueError("页面路径必须以 pages/ 开头")
        for ext in (".js",".json",".wxml",".wxss"):
            if p+ext not in files:
                raise ValueError("页面缺少 "+p+ext)
        js=files[p+".js"]
        if not re.search(r"\bPage\s*\(",js) or "<" not in files[p+".wxml"]:
            raise ValueError(p+" 缺少页面实现")
        for handler in re.findall(r"""(?:bind|catch):?[\w-]+\s*=\s*["'](\w+)["']""",files[p+".wxml"]):
            if not re.search(r"\b"+re.escape(handler)+r"\s*[:(]",js):
                raise ValueError(p+" 未定义事件 "+handler)

def checks(files):
    passed=[]
    try:
        validate(files)
        passed.append("工程结构、JSON、页面和事件绑定")
        tools=Path(os.environ.get("ProgramFiles(x86)",r"C:\Program Files (x86)"))/"Tencent/微信web开发者工具/resources/app.asar.unpacked/node_modules/wcc-exec"
        with tempfile.TemporaryDirectory() as tmp:
            for name,body in files.items():
                path=Path(tmp)/name
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_text(body,encoding="utf8")
            def check(cmd):
                r=subprocess.run(cmd,cwd=tmp,capture_output=True,timeout=15)
                if r.returncode:
                    raise ValueError(cmd[-1]+" 编译失败 "+(r.stderr or r.stdout).decode(errors="replace")[:450])
            for name in files:
                if name.endswith(".js"):
                    check(["node","--check",name])
            passed.append("JavaScript 语法")
            for exe,suffix in [("wcc.exe",".wxml"),("wcsc.exe",".wxss")]:
                if (tools/exe).is_file():
                    check([str(tools/exe)]+["./"+k for k in files if k.endswith(suffix)])
                    passed.append(suffix[1:].upper()+" 编译")
        return dict(errors=[],passed=passed)
    except (ValueError,TypeError,OSError,subprocess.TimeoutExpired) as exc:
        return dict(errors=[str(exc)],passed=passed)

def export(files):
    validate(files)
    return {"project.config.json":config(),**{"miniprogram/"+k:v for k,v in files.items()}}
