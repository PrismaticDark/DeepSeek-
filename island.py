"""
DSM Island — 三 bug 全修：PIL 导入保护 / 时间居中 / 动画后强制刷新
"""
import tkinter as tk
import json, os, threading, math
from datetime import datetime
from urllib.request import Request, urlopen
from urllib.error import URLError
try:
    from PIL import Image, ImageDraw, ImageTk
except ImportError:
    print("请先安装 Pillow: pip install Pillow"); raise

CONFIG=os.path.join(os.environ.get("APPDATA",""),"DeepSeekMonitorWindows","config.json")
BRAND="#2d6cf6";FLASH="#2d7ff5";PRO="#c02fde";ORANGE="#ef8400"
TEXT="#162a40";MUTED="#8a94a3"
CW,CH=200,32;EW,EH=260,226;R=16
FONT=("Microsoft YaHei UI",9)
TK_CLR="#010203"

def make_bg(w,h,r):
    im=Image.new("RGBA",(w,h),(0,0,0,0))
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((0,0,w-1,h-1),r,fill=(255,255,255,255))
    return ImageTk.PhotoImage(im)

# ---- 配置读写 ----
def load():
    """读取配置，若文件不存在则弹出首次设置对话框"""
    if os.path.exists(CONFIG):
        try:
            with open(CONFIG) as f: d=json.load(f)
            return d.get("api_key"), d.get("usage_token")
        except: pass
    return setup_dialog()

def save_cfg(api_key, usage_token):
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    with open(CONFIG,"w") as f:
        json.dump({"api_key":api_key,"usage_token":usage_token},f)

def setup_dialog():
    """首次运行：弹窗填 API Key，然后打开内嵌浏览器自动抓 Token"""
    import tkinter.simpledialog as sd
    root=tk.Tk(); root.withdraw()
    ak=sd.askstring("DeepSeek API Key",
        "请输入 API Key\n（platform.deepseek.com → API Keys）",
        parent=root)
    root.destroy()
    ak=(ak or "").strip()
    
    # 用量 Token：内嵌浏览器登录自动抓取
    ut=auto_capture_token()
    
    if ak: save_cfg(ak,ut or "")
    return ak if ak else None, ut

def auto_capture_token():
    """打开 pywebview 内嵌浏览器，用户登录后自动抓取 userToken"""
    try:
        import webview, threading, time
        token=[None]; done=[False]
        
        js="""
        // 轮询 localStorage 直到出现 userToken
        (function(){
            if(window.__dsm_hook)return;window.__dsm_hook=true;
            var check=setInterval(function(){
                try{
                    var t=JSON.parse(localStorage.userToken).value;
                    if(t&&t.length>20){clearInterval(check);window._dsm_token_=t;}
                }catch(e){}
            },1000);
        })();
        """
        
        def on_loaded():
            # 页面加载完后注入 JS，等待 token 出现
            w.evaluate_js(js)
            for _ in range(120):  # 最多等 2 分钟
                time.sleep(1)
                try:
                    t=w.evaluate_js("window._dsm_token_")
                    if t and len(t)>20:
                        token[0]=t; break
                except: pass
        
        w=webview.create_window("登录 DeepSeek — 扫码后自动关闭",
                                "https://platform.deepseek.com",
                                width=480,height=720,resizable=True)
        webview.start(on_loaded,private_mode=False)
        return token[0]
    except: return None
def g(url,tk=None):
    h={"x-app-version":"1.0.0","Accept":"*/*","User-Agent":"Mozilla/5.0"}
    if tk:h["Authorization"]=f"Bearer {tk}"
    try:
        with urlopen(Request(url,headers=h),timeout=15) as r:return r.status,r.read().decode()
    except:return 0,""
def fb(ak):
    if not ak:return None
    s,b=g("https://api.deepseek.com/user/balance",ak)
    if s!=200:return None
    try:d=json.loads(b)["balance_infos"][0];return{"c":d["currency"],"t":d["total_balance"]}
    except:return None
