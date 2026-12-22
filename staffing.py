"""本机岗位库与项目配岗。岗位 ID 不随显示名变化。"""
import json
import re
import unicodedata
import threading
from role_guides import GUIDES, prompt
from journal import exclusive

_WRITE=threading.Lock()

CORE = [
    ("项目经理","拆解里程碑、分配任务并确定验收标准"),
    ("产品经理","明确用户场景、功能范围及产品需求"),
    ("程序员","制定实现方案，编写关卡规则和计分逻辑"),
    ("测试员","设计验收用例，审核交付物并指出问题"),
]
BASE = {
    1: ("项目经理","负责产品规划、需求分析、任务分配、进度跟踪与最终验收"),
    3: ("程序员","全能开发，负责架构、前端、后端、数据、部署及运维"),
    4: ("测试工程师","设计风险驱动的测试用例，核验交付证据并跟踪缺陷回归"),
    5: ("UI 设计师","制定界面布局、组件规范、状态反馈和多端适配方案"),
}
DEFAULT_IDS=(1,3,4)
POLICY = """先按交付物匹配整个岗位库，优先复用本项目成员和已有的跨职能岗位。
项目经理兼产品、策划、玩法、数值和文案；程序员兼架构、客户端、网络、数据、前后端和运维；
UI 设计师兼交互、视觉、基础美术与动效；测试工程师负责各类验证。
只要这些岗位能协作完成就不新增。不得按项目类型、细小工序、工具或职级拆岗。
只有不可省略的专业成果确实无法覆盖时才提议新增。合并相近职责，按能力领域提出可跨项目复用的综合岗。
每个新增建议必须含 name、duty、deliverable（具体必需成果）、gap（逐项说明现有能力为什么不足）。
已有岗位能做时仅引用原名，不要虚构缺口。"""

# 常规工作交给现有综合岗位。项目类型只影响推荐，不直接创建岗位。
GENERAL = (
    (4,r"测试|验收|质量保障|质保|自动化验证|^qa"),
    (5,r"ui|ux|交互|界面|视觉设计|平面设计|图标|排版|动效|原型|美工"),
    (3,r"开发|程序|软件工程师|数据工程|数据库|全栈|系统集成|移动应用|ios|android|安卓|架构|运维|网络|客户端|移动端|算法|数据库|服务端|技术美术|引擎|脚本|编程|部署|技术支持"),
    (1,r"策划|产品|项目管理|游戏设计|游戏规则|玩法|关卡|数值|剧情|文案|战斗设计|节奏顾问|用户研究"),
)
# 只有明确的专业缺口才使用下列跨职能模板。
DOMAINS = (
    ("综合美术设计师","统筹概念原画、角色与场景、三维建模、材质灯光、动画及特效，制定资产制作与验收规范",
     r"美术|原画|概念设计|模型师|插画|场景设计|角色设计|建模|材质|绑定师|动画|特效|灯光|三维|3d美"),
    ("音频制作师","统筹配乐、作曲、音效、录音、混音与音频资产交付，定义播放事件和验收规范",
     r"音频|音效|音乐|配乐|混音|录音|作曲|声音设计|拟音"),
    ("内容与本地化专员","负责多语言翻译、术语管理、文化适配、内容校对和本地化验收",
     r"翻译|本地化|译员|译审|多语言校对"),
)
ALIASES={"软件架构师":"架构师","系统架构师":"架构师","前端开发工程师":"前端工程师","后端开发工程师":"后端工程师","运维":"运维工程师","qa工程师":"测试员","软件测试工程师":"测试员","界面设计师":"ui设计师","ui设计":"ui设计师","游戏策划":"游戏设计师","游戏原画师":"原画师","场景美术师":"场景设计师","游戏场景设计师":"场景设计师","关卡策划":"关卡设计师","测试工程师":"测试员"}

def key(name):
    value=re.sub(r"[\s_-]+","",unicodedata.normalize("NFKC",name).casefold())
    return ALIASES.get(value,value)

def owner(name):
    """合并后的职责只分给项目经理或程序员，保留原有历史编号。"""
    value=key(name)
    if re.fullmatch(r"(产品经理|产品负责人|产品策划|productmanager)",value):
        return 1
    if re.fullmatch(r"(?:资深|高级|软件|系统|技术|解决方案|云|应用|web|服务器|游戏|客户端|平台|全栈)*(?:架构|前端|后端|前后端|服务端|运维|devops|sre|全栈|frontend|backend|architect)(?:开发|设计|部署)?(?:师|人员|程序员|工程师|负责人|专家|engineer)?",value):
        return 3
    if value=="全能程序员":
        return 3

