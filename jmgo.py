import json, io, re, os, subprocess, threading, queue, tempfile, time
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk, ImageChops, ImageStat
from dictionary import ui_translate, DB, automatic_candidate, display_label, ocr_text
from overlay import render, rect
from hover_help import HoverHelp, EditTranslation

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / 'translation-cache.json'
DIAGNOSTICS = ROOT / 'translation-diagnostics.jsonl'
logged = set()

def diagnostic(kind, lang, text, **fields):
    key = (kind, lang, text)
    if key in logged: return
    try:
        with DIAGNOSTICS.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps({'kind':kind, 'lang':lang, 'text':text, **fields}, ensure_ascii=False)+'\n')
        logged.add(key)
    except OSError: pass
HAN = re.compile(r'[\u3400-\u9fff]')
try: cache = json.loads(CACHE.read_text())
except (OSError, ValueError): cache = {}
if not isinstance(cache,dict): cache = {}

def thumbnail(frame):
    return frame.convert('L').resize((160,90),Image.Resampling.BILINEAR)

def changed(previous,current):
    if previous is None: return True
    diff=ImageChops.difference(previous,current)
    hist=diff.histogram()
    if sum(hist[19:]) >= 36 or ImageStat.Stat(diff).mean[0]>=1.2: return True
    return any(ImageStat.Stat(diff.crop((x,y,min(x+8,160),min(y+8,90)))).mean[0]>13
               for y in range(0,90,8) for x in range(0,160,8))

def run(args, **kw):
    return subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=kw.pop('timeout', 15), **kw).stdout

def devices():
    return [s.split()[0] for s in run(['adb','devices']).decode().splitlines()[1:] if len(s.split())>=2 and s.split()[1]=='device']

def get_device(ip):
    if not ip: raise RuntimeError('Введите IP проектора и нажмите «Обновить / подключить».')
    found = [s for s in devices() if s.split(':')[0]==ip]
    if len(found)==1: return found[0]
    for line in run(['adb','mdns','services']).decode().splitlines():
        parts=line.split()
        if len(parts)>=3 and '_adb-tls-connect._tcp' in parts[1] and parts[-1].split(':')[0]==ip:
            run(['adb','connect',parts[-1]])
    found = [s for s in devices() if s.split(':')[0]==ip]
    if len(found)==1: return found[0]
    raise RuntimeError('Не найден ADB проектора. Включите беспроводную отладку и проверьте IP.')

