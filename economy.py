"""Build concise role-specific inputs without changing stored profiles or artifacts."""
import json
import staffing

BRIEFS={
    "项目经理":"兼产品，明确核心路径、范围、边界和可测验收条件。按交付物派单，合并相关工作。",
    "UI 设计师":"给出可实施的布局、尺寸、色彩、响应式规则与关键交互状态，兼顾可访问性。",
    "测试工程师":"优先验证关键流程、边界和失败恢复。用步骤及预期结果描述用例，区分实测与待测，列出阻塞缺陷。",
    "程序员":"全栈负责实现和集成，覆盖异常、状态与边界。满足验收，代码简洁可维护，保留所有必要功能。",
}
GAPS="优先兼任并复用现有岗位。必要缺口才附 missing_roles 数组，每项 name,duty,deliverable,gap，说明现有团队无法交付的原因，合并同类专长。"
CLI=["--no-subagents","-c",'model_reasoning_effort="low"','-c','web_search="disabled"']
for feature in ("apps","plugins","image_generation","shell_tool","view_image","sleep_tool"):
    CLI.extend(["--disable",feature])

def encode(data):
    return json.dumps(data,ensure_ascii=False,separators=(",",":"))

def compact(data):
    if isinstance(data,list):
        return [compact(v) for v in data]
    if not isinstance(data,dict):
        return data
    result={}
    for key,value in data.items():
        if key in ("previous","feedback","assignment","spec") and not value:
            continue
        if key=="result" and "name" in data and isinstance(value,dict):
            # Individual assignments are passed separately. Keep the substantive handoff.
            value={k:v for k,v in value.items() if k not in ("assignments","missing_roles")}
        if key=="context" and "request" in data and isinstance(value,dict):
            value={k:v for k,v in value.items() if k not in ("missing_roles","assignments")}
        result[key]=compact(value)
    return result

def compose(person,instruction,data,spec,context,role):
    name=person["name"]
    guide=person["prompt"]
    if name in BRIEFS and guide==staffing.profile(name,person["duty"])["prompt"]:
        guide=BRIEFS[name]
    condensed=instruction.replace("500字内","180字内").replace("1200字内","500字内").replace("300字内","150字内")
    if role.startswith("app-"):
        condensed+="使用精简原生代码，避免重复样式和冗余注释。仅说明用法，勿截断源码。"
    return "\n".join(x for x in (
        f"{name}：{person['duty']}。{guide}",
        "禁用工具和文件操作。只输出紧凑JSON对象，中文简答，不重复输入，不虚构实测。",
        spec,condensed,encode(compact(data)),("参考："+context if context else "")
    ) if x)