def profile(name,duty):
    canonical=next((n for n in GUIDES if key(n)==key(name)),name)
    return dict(name=name,duty=duty,model="",prompt=prompt(name,duty,canonical))

def defaults():
    return [dict(profile(*row),id=i) for i,row in BASE.items()]

def historical():
    return [dict(name=name,duty=duty,id=i) for i,(name,duty) in enumerate(CORE,1)]

def load(root):
    path=root/"roles.json"
    if not path.exists():
        return dict(version=4,next=10,roles=defaults())
    db=json.loads(path.read_text(encoding="utf8"))
    if db.get("version",1)<3:
        rows=[r for r in db["roles"] if r["id"]!=2 and (r["id"] in DEFAULT_IDS or not owner(r["name"]))]
        for row in rows:
            i=row["id"]
            if i in (1,3):
                name,duty=BASE[i]
                old=row["prompt"]
                row.update(name=name,duty=duty,prompt=profile(name,duty)["prompt"])
                if not old.startswith(("你是本项目的","你是一名资深")):
                    row["prompt"]+="\n原有补充要求："+old
            elif row["name"]=="测试员":
                row["name"]="测试工程师"
                if row["duty"]==CORE[3][1]:
                    row["duty"]=BASE[4][1]
        if db.get("version",1)<2 and not any(key(r["name"])=="ui设计师" for r in rows):
            rows.append(dict(profile(*BASE[5]),id=db["next"]))
            db["next"]+=1
        db.update(version=3,roles=rows)
    if db["version"]<4:
        # 只替换旧版本附带的固定示例，保留其他自定义内容。
        for row in db["roles"]:
            for old,new in {'赛车任务严格遵循引擎字段及公式语法，核算起点、终点和速度边界，检查每波可通行车道及连续换道时间。': '按当前项目的接口、数据格式和业务约束验证关键路径，检查边界值与异常恢复。', '赛车审核核对引擎实测、公式边界及玩家通路，实测错误必须驳回。': '核对实测结果与验收条件，未满足关键要求时指出阻塞问题。', '遵守当前任务的输出约束，赛车任务只交付引擎要求的字段。': '遵循本次项目的技术规范与交付格式。'}.items():
                row["prompt"]=row["prompt"].replace(old,new)
        db["version"]=4
    return db

def validate(obj):
    out={}
    for field,size in (("name",32),("model",100),("prompt",4000),("duty",500)):
        value=obj.get(field,"")
        if not isinstance(value,str) or len(value.strip())>size or (field!="model" and not value.strip()):
            raise ValueError("请填写岗位名称、职责和提示词，并检查长度")
        out[field]=value.strip()
    if not key(out["name"]) or not re.fullmatch(r"[\w +.\-/（）()·]+",out["name"]):
        raise ValueError("岗位名称包含无效字符")
    if out["model"] and not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:/-]*",out["model"]):
        raise ValueError("请输入有效的 Codex 模型 ID，或留空使用默认模型")
    return out

def suggest(task,rows):
    """仅从已有人员中匹配。未明确要求的专业生产工作留给项目评估。"""
    text=key(task)
    core=set(DEFAULT_IDS)
    if re.search("3d|app|应用|小程序|网页|网站|游戏|手游|端游|界面|ios|android|塔防|rpg|赛车|交互|设计|视觉|仪表盘|后台|动画|原画|建模",text):
        core.update(r["id"] for r in rows if key(r["name"])=="ui设计师" or r["id"]==5)
    picks=[r for r in rows if r["id"] in core or key(r["name"]) in text]
    for name,_,pattern in DOMAINS:
        needs=set(re.findall(pattern,text))
        if not needs or any(all(n in key(r["name"]+r["duty"]) for n in needs) for r in picks):
            continue
        options=[r for r in rows if r not in picks and
                 (r["name"]==name or all(n in key(r["name"]+r["duty"]) for n in needs))]
        if options:
            picks.append(options[0])
    return picks


