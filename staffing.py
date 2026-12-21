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
CATALOG = [
    ("UI 设计师","设计页面布局、组件状态、配色和适配规范","app|应用|小程序|网页|网站|游戏|手游|端游|界面|ios|android|塔防|rpg|赛车"),
    ("交互设计师","设计用户流程、手势、导航和异常反馈","app|移动应用|小程序|交互|ios|android"),
    ("移动端工程师","规划客户端架构、离线存储、设备适配和发布","app|移动应用|手游|安卓|ios|android"),
    ("游戏设计师","设计核心玩法、循环、胜负条件与反馈","游戏|手游|端游|塔防|rpg|赛车|关卡"),
    ("原画师","制定美术风格、造型轮廓、材质和色板方案","游戏|手游|端游|塔防|rpg|赛车|原画"),
    ("场景设计师","规划环境构图、地标、动线和光照","游戏|手游|端游|塔防|rpg|赛车|场景"),
    ("关卡设计师","规划关卡节奏、地图布局和挑战梯度","游戏|手游|端游|塔防|rpg|赛车|关卡"),
    ("数值策划","制定成长曲线、资源产出及难度参数","塔防|rpg|数值|养成|战斗|经济系统|难度"),
    ("角色设计师","设计角色外观、动作特征和角色差异","角色|人物|英雄|rpg"),
    ("音效设计师","编制环境声、事件音效和混音需求","游戏|手游|端游|塔防|rpg|赛车|音效"),
    ("剧情策划","编排世界观、剧情分支和人物对白","剧情|叙事|rpg|冒险"),
    ("3D 建模师","定义模型结构、面数预算和贴图规格","3d|三维|建模"),
    ("动画设计师","规划关键帧、动作衔接与动画状态","动画|动作游戏|动效"),
    ("网络工程师","规划联机协议、延迟补偿和状态同步","联机|多人在线|实时对战"),
]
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

def suggest(task):
    text=unicodedata.normalize("NFKC",task).casefold()
    if re.search("塔防|手游|端游|rpg|赛车|roguelike|平台跳跃|消消乐|策略战棋|横版闯关",text):
        text+=" 游戏"
    if re.search("手机应用|移动应用|安卓|android|ios|客户端应用",text):
        text+=" app"
    return [profile(name,duty) for name,duty,pattern in CATALOG if re.search(pattern,text) or key(name) in key(text)]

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
    if action=="discover":
        for r in extra:
            insert(r,auto=True)
        if not added and (root/"roles.json").exists():
            return dict(roles=rows,added=[],selected=selected)
    elif action=="staff":
        for r in defaults()[:3]:
            if r["id"] not in existing:
                insert(r,auto=True)
        selected.extend(i for i in DEFAULT_IDS if i in existing)
        for r in [*suggest(obj["task"]),*extra]:
            insert(r,auto=True)
        selected.extend(r["id"] for r in rows if key(r["name"]) in key(obj["task"]))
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
    """返回需求中新建的岗位，以及执行期间明确请求的已有岗位。"""
    candidates=suggest(task) if task else []
    if isinstance(requests,list):
        for item in requests[:8]:
            if not isinstance(item,dict):
                continue
            try:
                fields=validate(dict(name=item.get("name"),duty=item.get("duty"),prompt="待生成"))
                candidates.append(profile(fields["name"],fields["duty"]))
            except ValueError:
                continue
    if not candidates:
        return [], []
    result=update(root,"discover",{},candidates)
    selected=set(result["selected"])
    rows=[r for r in result["roles"] if r["id"] in selected
          and (not task or r["name"] in result["added"])]
    return result["added"],rows

def discover(root,task="",requests=None):
    return resolve(root,task,requests)[0]