def fu(tk):
    if not tk:return None
    n=datetime.now();m,y=n.month,n.year;td=n.strftime("%Y-%m-%d")
    s1,b1=g(f"https://platform.deepseek.com/api/v0/usage/amount?month={m}&year={y}",tk)
    if s1!=200:return None
    s2,b2=g(f"https://platform.deepseek.com/api/v0/usage/cost?month={m}&year={y}",tk)
    try:am=json.loads(b1);co=json.loads(b2) if s2==200 else None
    except:return None
    mc=0.0;cbd={}
    if co:
        for biz in co["data"]["biz_data"]:
            for day in biz["days"]:
                dc=0.0
                for mo in day["data"]:
                    for e in mo["usage"]:
                        if e["type"]!="REQUEST":
                            try:dc+=float(e["amount"])
                            except:pass
                cbd[day["date"]]=dc
            for mo in biz["total"]:
                for e in mo["usage"]:
                    if e["type"]!="REQUEST":
                        try:mc+=float(e["amount"])
                        except:pass
    tdc=cbd.get(td,0.0)
    ft=pt=0;fh=fm=fr=ph=pm=pr=0;fc=pc=0.0
    for day in am["data"]["biz_data"]["days"]:
        for mo in day["data"]:
            tt=0;hit=miss=resp=0
            for e in mo["usage"]:
                t=e["type"]
                try:v=int(float(e["amount"]))
                except:v=0
                if t=="PROMPT_CACHE_HIT_TOKEN":hit+=v;tt+=v
                elif t=="PROMPT_CACHE_MISS_TOKEN":miss+=v;tt+=v
                elif t=="RESPONSE_TOKEN":resp+=v;tt+=v
                elif t=="PROMPT_TOKEN":tt+=v
            if"flash"in mo["model"]:ft+=tt;fh+=hit;fm+=miss;fr+=resp
            elif"pro"in mo["model"]:pt+=tt;ph+=hit;pm+=miss;pr+=resp
    if co:
        for biz in co["data"]["biz_data"]:
            for mo in biz["total"]:
                mc2=0.0
                for e in mo["usage"]:
                    if e["type"]!="REQUEST":
                        try:mc2+=float(e["amount"])
                        except:pass
                if"flash"in mo["model"]:fc=mc2
                elif"pro"in mo["model"]:pc=mc2
    return{"mc":mc,"tdc":tdc,"ft":ft,"fh":fh,"fm":fm,"fr":fr,"fc":fc,
           "pt":pt,"ph":ph,"pm":pm,"pr":pr,"pc":pc}
def ftk(n):
    if n>=1e6:return f"{n/1e6:.1f}M"
    if n>=1e3:return f"{n/1e3:.1f}K"
    return str(int(n))

