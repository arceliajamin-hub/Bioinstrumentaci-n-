"""PESCA EMG — 1 pez a la vez · Raspberry Pi 3 · 20 FPS · ESP32 USB"""

import pygame, random, math, time, json, os, threading, urllib.request
os.environ["EMG_PORT"] = "COM3"

try:
    import serial; from serial.tools import list_ports
except: serial = list_ports = None

W,H,FPS,PX,AGUA_Y,FONDO,ANZ_X,VSUB = 800,480,20,620,90,1800,310,1.2
CFG_FILE="emg_esp32.json"
N,B,CI,A1,A2,A3 = (0,0,0),(255,255,255),(80,140,220),(20,110,200),(12,65,145),(6,32,85)
RI,PA,AM,VE,RO,AZ,GR,PAN,HI = (88,58,20),(40,140,40),(255,210,0),(40,190,40),(220,40,40),(60,140,240),(90,100,115),(18,28,55),(200,210,225)

DCFG={"umbral_min":0.30,"vel_bajar":4.0,"dur_contraccion":4.0,"descanso_seg":2.0,"ganancia":1.0,"paciente":0,"duracion":60}
def lcfg():
    try:
        if os.path.exists(CFG_FILE):
            d=json.load(open(CFG_FILE)); c=DCFG.copy(); c.update(d); return c
    except: pass
    return DCFG.copy()
def gcfg(c):
    try: json.dump(c,open(CFG_FILE,"w"),indent=2)
    except: pass

URL="https://script.google.com/macros/s/AKfycbxCfgVNg0SL4Fln4dnU1C3NWmkZn5fAo4oiZojrPd2ARduhpElwBaIzziT7zu0rFkQK/exec"

def sheets(d):
    def _g():
        body=json.dumps(d).encode("utf-8")
        for intento in range(3):
            try:
                req=urllib.request.Request(
                    URL, data=body,
                    headers={"Content-Type":"application/json"},
                    method="POST")
                req.add_unredirected_header("User-Agent","PescaEMG/1.0")
                try:
                    with urllib.request.urlopen(req,timeout=12) as r:
                        print(f"[Sheets] OK {r.status} — {d.get('tipo','?')}")
                        return
                except urllib.error.HTTPError as e:
                    if e.code in (301,302,303,307,308):
                        loc=e.headers.get("Location","")
                        if loc:
                            with urllib.request.urlopen(loc,timeout=12) as r2:
                                print(f"[Sheets] OK (redir {e.code}) — {d.get('tipo','?')}")
                                return
                    print(f"[Sheets] HTTP {e.code}: {e.reason}")
            except Exception as ex:
                print(f"[Sheets] intento {intento+1} error: {ex}")
            time.sleep(1.5)
    threading.Thread(target=_g,daemon=True).start()

# ── ESP32 ─────────────────────────────────────────────────
class ESP32:
    def __init__(self):
        self._lk=threading.Lock(); self._d=None; self._t=0.0
        self.pto=""; self.err="Buscando ESP32..."
        self._stop=threading.Event()
        threading.Thread(target=self._run,daemon=True).start()
    def _run(self):
        if not serial: self.err="pip install pyserial"; return
        while not self._stop.is_set():
            ports=sorted(list(list_ports.comports()),key=lambda p:0 if any(
                k in((p.description or"")+" "+(p.manufacturer or"")).lower()
                for k in("cp210","ch340","usb serial","silicon","wch")) else 1)
            fijo=os.environ.get("EMG_PORT","").strip()
            for pto in([fijo] if fijo else [p.device for p in ports]):
                if self._stop.is_set(): break
                try:
                    with serial.Serial(pto,115200,timeout=0.5) as con:
                        with self._lk: self.pto=pto; self.err="Esperando datos..."
                        while not self._stop.is_set():
                            ln=con.readline().decode("utf-8",errors="replace").strip().split(",")
                            if len(ln)!=4: continue
                            try:
                                env=float(ln[0]); neto=float(ln[1])
                                reps=int(float(ln[2]))
                                activo=ln[3].strip().upper()=="ACTIVO"
                                if not all(math.isfinite(x) for x in [env,neto]): continue
                                m={"env":env,"neto":neto,"reps":reps,"activo":activo}
                                with self._lk: self._d=m; self._t=time.monotonic(); self.err=""
                            except: continue
                except Exception as e:
                    with self._lk: self.err=str(e)[:50]
                with self._lk: self.pto=""; self._d=None
            self._stop.wait(1.0)
    def snap(self):
        with self._lk:
            d=self._d.copy() if self._d else None; ok=bool(d and time.monotonic()-self._t<0.9)
            return (d if ok else None),self.pto,(self.err or"Sin datos")
    def stop(self): self._stop.set()

