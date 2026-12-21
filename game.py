import json, random, time, tkinter as tk
from pathlib import Path
from engine import Race, verify

CYAN="#50fff1"
PINK="#ff4188"
WHITE="#f5f5ff"

class Window:
    def __init__(self,root):
        g=json.loads(Path(__file__).with_name("track.json").read_text(encoding="utf8"))
        report=verify(g)
        if report["errors"]:
            raise ValueError(report)
        self.r=Race(g)
        self.root=root
        root.title(g["title"]+"   /   MIDNIGHT   01")
        root.resizable(False,False)
        self.c=tk.Canvas(root,width=720,height=680,bg="#0c0921",highlightthickness=0)
        self.c.pack()
        self.keys=set()
        root.bind("<KeyPress>",self.down)
        root.bind("<KeyRelease>",lambda e:self.keys.discard(e.keysym.lower()))
        root.bind("<FocusOut>",self.blur)
        self.sky()
        self.last=time.perf_counter()
        self.frame()

    def blur(self,e):
        self.keys.clear()
        if self.r.state=="running":
            self.r.press("space")

    def down(self,e):
        k=e.keysym.lower()
        if k not in self.keys:
            self.keys.add(k)
            self.r.press({"a":"left","d":"right","p":"space"}.get(k,k))

    def box(self,x,y,w,h,col):
        self.c.create_rectangle(x,y,x+w,y+h,fill=col,outline="",tags="frame")

    def label(self,x,y,s,n,col=WHITE,anchor="center"):
        self.c.create_text(x,y,text=s,font=("Microsoft YaHei UI",-n,"bold"),fill=col,anchor=anchor,tags="frame")

    def poly(self,pts,col):
        self.c.create_polygon(*pts,fill=col,outline="",tags="frame")

    def sky(self):
        rng=random.Random(10)
        for i in range(100):
            self.box(0,64+2*i,720,2,"#%02x%02x%02x"%(23+i,12+i//6,56+i))
        for _ in range(110):
            self.box(rng.randrange(720),rng.randrange(70,231),2,1,"#c7b6ee")
        self.c.create_oval(284,92,436,244,fill="#ff8963",outline="")
        for i in range(9):
            self.box(280,147+i*11,160,1+i,"#63217e")
        for x in range(0,720,26):
            h=rng.randint(30,72+int(abs(360-x)*0.23))
            y=250-h
            self.box(x,y,25,h,"#161039")
            self.box(x,y,24,2,rng.choice([PINK,CYAN,"#775cff"]))
            for j in range(0,h-5,10):
                for k in [4,12,19]:
                    if rng.random()<0.4:
                        self.box(x+k,y+5+j,3,4,"#7244a1")
        self.c.dtag("frame","frame")

    def car(self,lane,z,color):
        x=360+(lane-1)*(38+137*z)
        y=249+310*z
        scale=0.17+0.83*z
        def shape(coords,col):
            self.poly([(x+a*scale,y+b*scale) for a,b in coords],col)
        def rect(a,b,w,h,col):
            self.box(x+a*scale,y+b*scale,w*scale,h*scale,col)
        rect(-46,25,92,17,"#0c0a21")
        for a in [-43,29]:
            rect(a,6,14,32,"#070818")
        shape([(-43,4),(-28,-37),(28,-37),(43,4),(40,32),(-40,32)],color)
        shape([(-32,-4),(-23,-29),(23,-29),(32,-4)],"#141639")
        rect(-20,-25,40,3,"#414e80")
        rect(-39,8,78,17,"#251331")
        for a in [-36,13]:
            rect(a,11,23,7,"#ff214a")
            rect(a+2,12,19,3,"#fff0cb")
        rect(-10,18,20,6,WHITE)
        rect(-30,32,60,3,color)

    def draw(self):
        r=self.r
        self.c.delete("frame")
        self.box(0,249,720,431,"#241043")
        def strip(a,b,u,v,col):
            def pt(l,z):
                return 360+l*(38+137*z),249+310*z
            self.poly([pt(a,u),pt(b,u),pt(b,v),pt(a,v)],col)
        strip(-1.55,1.55,0,1.4,"#1c1c38")
        for side in [-1,1]:
            strip(side*1.51,side*1.56,0,1.4,CYAN)
        for i in range(16):
            t=(i+r.distance/12%1)/14
            z=t*t
            for side in [-1,1]:
                strip(side*.49,side*.51,z,(t+.48/14)**2,"#bbbceb")
                strip(side*1.56,side*1.66,z,(t+1/14)**2,PINK if i%2 else WHITE)
                if i%3==0:
                    x=360+side*(77+295*z)
                    self.box(x,249+310*z-74*t,3+3*t,74*t,"#674cbb")
                    self.box(x-10*t,249+310*z-74*t,24*t,6*t,CYAN)
        for lane,z in reversed(r.cars):
            self.car(lane,z*z,["#ff526b","#ffbb46","#bd73ff"][lane])
        if not r.flash or int(r.flash*10)%2==0:
            self.car(r.x,1,CYAN)
        self.box(0,0,720,68,"#100d27")
        self.label(20,31,f"{r.speed*3.6:03.0f} km/h",23,CYAN,"w")
        self.label(360,30,f"{int(r.distance)} / {r.g['goal']} m",21)
        self.label(700,31,f"{int(r.score):06d}   "+"♥"*r.lives,21,PINK,"e")
        self.box(0,64,720*r.distance/r.g["goal"],4,CYAN)
        self.box(0,634,720,46,"#100d27")
        self.label(360,656,"← →  换道       ↑ ↓  加减速       空格  暂停 / 继续       R  重开",16)
        if r.state!="running":
            title={"ready":r.g["title"],"paused":"比赛暂停","won":"成功冲线","lost":"挑战失败"}[r.state]
            self.box(132,292,456,172,"#100d27")
            self.box(132,292,456,3,PINK)
            self.label(360,321,"M I D N I G H T    /    0 1",14,PINK)
            self.label(360,367,title,40)
            info=f"躲避车流，冲过 {r.g['goal']} 米终点" if r.state=="ready" else f"{r.elapsed:.1f} 秒    ·    {int(r.score)} 分"
            self.label(360,409,info,16)
            self.label(360,440,"按空格"+{"ready":"开始","paused":"继续"}.get(r.state,"再来一局"),17,CYAN)

    def frame(self):
        now=time.perf_counter()
        dt=min(.08,now-self.last)
        self.last=now
        gas=int(bool(self.keys & {"up","w"}))-int(bool(self.keys & {"down","s"}))
        while dt>0:
            self.r.tick(min(dt,.016),gas)
            dt-=.016
        self.draw()
        self.root.after(16,self.frame)

if __name__=="__main__":
    root=tk.Tk()
    Window(root)
    root.mainloop()
