"""Delayed, non-interactive canvas tooltips and user dictionary editor."""
import tkinter as tk
from tkinter import ttk, simpledialog, messagebox
from dictionary import details, save_user

class HoverHelp:
    TAG = "jmgo_help"

    def __init__(self, canvas, hit_at, language, state, base_status):
        self.canvas = canvas
        self.hit_at = hit_at
        self.language = language
        self.state = state
        self.base_status = base_status
        self.target = None
        self.timer = None
        self.point = None

    def clear(self, reset=True):
        if self.timer is not None:
            self.canvas.after_cancel(self.timer)
            self.timer = None
        self.canvas.delete(self.TAG)
        self.target = None
        if reset:
            self.state.set(self.base_status())

    def leave(self, event=None):
        self.point = None
        self.clear()

    def move(self, event):
        self.point = (event.x, event.y)
        self.refresh()

    def refresh(self):
        if self.point is None:
            return
        hit = self.hit_at(*self.point)
        if not hit:
            self.clear()
            return
        _, source, translation = hit
        lang = self.language()
        if lang not in ("ru", "en"):
            self.clear()
            return
        target = (source, translation, lang)
        if target == self.target:
            self.canvas.tag_raise(self.TAG)
            return
        self.clear(reset=False)
        self.target = target
        d = details(source, lang, translation)
        self.state.set(source + "  →  " + d["full"])
        self.timer = self.canvas.after(700, self.show)

    def show(self):
        self.timer = None
        if self.target is None or self.point is None:
            return
        source, translation, lang = self.target
        d = details(source, lang, translation)
        c = self.canvas
        cw, ch = c.winfo_width(), c.winfo_height()
        if cw < 100 or ch < 80:
            return
        width = min(390, cw-30)
        text = d["full"]
        if source != text:
            text += "\n" + source
        if d["help"]:
            text += "\n\n" + d["help"]
        if d["tip"]:
            text += "\n\n" + ("Для кино: " if lang == "ru" else "For film: ") + d["tip"]
        if not d["help"] and not d["tip"]:
            text += "\n\n" + ("Описание пока не добавлено." if lang == "ru" else "No reference note yet.")
        text += "\n\n" + ("Правый клик — исправить перевод." if lang == "ru" else "Right-click to edit.")
        c.delete(self.TAG)
        item = c.create_text(0, 0, text=text, anchor="nw", width=width-24,
                             font=("TkDefaultFont", 12), fill="#f1f3f5", tags=self.TAG)
        l,t,r,b = c.bbox(item)
        bw, bh = r-l+24, b-t+24
        x,y = self.point
        x = max(4, min(cw-bw-4, x+18))
        y = y+20 if y+20+bh<ch else max(4, y-bh-12)
        c.coords(item,x+12,y+12)
        bg = c.create_rectangle(x,y,x+bw,y+bh,fill="#25292f",outline="#9098a1",width=1,tags=self.TAG)
        c.tag_lower(bg,item)
        c.tag_raise(self.TAG)

class EditTranslation(simpledialog.Dialog):
    def __init__(self, parent, source, lang, fallback):
        self.source, self.lang = source, lang
        self.data = details(source, lang, fallback)
        super().__init__(parent, "Правка перевода / Edit translation")

    def body(self, master):
        ttk.Label(master,text=self.source).grid(row=0,column=0,columnspan=2,sticky="w",pady=6)
        self.widgets={}
        labels = [("short","Кратко / Short"),("full","Полностью / Full"),
                  ("help","Описание / Description"),("tip","Рекомендация / Tip")]
        for row,(key,label) in enumerate(labels,1):
            ttk.Label(master,text=label).grid(row=row,column=0,sticky="nw",padx=5,pady=5)
            if key in ("help","tip"):
                widget=tk.Text(master,width=46,height=4,wrap="word")
                widget.insert("1.0",self.data[key])
            else:
                widget=ttk.Entry(master,width=46)
                widget.insert(0,self.data[key])
            widget.grid(row=row,column=1,sticky="ew",pady=5)
            self.widgets[key]=widget
        return self.widgets["short"]

    def validate(self):
        values={}
        for key,w in self.widgets.items():
            values[key]=w.get("1.0","end-1c") if isinstance(w,tk.Text) else w.get()
        try:
            save_user(self.source,self.lang,values["short"],values["full"],values["help"],values["tip"])
        except (OSError,ValueError) as e:
            messagebox.showerror("JMGO Translator",str(e),parent=self)
            return False
        return True

    def apply(self):
        self.result=True