def candidates(items,rows):
    """先复用同名、同职责和综合岗位，再按未覆盖领域合并建议。"""
    if not isinstance(items,list):
        return []
    found={}
    for item in items[:8]:
        if not isinstance(item,dict):
            continue
        try:
            fields=validate(dict(name=item.get("name"),duty=item.get("duty"),prompt="待生成"))
        except ValueError:
            continue
        name,duty=fields["name"],fields["duty"]
        label=key(name)
        direct=owner(name) or next((i for i,pat in GENERAL if re.search(pat,label)),None)
        domain=next((d for d in DOMAINS if re.search(d[2],label)),None)
        if domain and not direct:
            # 优先选择有明确领域能力的综合岗，保留已有的专岗作为备选。
            existing=next((r for r in rows if key(r["name"])==key(domain[0])),None)
            terms=re.findall(domain[2],label)
            existing=existing or next((r for r in rows if all(t in key(r["name"]+r["duty"]) for t in terms)),None)
        else:
            existing=None
        if direct:
            existing=next((r for r in rows if r["id"]==direct),None)
        stem=re.sub(r"(设计师|工程师|专员|专家|顾问|师)$","",label)
        existing=existing or next((r for r in rows if key(r["name"])==label or
            (len(stem)>=2 and stem in key(r["duty"])) or
            (len(key(duty))>=4 and key(duty) in key(r["duty"]))),None)
        if existing:
            found[key(existing["name"])]=existing
            continue
        if not all(isinstance(item.get(f),str) and item[f].strip() not in ("","无","无缺口","暂无","不需要","无需新增") for f in ("gap","deliverable")):
            continue
        if direct:
            name,duty=BASE[direct]
        elif domain:
            name,duty=domain[:2]
        found.setdefault(key(name),profile(name,duty))
    return list(found.values())


def update(root,action,obj,extra=()):
    with _WRITE, exclusive(root/".staff"):
        return _update(root,action,obj,extra)

def _update(root,action,obj,extra):
    db=load(root)
    rows=db["roles"]
    existing={r["id"]:r for r in rows}
    selected=[]
    added=[]
    def insert(data,number=None,auto=False):
        row=validate(data)
        target=owner(row["name"])
        if target and target!=number:
            if not auto:
                raise ValueError("该职责已由"+BASE[target][0]+"承担")
            if target in existing:
                selected.append(target)
                return
            row=profile(*BASE[target])
        found=next((r for r in rows if key(r["name"])==key(row["name"])),None)
        if found and found["id"]!=number:
            if auto:
                selected.append(found["id"])
                return
            raise ValueError("已有同名或同义岗位")
        if number is not None:
            existing[number].update(row)
            return
        reserved=next((r["id"] for r in defaults()[:3] if key(r["name"])==key(row["name"])),None)
        if reserved and reserved not in existing:
            number=reserved
        else:
            number=db["next"]
            db["next"]+=1
        rows.append(dict(row,id=number))
        existing[number]=rows[-1]
        added.append(row["name"])
        selected.append(number)
    if action in ("discover","staff"):
        if action=="staff":
            selected.extend(r["id"] for r in suggest(obj["task"],rows))
        for row in candidates(list(extra),rows):
            insert(row,auto=True)
        if not added:
            return dict(roles=rows,added=[],selected=list(dict.fromkeys(selected)))
    elif action=="add":
        if not obj.get("prompt","").strip() and obj.get("name") and obj.get("duty"):
            obj=dict(obj,prompt=profile(obj["name"],obj["duty"])["prompt"])
        insert(obj)
    elif action=="initialize":
        pass
    elif action in ("edit","delete"):
        i=obj.get("id")
        if type(i)!=int or i not in existing:
            raise ValueError("岗位已不存在")
        if action=="delete":
            rows.remove(existing[i])
        else:
            insert(obj,i)
    else:
        raise ValueError("未知操作")
    rows.sort(key=lambda r:r["id"])
    tmp=root/"roles.json.tmp"
    tmp.write_text(json.dumps(db,ensure_ascii=False,indent=2),encoding="utf8")
    tmp.replace(root/"roles.json")
    return dict(roles=rows,added=added,selected=list(dict.fromkeys(selected)))

def resolve(root,task="",requests=None):
    """运行时尊重已勾选的名单，按明确的交付缺口补充成员。"""
    if not isinstance(requests,list) or not requests:
        return [],[]
    result=update(root,"discover",{},requests)
    selected=set(result["selected"])
    return result["added"],[r for r in result["roles"] if r["id"] in selected]

def discover(root,task="",requests=None):
    return resolve(root,task,requests)[0]