class Island:
    def __init__(self):
        self.r=tk.Tk()
        self.r.title("DeepSeek Ultra")
        # 设置窗口图标
        try:
            import sys
            base=getattr(sys,"_MEIPASS",os.path.dirname(os.path.abspath(__file__)))
            self.r.iconbitmap(os.path.join(base,"DeepSeekMonitor.ico"))
        except:pass
        self.r.overrideredirect(True);self.r.attributes("-topmost",True)
        self.r.attributes("-transparentcolor",TK_CLR);self.r.configure(bg=TK_CLR)
        sw=self.r.winfo_screenwidth()
        self.r.geometry(f"{CW}x{CH}+{(sw-CW)//2}+8")

        self.expanded=False;self.animating=False;self.refreshing=False
        self.bal=None;self.usa=None;self._timer=None

        self._bgC=make_bg(CW,CH,R)
        self._bgE=make_bg(EW,EH,R)

        self.cv=tk.Canvas(self.r,width=EW,height=EH,bg=TK_CLR,highlightthickness=0)
        self.cv.pack()
        self._bg_id=self.cv.create_image(0,0,image=self._bgC,anchor="nw")
        self.cv.tag_lower(self._bg_id)

        # 紧凑文字（随展开/收起重新定位）
        self._t_time=self.cv.create_text(CW//2,CH//2,text="",tags="time")
        self._t_left=self.cv.create_text(14,CH//2,text="—",anchor="w",fill=BRAND,font=(FONT[0],9,"bold"),tags="left")
        self._t_right=self.cv.create_text(CW-14,CH//2,text="—",anchor="e",fill=ORANGE,font=(FONT[0],9,"bold"),tags="right")

        self._bind(self.cv)
        self.r.bind("<Button-1>",self._ds);self.r.bind("<B1-Motion>",self._dm)
        self.r.bind("<Double-1>",self._dbl)
        self._refresh();self._clock()

    def _bind(self,w):
        w.bind("<Enter>",self._en);w.bind("<Leave>",self._lv);w.bind("<Double-1>",self._dbl)
    def _dbl(self,e):self._refresh(True)
    def _en(self,e):
        if self._timer:self.r.after_cancel(self._timer);self._timer=None
        if not self.expanded and not self.animating:self._expand()
    def _lv(self,e):
        if self._timer:self.r.after_cancel(self._timer)
        self._timer=self.r.after(300,self._dc)
    def _dc(self):
        self._timer=None
        x=self.r.winfo_pointerx();y=self.r.winfo_pointery()
        wx=self.r.winfo_x();wy=self.r.winfo_y()
        ww=self.r.winfo_width();wh=self.r.winfo_height()
        if not(wx<=x<=wx+ww and wy<=y<=wy+wh):self._collapse()

    def _anim(self,tw,th,after_cb=None):
        self.animating=True
        sx,sy=self.r.winfo_x(),self.r.winfo_y()
        sw,sh=CW if not self.expanded else EW,CH if not self.expanded else EH
        ssc=self.r.winfo_screenwidth();ssh=self.r.winfo_screenheight()
        dx=(tw-sw)//2;tx=max(0,min(sx-dx,ssc-tw))
        if sy+th>ssh-40:sy=max(0,ssh-th-40)
        for i in range(1,21):
            t=i/20;e=math.exp(-7*t)*0.06*math.sin(18*t)
            tt=min(t+e,1.0) if i<20 else 1.0
            w=int(sw+(tw-sw)*tt);h=int(sh+(th-sh)*tt)
            x=int(sx+(tx-sx)*tt)
            self.r.geometry(f"{w}x{h}+{x}+{sy}")
            self.r.update()
        # 换 bg
        new_bg=self._bgE if tw==EW else self._bgC
        self.cv.itemconfig(self._bg_id,image=new_bg)
        self.cv.tag_lower(self._bg_id)
        # 居中时间文字
        self.cv.coords(self._t_time,tw//2,CH//2)
        self.cv.coords(self._t_right,tw-14,CH//2)
        # 强制刷新画布
        self.cv.update()
        self.r.update()
        self.animating=False
        if after_cb:after_cb()

    def _expand(self):
        def _after():
            self.expanded=True;self._detail()
        self._anim(EW,EH,_after)
    def _collapse(self):
        if self.animating:return
        def _after():
            self.expanded=False;self.cv.delete("det");self._upd_text()
        self._anim(CW,CH,_after)

    def _detail(self):
        self.cv.delete("det")
        cx = EW//2
        y = 46
        
        # ── 余额（直接大号数字，无标签）──
        if self.bal:
            s = "$" if self.bal["c"]=="USD" else "¥"
            try: v = f"{s}{float(self.bal['t']):,.2f}"
            except: v = "—"
            self.cv.create_text(cx,y,text=v,fill=BRAND,
                                font=(FONT[0],22,"bold"),tags="det"); y+=36
        
        # ── 用量区 ──
        if self.usa:
            self.cv.create_text(cx,y,text="用量",fill=MUTED,
                                font=(FONT[0],8),tags="det"); y+=18
            # 今日 / 本月 并排
            today = f"¥{self.usa['tdc']:,.2f}"
            month = f"¥{self.usa['mc']:,.2f}"
            self.cv.create_text(cx-50,y,text="今日",fill=MUTED,font=(FONT[0],8),tags="det")
            self.cv.create_text(cx-50,y+18,text=today,fill=ORANGE,
                                font=(FONT[0],12,"bold"),tags="det")
            self.cv.create_text(cx+50,y,text="本月",fill=MUTED,font=(FONT[0],8),tags="det")
            self.cv.create_text(cx+50,y+18,text=month,fill=TEXT,
                                font=(FONT[0],12,"bold"),tags="det")
            y += 40
        
        # ── 模型区 ──
        if self.usa and (self.usa["ft"]>0 or self.usa["pt"]>0):
            self.cv.create_line(20,y-2,EW-20,y-2,fill="#e4e8ec",tags="det")
            self.cv.create_text(cx,y,text="模型",fill=MUTED,
                                font=(FONT[0],8),tags="det"); y+=18
            
            for label, color, tokens, cost, h, m in [
                ("V4 Flash",FLASH,self.usa["ft"],self.usa["fc"],
                 self.usa["fh"],self.usa["fm"]),
                ("V4 Pro",PRO,self.usa["pt"],self.usa["pc"],
                 self.usa["ph"],self.usa["pm"]),
            ]:
                if tokens == 0: continue
                # 模型名 + 数据同行
                self.cv.create_text(22,y,text=label,anchor="w",fill=color,
                                    font=(FONT[0],9,"bold"),tags="det")
                self.cv.create_text(EW-22,y,text=f"{ftk(tokens)}T",
                                    anchor="e",fill=TEXT,font=(FONT[0],9),tags="det")
                y += 16
                # 缓存命中 + 费用
                tot = h+m
                if tot > 0:
                    rt = f"缓存命中 {round(h*100/tot)}%"
                    self.cv.create_text(36,y,text=rt,anchor="w",fill=MUTED,
                                        font=(FONT[0],8),tags="det")
                    self.cv.create_text(EW-22,y,text=f"¥{cost:,.2f}",
                                        anchor="e",fill=MUTED,font=(FONT[0],8),tags="det")
                    y += 14
                y += 4

    def _refresh(self,force=False):
        if self.refreshing and not force:return
        self.refreshing=True
        def _r():
            ak,ut=load()
            try:
                if ak:self.bal=fb(ak)
            except:pass
            try:
                if ut:self.usa=fu(ut)
            except:pass
            self.r.after(0,self._upd)
            self.refreshing=False
            self.r.after(60000,self._refresh)
        threading.Thread(target=_r,daemon=True).start()

    def _upd(self):
        self._upd_text()
        if self.expanded:self._detail()

    def _upd_text(self):
        try:
            if self.bal:
                s="$" if self.bal["c"]=="USD" else "¥"
                try:t=f"{s}{float(self.bal['t']):,.2f}"
                except:t="—"
                self.cv.itemconfig(self._t_left,text=t)
            if self.usa:
                self.cv.itemconfig(self._t_right,text=f"¥{self.usa['tdc']:,.2f}")
        except:pass

    def _clock(self):
        self.cv.itemconfig(self._t_time,text=datetime.now().strftime("%I:%M"))
        self.r.after(1000,self._clock)

    def _ds(self,e):self._dx,self._dy=e.x,e.y
    def _dm(self,e):
        x=self.r.winfo_x()+e.x-self._dx;y=self.r.winfo_y()+e.y-self._dy
        sw=self.r.winfo_screenwidth();sh=self.r.winfo_screenheight()
        w=self.r.winfo_width()
        self.r.geometry(f"+{max(0,min(x,sw-w))}+{max(0,min(y,sh-30))}")

    def run(self):self.r.mainloop()

if __name__=="__main__":Island().run()