# ── PECES ─────────────────────────────────────────────────
PECES=[
    ("Pececillo", (70,195,175),  5),
    ("Carpa",     (215,135,35), 10),
    ("Trucha",    (70,170,70),  25),
    ("Bagre",     (95,75,48),   40),
    ("Lucio",     (45,120,45),  65),
    ("Siluro",    (44,56,80),   90),
    ("Pez espada",(36,60,140), 130),
    ("Titan EMG", (155,18,18), 200),
]

def dpez(s,x,y,cb,bw,bh,mir=True,hl=False):
    osc=tuple(max(0,c-55) for c in cb)
    cla=tuple(min(255,c+60) for c in cb)
    if hl:
        pygame.draw.ellipse(s,AM,(x-bw//2-5,y-bh//2-5,bw+10,bh+10))
    if mir:
        cola=[(x-bw//2,y),(x-bw//2-bw//3,y-bh//2),(x-bw//2-bw//3,y+bh//2)]
    else:
        cola=[(x+bw//2,y),(x+bw//2+bw//3,y-bh//2),(x+bw//2+bw//3,y+bh//2)]
    pygame.draw.polygon(s,osc,cola)
    pygame.draw.ellipse(s,cb,(x-bw//2,y-bh//2,bw,bh))
    pygame.draw.ellipse(s,cla,(x-bw//4,y-bh//2+2,bw//2,bh//3))
    ax=x+bw//8 if mir else x-bw//8
    pygame.draw.polygon(s,osc,[(ax-bw//6,y-bh//2),(ax,y-bh//2-bh//2),(ax+bw//6,y-bh//2)])
    px2=x+bw//5 if mir else x-bw//5
    pygame.draw.ellipse(s,osc,(px2-bw//8,y,bw//4,bh//3))
    ex=x+bw//3 if mir else x-bw//3
    pygame.draw.circle(s,N,(ex,y-2),max(3,bh//5))
    pygame.draw.circle(s,B,(ex-1,y-3),max(1,bh//9))
    mx=x+bw//2-2 if mir else x-bw//2+2
    pygame.draw.line(s,osc,(mx,y),(mx,y+bh//5),2)

class Pez:
    def __init__(self,nivel):
        d=PECES[nivel%len(PECES)]; self.nom=d[0]; self.cb=d[1]; self.pts=d[2]; self.nivel=nivel
        esc=1.6+nivel*0.22; self.bw=int(80*esc); self.bh=int(34*esc)
        self.y=float(random.randint(100,350))
        self.x=float(random.randint(100,PX-100))
        self.vx=random.choice([-1,1])*random.uniform(0.6+nivel*0.08,1.2+nivel*0.1)
        self.mir=self.vx>0; self.fase=random.uniform(0,6.28)
        self.atrapado=False; self.sac=0.0
    def update(self):
        if self.atrapado: self.sac+=0.25; self.x+=math.sin(self.sac)*3; return
        self.x+=self.vx; self.fase+=0.08
        if self.x<80:    self.x=80;    self.vx=abs(self.vx);  self.mir=True
        if self.x>PX-80: self.x=PX-80; self.vx=-abs(self.vx); self.mir=False
    def sy(self,cam): return AGUA_Y+self.y-cam
    def draw(self,s,cam,hl=False):
        sy=self.sy(cam)
        if -40<sy<H+40:
            bob=math.sin(self.sac)*5 if self.atrapado else math.sin(self.fase)*3
            dpez(s,int(self.x),int(sy+bob),self.cb,self.bw,self.bh,self.mir,hl)

class Msg:
    def __init__(self,t,x,y,c,d=2.0): self.t=t;self.x=x;self.y=float(y);self.c=c;self.d=d;self.t0=time.time()
    def vivo(self): return time.time()-self.t0<self.d
    def draw(self,s,f):
        p=(time.time()-self.t0)/self.d; self.y-=1.5
        sv=f.render(self.t,True,self.c); sv.set_alpha(int(255*(1-p**2))); s.blit(sv,(self.x-sv.get_width()//2,int(self.y)))

class Btn:
    def __init__(self,x,y,w,h,t,c=AZ): self.r=pygame.Rect(x,y,w,h);self.t=t;self.c=c
    def ev(self,e): return e.type==pygame.MOUSEBUTTONDOWN and e.button==1 and self.r.collidepoint(e.pos)
    def draw(self,s,f):
        pygame.draw.rect(s,self.c,self.r); pygame.draw.rect(s,B,self.r,2)
        t=f.render(self.t,True,B); s.blit(t,(self.r.centerx-t.get_width()//2,self.r.centery-t.get_height()//2))

# ── MENÚ ──────────────────────────────────────────────────
class Menu:
    def __init__(self,s,fs,cfg):
        self.s=s; self.f1,self.f2,self.f3=fs; self.cfg=cfg.copy(); self.res=None
        self.pac=cfg["paciente"]; self.dur=int(cfg["dur_contraccion"])
        cx=W//2
        self.bpm=Btn(cx-130,220,60,44,"−",GR); self.bpp=Btn(cx+70,220,60,44,"+",AZ)
        self.bdm=Btn(cx-100,300,50,38,"◀",GR); self.bdp=Btn(cx+50,300,50,38,"▶",AZ)
        self.ses=int(cfg.get("duracion",60))
        self.bsm=Btn(cx-100,370,50,38,"◀",GR); self.bsp=Btn(cx+50,370,50,38,"▶",AZ)
        self.bj =Btn(cx-110,428,220,48,"JUGAR",VE)
    def event(self,ev):
        if self.bpm.ev(ev): self.pac=max(0,self.pac-1)
        if self.bpp.ev(ev): self.pac=min(99,self.pac+1)
        if self.bdm.ev(ev): self.dur=max(1,self.dur-1)
        if self.bdp.ev(ev): self.dur=min(15,self.dur+1)
        if self.bsm.ev(ev): self.ses=max(10,self.ses-10)
        if self.bsp.ev(ev): self.ses=min(5400,self.ses+10)
        if self.bj.ev(ev):  self.res="jugar"
    def get_cfg(self):
        c=self.cfg.copy(); c["paciente"]=self.pac; c["dur_contraccion"]=float(self.dur); c["duracion"]=float(self.ses); return c
    def draw(self):
        s=self.s; cx=W//2; s.fill((15,22,48))
        for txt,y,f,c in[("PESCA EMG",60,self.f1,AM),("1 pez a la vez · ESP32",115,self.f2,GR)]:
            t=f.render(txt,True,c); s.blit(t,(cx-t.get_width()//2,y))
        pygame.draw.line(s,GR,(cx-160,148),(cx+160,148),1)
        t=self.f2.render("Paciente",True,B); s.blit(t,(cx-t.get_width()//2,185))
        self.bpm.draw(s,self.f1); self.bpp.draw(s,self.f1)
        pygame.draw.rect(s,(25,38,75),(cx-45,218,90,48)); pygame.draw.rect(s,AZ,(cx-45,218,90,48),2)
        pn=self.f1.render(f"P{self.pac:02d}",True,AM); s.blit(pn,(cx-pn.get_width()//2,228))
        t=self.f2.render("Duracion contraccion",True,B); s.blit(t,(cx-t.get_width()//2,278))
        self.bdm.draw(s,self.f1); self.bdp.draw(s,self.f1)
        pygame.draw.rect(s,(25,38,75),(cx-35,300,70,40)); pygame.draw.rect(s,VE,(cx-35,300,70,40),2)
        dn=self.f1.render(f"{self.dur}s",True,VE); s.blit(dn,(cx-dn.get_width()//2,310))
        t=self.f2.render("Duracion sesion",True,B); s.blit(t,(cx-t.get_width()//2,350))
        self.bsm.draw(s,self.f1); self.bsp.draw(s,self.f1)
        pygame.draw.rect(s,(25,38,75),(cx-40,370,80,40)); pygame.draw.rect(s,AZ,(cx-40,370,80,40),2)
        mm=int(self.ses)//60; ss=int(self.ses)%60
        sn=self.f1.render(f"{mm}:{ss:02d}",True,AM); s.blit(sn,(cx-sn.get_width()//2,378))
        self.bj.draw(s,self.f1)
        t=self.f3.render("ESP32 USB 115200 baud  |  EMG_PORT=COMx para fijar puerto",True,GR)
        s.blit(t,(cx-t.get_width()//2,H-18))

# ── JUEGO ─────────────────────────────────────────────────
class Juego:
    def __init__(self,s,fs,cfg):
        self.s=s; self.f1,self.f2,self.f3=fs; self.cfg=cfg
        self.emg=self.emg_c=self.anz=self.cam=self.prog=self.t_rep=0.0
        self.nivel=0; self.pts=0; self.msgs=[]; self.res=None
        self.ec="libre"; self.trap=None; self.t_cap=None
        self.t0=time.time(); self.fin=False
        self.pez=Pez(0); self.conectado=False; self.err_esp="Esperando ESP32..."; self._last_m=None
        self.pbg=pygame.Surface((W-PX,H)); self.pbg.fill(PAN); pygame.draw.line(self.pbg,GR,(0,0),(0,H),2)
        self.bajando=False
        # ── Contador de segundos de contracción activa (estado libre) ──
        self.t_contraccion=0.0   # segundos acumulados contrayendo en modo libre
        self.btn_menu=Btn(PX//2-90,H//2+70,180,44,"MENU",AZ)
        self._emg_muestras=[]
        self._reps_final=0

    def event(self,ev):
        if self.fin and self.btn_menu.ev(ev):
            self.res="menu"

    def leer_esp32(self,muestra,pto,err):
        self.conectado=muestra is not None
        self.err_esp=f"USB {pto}" if self.conectado else (err or"Sin datos")
        if not muestra: self.emg=self.emg_c=0.0; return
        self.emg=max(0.0,min(1.0, muestra["neto"] * self.cfg["ganancia"] / 2.5))
        self.emg_c=self.emg if muestra["activo"] else 0.0
        self._last_m=muestra
        self.cfg["_last_neto"]=muestra["neto"]
        neto=muestra["neto"]
        if math.isfinite(neto):
            self._emg_muestras.append(neto)
        self._reps_final=muestra["reps"]

    def _calcular_estadisticas(self):
        muestras=self._emg_muestras
        if not muestras:
            return {"rms":0.0,"maximo":0.0,"minimo":0.0,"promedio":0.0,"n_muestras":0}
        n=len(muestras)
        rms=round(math.sqrt(sum(x*x for x in muestras)/n), 4)
        maximo=round(max(muestras), 4)
        activos=[x for x in muestras if x>0.01]
        minimo=round(min(activos),4) if activos else 0.0
        promedio=round(sum(muestras)/n, 4)
        return {"rms":rms,"maximo":maximo,"minimo":minimo,"promedio":promedio,"n_muestras":n}

    def _nuevo_pez(self):
        self.nivel+=1; self.pez=Pez(self.nivel)
        self.anz=0.0; self.cam=0.0
        self.prog=self.t_rep=0.0; self.ec="libre"; self.trap=self.t_cap=None
        self.bajando=False
        self.t_contraccion=0.0   # resetear contador al atrapar pez

    def update(self,dt):
        cfg=self.cfg; umb=cfg["umbral_min"]
        if not self.conectado: self.t0+=dt; return
        dur=cfg.get("duracion",60)
        tr=dur-(time.time()-self.t0)
        if tr<=0 and not self.fin:
            self.fin=True; self.res=None
            stats=self._calcular_estadisticas()
            sheets({
                "tipo":        "resumen",
                "paciente":    f"P{cfg['paciente']:02d}",
                "duracion":    int(dur),
                "puntos":      self.pts,
                "capturas":    self.nivel,
                "reps":        self._reps_final,
                "emg_rms":     stats["rms"],
                "emg_maximo":  stats["maximo"],
                "emg_minimo":  stats["minimo"],
                "emg_promedio":stats["promedio"],
                "n_muestras":  stats["n_muestras"],
                "timestamp":   int(time.time())
            })
            return
        if self.fin: return
        p=self.pez

        if self.ec=="libre":
            dr=cfg["dur_contraccion"]   # segundos configurados en menú

            if self.emg_c>=umb:
                self.bajando=True
                self.t_contraccion=min(dr, self.t_contraccion+dt)  # acumular, tope en dur
            else:
                self.bajando=False
                self.t_contraccion=max(0.0, self.t_contraccion-dt) # decrece al soltar

            if self.bajando:
                # ── La profundidad a alcanzar es proporcional al tiempo
                #    de contracción sobre dur_contraccion.
                #    Al llegar a dur_contraccion segundos baja hasta el pez.
                progreso=self.t_contraccion/max(0.1,dr)   # 0.0 → 1.0
                objetivo=min(FONDO-10, p.y * progreso + 20)
                if self.anz < objetivo:
                    self.anz=min(objetivo, self.anz+cfg["vel_bajar"]*dt*FPS)
                else:
                    self.anz=max(0.0, self.anz-VSUB*dt*FPS)
            else:
                self.anz=max(0.0, self.anz-VSUB*dt*FPS)

        self.cam+=((self.anz-(H-AGUA_Y)*0.5)-self.cam)*0.1; self.cam=max(0.0,self.cam)
        p.update()
        el=time.time()-self.t_cap if self.t_cap else 0
        dr=cfg["dur_contraccion"]; ds=cfg["descanso_seg"]

        if self.ec=="libre":
            if abs(p.y-self.anz)<70 and abs(p.x-ANZ_X)<80 and self.emg_c>=umb:
                p.atrapado=True; self.trap=p; self.t_cap=time.time(); self.ec="descanso"; self.t_rep=self.prog=0.0
        elif self.ec=="descanso":
            self.anz=p.y
            self.t_rep=(self.t_rep+dt) if self.emg_c<umb*0.55 else 0.0
            if self.t_rep>=ds: self.ec="listo"; self.t_cap=time.time()
        elif self.ec=="listo":
            self.anz=p.y
            if self.emg_c>=umb: self.ec="contrayendo"; self.t_cap=time.time()
        elif self.ec=="contrayendo":
            self.anz=p.y
            if self.emg_c>=umb:
                self.prog=min(1.0,self.prog+dt/max(0.1,dr))
                if self.prog>=1.0:
                    self.pts+=p.pts
                    self.msgs.append(Msg(f"+{p.pts}  {p.nom}!",ANZ_X,AGUA_Y+60,AM,2.5))
                    self._nuevo_pez()
            elif self.emg_c<umb*0.35: self.ec="pausa"; self.t_cap=time.time()
        elif self.ec=="pausa":
            self.anz=p.y
            if self.emg_c>=umb: self.ec="contrayendo"; self.t_cap=time.time()
            elif el>4.0:
                p.atrapado=False; self.trap=self.t_cap=None; self.ec="libre"; self.prog=0.0
                self.bajando=False; self.t_contraccion=0.0
                self.msgs.append(Msg("Escapo! intenta de nuevo",ANZ_X,AGUA_Y+60,RO,2.0))
        self.msgs=[m for m in self.msgs if m.vivo()]

    def draw(self):
        s=self.s; p=self.pez
        pygame.draw.rect(s,CI,(0,0,PX,AGUA_Y))
        y1=AGUA_Y; y2=min(H,AGUA_Y+max(0,300-int(self.cam)))
        if y2>y1: pygame.draw.rect(s,A1,(0,y1,PX,y2-y1))
        y1=y2; y2=min(H,AGUA_Y+max(0,900-int(self.cam)))
        if y2>y1: pygame.draw.rect(s,A2,(0,y1,PX,y2-y1))
        if y2<H:  pygame.draw.rect(s,A3,(0,y2,PX,H-y2))
        pygame.draw.rect(s,RI,(0,AGUA_Y-12,PX,12)); pygame.draw.rect(s,PA,(0,AGUA_Y-20,PX,10))

        hl=abs(p.y-self.anz)<90 and abs(p.x-ANZ_X)<90
        p.draw(s,self.cam,hl)

        bx=ANZ_X-40; by=AGUA_Y-20
        pygame.draw.rect(s,(85,52,18),(bx,by,80,20)); pygame.draw.rect(s,(115,78,32),(bx+2,by+2,76,14))
        pts2=[(bx+60,by),(bx+88,by-12),(bx+128,by-20),(bx+162,by-22)]
        for i in range(len(pts2)-1): pygame.draw.line(s,(70,45,15),pts2[i],pts2[i+1],3-i//2)
        asy=AGUA_Y+self.anz-self.cam; pygame.draw.line(s,HI,pts2[-1],(ANZ_X,int(asy)),1)
        if AGUA_Y-4<asy<H+8:
            col=AM if self.emg>0.3 else HI
            pygame.draw.rect(s,col,(ANZ_X-1,int(asy)-6,2,12)); pygame.draw.rect(s,col,(ANZ_X-4,int(asy)+4,8,2))

        tn=self.f2.render(f"#{self.nivel+1}  {p.nom}",True,AM)
        s.blit(tn,(PX//2-tn.get_width()//2,6))
        for m in self.msgs: m.draw(s,self.f1)

        # ── Contador de contracción visible en estado libre ──
        if self.ec=="libre" and self.bajando:
            dr=self.cfg["dur_contraccion"]
            seg=self.t_contraccion
            col_c=VE if seg<dr*0.6 else (AM if seg<dr*0.9 else RO)
            txt_c=f"Contraccion: {seg:.1f}s / {int(dr)}s"
            tc=self.f2.render(txt_c,True,col_c)
            pygame.draw.rect(s,(10,20,50),(10,AGUA_Y+8,PX-20,30))
            s.blit(tc,(PX//2-tc.get_width()//2, AGUA_Y+14))

        if self.ec!="libre":
            col={"descanso":AZ,"listo":AM,"contrayendo":VE,"pausa":RO}.get(self.ec,AZ)
            tit={"descanso":"DESCANSA","listo":"LISTO!","contrayendo":"MANTÉN!","pausa":"RECUPERA"}.get(self.ec,"")
            pygame.draw.rect(s,(10,20,50),(10,AGUA_Y+8,PX-20,66)); pygame.draw.rect(s,col,(10,AGUA_Y+8,PX-20,66),2)
            t=self.f1.render(tit,True,col); s.blit(t,(PX//2-t.get_width()//2,AGUA_Y+14))
            # ── En estado contrayendo también muestra segundos ──
            if self.ec=="contrayendo":
                dr=self.cfg["dur_contraccion"]
                seg_c=self.prog*dr
                txt_seg=f"{seg_c:.1f}s / {int(dr)}s"
                ts=self.f2.render(txt_seg,True,VE)
                s.blit(ts,(PX//2-ts.get_width()//2, AGUA_Y+34))
            prog={"descanso":min(1,self.t_rep/max(.1,self.cfg["descanso_seg"])),"listo":1.0,
                  "contrayendo":self.prog,"pausa":self.prog}.get(self.ec,0)
            bx2=20; bw=PX-40; bh=12; by2=AGUA_Y+52
            pygame.draw.rect(s,(28,42,72),(bx2,by2,bw,bh))
            if prog>0: pygame.draw.rect(s,col,(bx2,by2,int(bw*prog),bh))
            pygame.draw.rect(s,GR,(bx2,by2,bw,bh),1)

        if not self.conectado:
            pygame.draw.rect(s,N,(0,H//2-45,PX,100)); pygame.draw.rect(s,RO,(0,H//2-45,PX,100),2)
            for j,(txt,c) in enumerate([("ESP32 SIN SEÑAL",AM),(self.err_esp[:50],B)]):
                t=(self.f1 if j==0 else self.f2).render(txt,True,c); s.blit(t,(PX//2-t.get_width()//2,H//2-35+j*38))

        px=PX; pw=W-px; cx=px+pw//2
        pygame.draw.rect(s,(12,20,42),(px,0,pw,H))
        pygame.draw.line(s,(80,100,140),(px,0),(px,H),2)
        def tx(t,y,f,c): sv=f.render(t,True,c); s.blit(sv,(cx-sv.get_width()//2,y))
        def sep(y): pygame.draw.line(s,(60,80,120),(px+6,y),(W-6,y),1)

        tx(f"P{self.cfg['paciente']:02d}",6,self.f1,AM); sep(32)
        tx(f"Nivel {self.nivel+1}",36,self.f2,B); sep(56)

        tr=max(0,self.cfg.get("duracion",60)-(time.time()-self.t0))
        dur=self.cfg.get("duracion",60)
        col_t=RO if tr<15 else (AM if tr<60 else VE)
        mm=int(tr)//60; ss=int(tr)%60
        dm=int(dur)//60; ds2=int(dur)%60
        tx(f"{mm}:{ss:02d}",60,self.f1,col_t)
        tx(f"de {dm}:{ds2:02d}",82,self.f3,B); sep(98)

        tx(str(self.pts),102,self.f1,AM); tx("puntos",124,self.f3,B); sep(140)

        tx("EMG",145,self.f3,B)
        bx2=px+8; bw=pw-16; bh=48; by2=160
        pygame.draw.rect(s,(22,30,52),(bx2,by2,bw,bh))
        fw=int(self.emg*(bw-4))
        if fw>0: pygame.draw.rect(s,VE if self.emg<0.65 else(AM if self.emg<0.88 else RO),(bx2+2,by2+2,fw,bh-4))
        ux=bx2+2+int(self.cfg["umbral_min"]*(bw-4)); pygame.draw.line(s,AM,(ux,by2),(ux,by2+bh),2)
        pygame.draw.rect(s,(80,100,140),(bx2,by2,bw,bh),1)
        tx(f"{int(self.emg*100)}%",by2+bh+4,self.f2,B); sep(by2+bh+20)

        st,sc={"libre":("Busca el pez",AZ),"descanso":("Descansa",AZ),"listo":("Listo!",AM),
               "contrayendo":("Mantén!",VE),"pausa":("Recupera",RO)}.get(self.ec,("—",B))
        iy=by2+bh+26
        pygame.draw.rect(s,(25,38,72),(px+6,iy,pw-12,34)); pygame.draw.rect(s,sc,(px+6,iy,pw-12,34),2)
        tx(st,iy+8,self.f2,sc); sep(iy+40)

        if self._last_m:
            m=self._last_m; ec=VE if m["activo"] else RO
            tx(f"{'ACTIVO' if m['activo'] else 'REPOSO'}  Reps:{m['reps']}",iy+46,self.f3,ec)
            tx(f"Neto:{m['neto']:.2f}  Env:{m['env']:.2f}mV",iy+60,self.f3,B)
            sep(iy+74)

        tx("Pescados:",iy+78,self.f3,B)
        for i in range(min(self.nivel,5)):
            d=PECES[i%len(PECES)]; col2=d[1]
            pygame.draw.rect(s,col2,(px+8,iy+94+i*22,pw-16,18))
            tn=self.f3.render(d[0],True,B); s.blit(tn,(px+12,iy+96+i*22))

        tx("[Esc] menu",H-14,self.f3,(100,120,160))

        if self.fin:
            stats=self._calcular_estadisticas()
            pygame.draw.rect(s,N,(0,H//2-95,PX,210)); pygame.draw.rect(s,AM,(0,H//2-95,PX,210),3)
            lineas=[
                ("SESION TERMINADA", AM, self.f1),
                (f"Peces: {self.nivel}   Pts: {self.pts}", VE, self.f2),
                (f"Reps:  {self._reps_final}", B,  self.f2),
                (f"RMS:   {stats['rms']:.4f} mV",  AM, self.f3),
                (f"Max:   {stats['maximo']:.4f} mV", VE, self.f3),
                (f"Min:   {stats['minimo']:.4f} mV", AZ, self.f3),
                (f"Prom:  {stats['promedio']:.4f} mV", B, self.f3),
            ]
            for j,(txt,c,f) in enumerate(lineas):
                t=f.render(txt,True,c); s.blit(t,(PX//2-t.get_width()//2, H//2-82+j*26))
            self.btn_menu.draw(s,self.f1)

# ── APP ───────────────────────────────────────────────────
class App:
    def __init__(self):
        pygame.init(); self.s=pygame.display.set_mode((W,H)); pygame.display.set_caption("Pesca EMG")
        self.clk=pygame.time.Clock()
        f1=pygame.font.SysFont("monospace",18,bold=True)
        f2=pygame.font.SysFont("monospace",14,bold=True)
        f3=pygame.font.SysFont("monospace",11)
        self.fs=(f1,f2,f3); self.cfg=lcfg(); self.esp=ESP32()
        self.p=Menu(self.s,self.fs,self.cfg); self.modo="menu"
    def _menu(self): self.p=Menu(self.s,self.fs,self.cfg); self.modo="menu"
    def _juego(self,cfg): self.cfg=cfg; gcfg(cfg); self.p=Juego(self.s,self.fs,cfg); self.modo="juego"
    def run(self):
        ok=True
        while ok:
            dt=self.clk.tick(FPS)/1000.0
            for ev in pygame.event.get():
                if ev.type==pygame.QUIT: ok=False
                if ev.type==pygame.KEYDOWN:
                    if ev.key==pygame.K_ESCAPE:
                        self._menu() if self.modo=="juego" else setattr(self,"_x",ok:=False)
                self.p.event(ev)
            if self.modo=="menu":
                if self.p.res=="jugar": self._juego(self.p.get_cfg())
            elif self.modo=="juego":
                self.p.leer_esp32(*self.esp.snap()); self.p.update(dt)
                if self.p.res=="menu": self._menu()
            self.p.draw(); pygame.display.flip()
        self.esp.stop(); pygame.quit()

if __name__=="__main__": App().run()
