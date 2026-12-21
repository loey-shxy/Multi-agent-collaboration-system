import ast
import operator
import math

OPS={ast.Add:operator.add, ast.Sub:operator.sub, ast.Mult:operator.mul, ast.Div:operator.truediv}
def formula(source):
    if type(source)!=str or len(source)>100:
        raise ValueError("公式过长或格式错误")
    tree=ast.parse(source,mode="eval").body
    def calc(t,p,v):
        if isinstance(t,ast.Constant) and type(t.value) in (int,float):
            return float(t.value)
        if isinstance(t,ast.Name):
            return {"p":p,"v":v}[t.id]
        if isinstance(t,ast.BinOp):
            return OPS[type(t.op)](calc(t.left,p,v),calc(t.right,p,v))
        raise ValueError("不支持的运算")
    return lambda p,v:calc(tree,p,v)

def require(ok,msg):
    if not ok:
        raise ValueError(msg)

def verify(g):
    result={"errors":[]}
    try:
        require(set(g)==set("title goal lives waves cruise gap points".split()),"字段错误")
        require(isinstance(g["title"],str) and 2<=len(g["title"])<=8,"标题错误")
        for k,a,b in [("goal",1200,3000),("lives",2,5)]:
            require(type(g[k])==int and a<=g[k]<=b,k+" 超出范围")
        w=g["waves"]
        require(type(w)==list and 12<=len(w)<=24 and all(type(x)==int and 1<=x<=6 for x in w),"车流格式错误")
        require(all(x in [1,2,4] for x in w[:3]) and all(any(x&b for x in w) for b in [1,2,4]),"初始单车或覆盖不合格")
        for key,a,b in [("cruise",30,52),("gap",1.25,2.5),("points",10,200)]:
            fn=formula(g[key])
            rows=[[fn(i/100,v) for v in range(20,61)] for i in range(101)]
            vals=sum(rows,[])
            require(all(a<=x<=b for x in vals),key+" 范围错误")
            result[key]=[min(vals),max(vals)]
            if key=="points":
                require(all(all(y>x for x,y in zip(r,r[1:])) for r in rows),"分数需随速度提高")
            else:
                sign,delta=(1,8) if key=="cruise" else (-1,0.35)
                for col in zip(*rows):
                    require(sign*(col[-1]-col[0])>=delta-1e-8 and all(sign*(y-x)>=-1e-8 for x,y in zip(col,col[1:])),key+" 难度曲线不合格")
    except Exception as exc:
        result["errors"].append(str(exc))
    return result

class Race:
    def __init__(self,g):
        self.g=g
        self.rules={key:formula(g[key]) for key in ("cruise","gap","points")}
        self.lives=g["lives"]
        self.state="ready"
        self.lane=self.x=1
        self.speed=self.rules["cruise"](0,30)
        self.distance=self.score=self.flash=self.wave=self.elapsed=0
        self.timer=0.5
        self.cars=[]

    def press(self,key):
        if key=="r":
            self.__init__(self.g)
            self.state="running"
        elif key=="space":
            if self.state in ("won","lost"):
                self.__init__(self.g)
            self.state="paused" if self.state=="running" else "running"
        elif self.state=="running":
            self.lane=max(0,min(2,self.lane+{"left":-1,"right":1}.get(key,0)))

    def tick(self,dt,throttle=0):
        if self.state!="running":
            return
        self.elapsed+=dt
        p=self.distance/self.g["goal"]
        def rule(key,lo,hi):
            try:
                return min(hi,max(lo,self.rules[key](p,self.speed)))
            except ArithmeticError:
                return (lo+hi)/2
        target=60 if throttle>0 else 20 if throttle<0 else rule("cruise",30,52)
        self.speed+=max(-30*dt,min(23*dt,target-self.speed))
        self.distance+=self.speed*dt
        self.score+=rule("points",10,200)*dt
        self.flash=max(0,self.flash-dt)
        self.x+=max(-5*dt,min(5*dt,self.lane-self.x))
        self.timer-=dt
        if self.timer<=0:
            waves=self.g["waves"]
            mask=waves[self.wave%len(waves)]
            self.cars.extend([[i,0.] for i in range(3) if mask&(1<<i)])
            self.wave+=1
            self.timer+=rule("gap",1.25,2.5)
        for car in self.cars:
            car[1]+=dt*(0.27+self.speed*0.003)
            if abs(car[1]-1)<0.075 and abs(car[0]-self.x)<0.55 and not self.flash:
                self.lives-=1
                self.flash=0.85
                self.speed=20
        self.cars=[c for c in self.cars if c[1]<1.27]
        if self.lives<=0:
            self.state="lost"
        elif self.distance>=self.g["goal"]:
            self.distance=self.g["goal"]
            self.state="won"

def simulate(g):
    report=verify(g)
    if report["errors"]:
        return report
    try:
        r=Race(g)
        r.press("space")
        r.press("left")
        for _ in range(50):
            r.tick(.01,1)
        require(r.x==0 and r.speed>30,"换道或加速失败")
        before=r.speed
        r.tick(.01,-1)
        require(r.speed<before,"刹车失败")
        r.press("space")
        d=r.distance
        r.tick(.1)
        require(r.distance==d,"暂停失败")
        r.press("r")
        for n in range(g["lives"]):
            r.cars=[[1,1]]
            r.flash=0
            r.tick(.01)
            require(r.lives==g["lives"]-n-1,"扣血失败")
        require(r.state=="lost","失败判定错误")
        r.press("r")
        require(r.lives==g["lives"] and not r.cars and r.score==0,"重开失败")
        for _ in range(16000):
            if r.state!="running":
                break
            upcoming=[z for lane,z in r.cars if z<1.075]
            if upcoming:
                front=max(upcoming)
                blocked={lane for lane,z in r.cars if z==front}
                if r.lane in blocked:
                    goal=min(set(range(3))-blocked,key=lambda x:abs(x-r.lane))
                    r.press("left" if goal<r.lane else "right")
            r.tick(.01)
        require(r.state=="won" and r.lives==g["lives"],"模拟驾驶无法无伤通关")
        report["simulation"]={"seconds":round(r.elapsed,2),"waves":r.wave,"lives":r.lives,"score":int(r.score)}
    except Exception as exc:
        report["errors"].append(str(exc))
    return report