class App:
    def __init__(self):
        self.root=tk.Tk(); self.root.title('JMGO Translator — версия 0.3'); self.root.geometry('1250x800')
        self.root.minsize(650,420)
        self.ip=tk.StringVar(value=os.environ.get('JMGO_IP','')); self.lang=tk.StringVar(value='ru'); self.auto=tk.BooleanVar(value=True)
        self.state=tk.StringVar(value='Подключение…'); self.device=None; self.frame=None; self.items=[]; self.hits=[]; self.base_status=""; self.image_id=None; self.photo=None; self.scale=1; self.offset=(0,0)
        self.events=queue.Queue(); self.stop=threading.Event(); self.wake=threading.Event(); self.lock=threading.Lock(); self.config=(self.ip.get(),self.lang.get(),self.auto.get()); self.refresh_id=0
        top=ttk.Frame(self.root); top.pack(fill='x',padx=8,pady=5)
        ttk.Label(top,text='IP:').pack(side='left'); ttk.Entry(top,textvariable=self.ip,width=16).pack(side='left')
        for label,val in [('Русский','ru'),('English','en'),('Оригинал','original')]: ttk.Radiobutton(top,text=label,variable=self.lang,value=val,command=self.change).pack(side='left',padx=4)
        ttk.Checkbutton(top,text='Автоперевод',variable=self.auto,command=self.change).pack(side='left',padx=8)
        ttk.Button(top,text='Обновить / подключить',command=self.change).pack(side='left')
        self.canvas=tk.Canvas(self.root,bg='#181818',highlightthickness=0); self.canvas.pack(fill='both',expand=True)
        self.canvas.bind('<Configure>',lambda e:self.draw()); self.canvas.bind('<Button-1>',self.click)
        self.help=HoverHelp(self.canvas,self.hit_at,self.lang.get,self.state,lambda: self.base_status)
        self.canvas.bind('<Motion>',self.help.move); self.canvas.bind('<Leave>',self.help.leave)
        self.canvas.bind('<Button-3>',self.edit)
        self.canvas.bind('<Button-2>',self.edit)
        self.canvas.bind('<Control-Button-1>',self.edit)
        bottom=ttk.Frame(self.root); bottom.pack(fill='x',padx=8,pady=5)
        for label,key in [('Home','HOME'),('Назад','BACK'),('↑','DPAD_UP'),('↓','DPAD_DOWN'),('←','DPAD_LEFT'),('→','DPAD_RIGHT'),('OK','DPAD_CENTER'),('Меню','MENU')]: ttk.Button(bottom,text=label,width=7,command=lambda k=key:self.key(k)).pack(side='left')
        statusbar=ttk.Frame(self.root,height=46); statusbar.pack(fill='x',padx=8,pady=(0,5)); statusbar.pack_propagate(False)
        statuslabel=ttk.Label(statusbar,textvariable=self.state,wraplength=1100); statuslabel.pack(fill='both',expand=True)
        statusbar.bind('<Configure>',lambda e:statuslabel.configure(wraplength=max(100,e.width-8)))
        self.canvas.bind('<KeyPress>',self.keyboard); self.canvas.focus_set()
        self.root.protocol('WM_DELETE_WINDOW',self.close)
        self.commands=queue.Queue()
        threading.Thread(target=self.command_worker,daemon=True).start()
        threading.Thread(target=self.worker,daemon=True).start(); self.root.after(75,self.poll)
    def change(self):
        self.help.clear()
        with self.lock:
            ip=self.ip.get().strip()
            if ip != self.config[0]: self.device=None
            self.config=(ip,self.lang.get(),self.auto.get()); self.refresh_id+=1
        self.wake.set()
    def worker(self):
        last_thumb=None; last_rev=None; dev=None; last_ip=None
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'screen.png'
            while not self.stop.is_set():
                try:
                    with self.lock: ip,lang,auto=self.config; refresh=self.refresh_id
                    if dev is None or ip!=last_ip:
                        dev=get_device(ip); last_ip=ip; last_thumb=None
                    self.events.put(('device',dev,refresh))
                    raw=run(['adb','-s',dev,'exec-out','screencap','-p'],timeout=10)
                    frame=Image.open(io.BytesIO(raw)).convert('RGB'); thumb=thumbnail(frame)
                    if refresh!=last_rev or changed(last_thumb,thumb):
                        items=[]; pending=[]; warning=''; rows=[]
                        if lang!='original':
                            self.events.put(('status',refresh,'Распознавание и перевод…'))
                            path.write_bytes(raw)
                            try:
                                rows=json.loads(run([str(ROOT/'vision'),str(path)],timeout=30))
                            except Exception as e:
                                diagnostic('ocr_error',lang,str(e),stderr=getattr(e,'stderr',b'').decode('utf-8','replace') if isinstance(getattr(e,'stderr',None),bytes) else '')
                                raise
                            for row in rows:
                                t=row['text']; count=len(HAN.findall(t))
                                val,method=ui_translate(t,lang)
                                if val and HAN.search(val): val=None
                                # Short labels and Latin abbreviations require an exact dictionary match.
                                if not val and count==0: continue
                                if not val and count==1 and not (lang=='ru' and ui_translate(t,'en')[0]):
                                    diagnostic('unknown_single',lang,t,confidence=row.get('confidence'))
                                    continue
                                if not val and auto and automatic_candidate(t,row.get('confidence',1)):
                                    cleaned=ocr_text(t)
                                    val=cache.get(lang+'|'+cleaned) or cache.get(lang+'|'+t)
                                    if not val: pending.append(cleaned)
                                items.append((row,val,t))
                            if pending:
                                try:
                                    out=json.loads(run([str(ROOT/'translation'),lang],input=json.dumps(list(dict.fromkeys(pending)),ensure_ascii=False).encode(),timeout=60))
                                    for k,v in out.items():
                                        if v and not HAN.search(v): cache[lang+'|'+k]=v
                                    temp=CACHE.with_suffix('.tmp'); temp.write_text(json.dumps(cache,ensure_ascii=False,indent=2)); temp.replace(CACHE)
                                    if len(out)<len(set(pending)): warning='; часть строк не переведена'
                                except Exception as e:
                                    warning='; автоперевод недоступен: '+str(e)[:100]
                                    diagnostic('translation_error',lang,str(e),stderr=getattr(e,'stderr',b'').decode('utf-8','replace') if isinstance(getattr(e,'stderr',None),bytes) else '')
                            if auto: items=[(r,v or cache.get(lang+'|'+ocr_text(t)) or cache.get(lang+'|'+t),t) for r,v,t in items]
                        for r,v,t in items:
                            if not v or HAN.search(v): diagnostic('untranslated',lang,t,confidence=r.get('confidence'))
                        # Keep known English labels readable if Russian translation is unavailable.
                        if lang=='ru':
                            items=[(r,v if v and not HAN.search(v) else ui_translate(t,'en')[0],t) for r,v,t in items]
                        items=[(r,v,t) for r,v,t in items if v and not HAN.search(v)]
                        render_items=[(r,display_label(t,v),t) for r,v,t in items]
                        composite,hits=render(frame,render_items,rows) if lang!='original' else (frame,[])
                        # Keep original OCR regions editable even if overlay placement failed.
                        if lang!='original':
                            translated={id(r):v for r,v,t in items}
                            for row in rows:
                                t=row['text']
                                if HAN.search(t) or id(row) in translated:
                                    box=rect(row,*frame.size)
                                    if not any(src==t and l<=box[0] and top<=box[1] and r>=box[2] and b>=box[3]
                                               for (l,top,r,b),src,_ in hits):
                                        hits.append((box,t,translated.get(id(row)) or t))
                        with self.lock: current=self.refresh_id
                        if refresh==current:
                            self.events.put(('frame',dev,composite,hits,refresh,'Подключено: '+dev+'; словарь: '+str(len(DB))+warning))
                            last_thumb=thumb; last_rev=refresh
                except Exception as e:
                    dev=None; last_thumb=None; self.events.put(('error',str(e),refresh))
                self.wake.wait(.75); self.wake.clear()
    def poll(self):
        try:
            while True:
                event=self.events.get_nowait()
                if event[0]=='error':
                    _,message,rev=event
                    if rev==self.refresh_id: self.base_status=message; self.state.set(message); self.device=None
                elif event[0]=='status':
                    _,rev,message=event
                    if rev==self.refresh_id: self.base_status=message; self.state.set(message)
                elif event[0]=='device':
                    _,dev,rev=event
                    if rev==self.refresh_id: self.device=dev
                else:
                    _,dev,frame,hits,rev,status=event
                    if rev!=self.refresh_id: continue
                    self.device=dev; self.frame=frame; self.hits=hits; self.base_status=status
                    self.state.set(status); self.draw(); self.help.refresh()
        except queue.Empty: pass
        if not self.stop.is_set(): self.root.after(75,self.poll)
    def draw(self):
        if self.frame is None: return
        cw,ch=self.canvas.winfo_width(),self.canvas.winfo_height()
        if cw<5 or ch<5: return
        iw,ih=self.frame.size; self.scale=min(cw/iw,ch/ih); w,h=max(1,int(iw*self.scale)),max(1,int(ih*self.scale)); self.offset=((cw-w)//2,(ch-h)//2)
        photo=ImageTk.PhotoImage(self.frame.resize((w,h),Image.Resampling.LANCZOS)); ox,oy=self.offset
        if self.image_id is None:
            self.image_id=self.canvas.create_image(ox,oy,image=photo,anchor='nw')
        else:
            self.canvas.coords(self.image_id,ox,oy); self.canvas.itemconfigure(self.image_id,image=photo)
        self.photo=photo
        if hasattr(self,'help'): self.help.refresh()
    def hit_at(self,px,py):
        if not self.frame: return
        x=(px-self.offset[0])/self.scale; y=(py-self.offset[1])/self.scale
        for hit in self.hits:
            (l,t,r,b),source,translation=hit
            if l<=x<=r and t<=y<=b:
                return hit
        return None
    def edit(self,event):
        hit=self.hit_at(event.x,event.y)
        if hit and self.lang.get() in ('ru','en'):
            self.help.leave()
            _,source,translation=hit
            dialog=EditTranslation(self.root,source,self.lang.get(),translation)
            if dialog.result: self.change()
        return 'break'
    def send(self,args):
        dev=self.device
        if dev:
            with self.lock: self.refresh_id+=1
            self.commands.put((dev,args))
    def command_worker(self):
        while not self.stop.is_set():
            try: dev,args=self.commands.get(timeout=.25)
            except queue.Empty: continue
            try:
                run(['adb','-s',dev,'shell','input',*args],timeout=8)
                time.sleep(.20)
                with self.lock: self.refresh_id+=1
                self.wake.set()
            except Exception as e:
                with self.lock: rev=self.refresh_id
                self.events.put(('error',str(e),rev))
    def click(self,event):
        self.help.leave()
        self.canvas.focus_set()
        if self.frame is None: return
        x=int((event.x-self.offset[0])/self.scale); y=int((event.y-self.offset[1])/self.scale)
        if 0<=x<self.frame.width and 0<=y<self.frame.height: self.send(['tap',str(x),str(y)])
    def key(self,k): self.help.leave(); self.send(['keyevent','KEYCODE_'+k]); self.canvas.focus_set()
    def keyboard(self,e):
        keys={'Up':'DPAD_UP','Down':'DPAD_DOWN','Left':'DPAD_LEFT','Right':'DPAD_RIGHT','Return':'DPAD_CENTER','Escape':'BACK','Home':'HOME','BackSpace':'BACK'}
        if e.keysym in keys: self.key(keys[e.keysym]); return 'break'
    def close(self): self.help.leave(); self.stop.set(); self.wake.set(); self.root.destroy()
    def main(self): self.root.mainloop()

if __name__=='__main__': App().main()
