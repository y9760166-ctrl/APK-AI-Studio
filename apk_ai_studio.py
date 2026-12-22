import json, os, re, sys, subprocess, threading, tkinter as tk, urllib.request, zipfile, shutil, tempfile
from pathlib import Path
from tkinter import ttk, filedialog, messagebox
from urllib.error import HTTPError, URLError
from datetime import datetime
from PIL import Image, ImageTk

APP_NAME = "APK AI Studio"
TOOLCHAIN = Path(r"C:\APK-Tools")
DEFAULT_JDK = Path(r"C:\APK-Tools\jdk-17.0.21.1+2")
DEFAULT_SDK = Path(r"C:\APK-Tools\Android\Sdk")
DEFAULT_GRADLE = Path(r"C:\APK-Tools\gradle-8.9")
CONFIG_FILE = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "APK AI Studio" / "paths.json"
JDK_URL = "https://api.adoptium.net/v3/binary/latest/17/ga/windows/x64/jdk/hotspot/normal/eclipse"
CMDLINE_URL = "https://dl.google.com/android/repository/commandlinetools-win-13114758_latest.zip"
GRADLE_URL = "https://services.gradle.org/distributions/gradle-8.9-bin.zip"
SYSTEM = """Create a complete, buildable native Android Java project. Return ONLY JSON:
{"files":{"settings.gradle":"...","build.gradle":"...","app/build.gradle":"...","app/src/main/AndroidManifest.xml":"...","app/src/main/java/com/example/generated/MainActivity.java":"...","app/src/main/res/values/strings.xml":"..."}}
Use Android Gradle Plugin 8.7.3, Gradle 8.9, compileSdk 35, targetSdk 35, minSdk 23, Java 17.
settings.gradle MUST configure pluginManagement repositories google(), mavenCentral(), gradlePluginPortal(), and dependencyResolutionManagement repositories google(), mavenCentral().
Root build.gradle must declare com.android.application version 8.7.3 apply false.
app/build.gradle must apply com.android.application and set namespace/applicationId com.example.generated, compileOptions JavaVersion.VERSION_17.
Include all resources and code needed. No external APIs or libraries unless essential. Make a functional, polished app matching the user's Hebrew request. No markdown fences."""

def safe_extract(zip_path, target):
    target = Path(target).resolve()
    with zipfile.ZipFile(zip_path) as z:
        for item in z.infolist():
            dest = (target / item.filename).resolve()
            if target != dest and target not in dest.parents:
                raise ValueError("ארכיון מכיל נתיב לא בטוח.")
        z.extractall(target)

class App:
    def __init__(self, root):
        self.root=root
        root.title("APK AI Studio | בונים אפליקציות Android בעזרת AI")
        root.geometry("1240x860")
        root.minsize(980,700)
        root.configure(bg="#06152c")
        self.project=None
        self.key=tk.StringVar()
        self.provider=tk.StringVar(value="Gemini (חינמי)")
        self.folder=tk.StringVar(value=str(Path.home()/"APK_AI_Projects"))
        saved = {}
        try:
            if CONFIG_FILE.exists(): saved = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception: saved = {}
        self.java_path_var = tk.StringVar(value=saved.get("java", str(DEFAULT_JDK)))
        self.sdk_path_var = tk.StringVar(value=saved.get("sdk", str(DEFAULT_SDK)))
        self.gradle_path_var = tk.StringVar(value=saved.get("gradle", str(DEFAULT_GRADLE)))
        self.status=tk.StringVar(value="מוכן להתחלה! בואו ליצור את האפליקציה הראשונה שלך.")
        style=ttk.Style()
        style.theme_use("clam")
        style.configure("TScrollbar",background="#174a7c",troughcolor="#071b35",arrowcolor="white")
        for name,bg in [("Green.TButton","#25b934"),("Blue.TButton","#0878e8"),("Purple.TButton","#7735d8"),("Dark.TButton","#173b66")]:
            style.configure(name,background=bg,foreground="white",font=("Arial",11,"bold"),padding=(12,9),borderwidth=0)
            style.map(name,background=[("active",bg)])
        # Scrollable page: the window keeps normal Windows controls and never relies on a screenshot.
        shell=tk.Frame(root,bg="#06152c"); shell.pack(fill="both",expand=True)
        self.canvas=tk.Canvas(shell,bg="#06152c",highlightthickness=0,bd=0)
        scroll=ttk.Scrollbar(shell,orient="vertical",command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right",fill="y"); self.canvas.pack(side="left",fill="both",expand=True)
        self.page=tk.Frame(self.canvas,bg="#06152c")
        self.page_window=self.canvas.create_window((0,0),window=self.page,anchor="nw")
        self.page.bind("<Configure>",lambda e:self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>",lambda e:self.canvas.itemconfigure(self.page_window,width=e.width))
        self.root.bind_all("<MouseWheel>",self._wheel_scroll)
        # Brand header with a hand-drawn Android/code mark; crisp at every window size.
        hero=tk.Canvas(self.page,height=190,bg="#071d3e",highlightthickness=1,highlightbackground="#0878e8")
        hero.pack(fill="x",padx=14,pady=(14,10))
        self._draw_brand(hero)
        hero.bind("<Configure>",lambda e:self._draw_brand(hero))
        body=tk.Frame(self.page,bg="#06152c"); body.pack(fill="both",expand=True,padx=14,pady=(0,12))
        nav=tk.Frame(body,bg="#081d3b",width=205,highlightthickness=1,highlightbackground="#1559a2")
        nav.pack(side="left",fill="y",padx=(0,12)); nav.pack_propagate(False)
        tk.Label(nav,text="תפריט ראשי",bg="#081d3b",fg="#79dfff",font=("Arial",14,"bold")).pack(pady=(18,14))
        for label,mark,color,cmd in [
            ("בית","⌂","#20a9ff",lambda:self.canvas.yview_moveto(0)),
            ("התקנת כלי בנייה","🤖","#bd82ff",self.install_toolchain),
            ("הגדרות","⚙","#ffd02e",self.open_settings),
            ("עזרה","ⓘ","#43d86b",self.show_help),
            ("יציאה","↪","#ff5968",root.destroy)]:
            tk.Button(nav,text=f"{mark}   {label}",command=cmd,anchor="e",bg="#102c52",fg=color,
                activebackground="#174779",activeforeground="white",relief="flat",bd=0,
                font=("Arial",12,"bold"),padx=12,pady=15,cursor="hand2").pack(fill="x",padx=9,pady=5)
        content=tk.Frame(body,bg="#06152c"); content.pack(side="right",fill="both",expand=True)
        card=tk.Frame(content,bg="#0b2c59",highlightthickness=1,highlightbackground="#147de0"); card.pack(fill="x",pady=(0,12))
        tk.Label(card,text="💬  תאר את האפליקציה שלך",bg="#0b2c59",fg="white",font=("Arial",19,"bold"),anchor="e").pack(fill="x",padx=18,pady=(15,5))
        tk.Label(card,text="כתוב בעברית מה האפליקציה צריכה לעשות:",bg="#0b2c59",fg="#d8e9ff",anchor="e").pack(fill="x",padx=18,pady=(0,8))
        self.prompt=tk.Text(card,height=5,wrap="word",font=("Arial",12),bg="#061a35",fg="#f5f8ff",
            insertbackground="white",relief="flat",padx=12,pady=10,highlightthickness=1,highlightbackground="#4b83bd")
        self.prompt.pack(fill="x",padx=16,pady=(0,12))
        self.prompt.tag_configure("rtl",justify="right")
        self._enable_paste(self.prompt)
        self.prompt.insert("1.0","בנה אפליקציה פשוטה לניהול משימות עם הוספה, סימון כהושלם ומחיקה.")
        self.prompt.tag_add("rtl","1.0","end")
        actions=tk.Frame(card,bg="#0b2c59"); actions.pack(fill="x",padx=16,pady=(0,14))
        ttk.Button(actions,text="✨  צור אפליקציה עם AI  ▶",style="Green.TButton",command=self.generate).pack(side="right",fill="x",expand=True,padx=(8,0))
        ttk.Button(actions,text="▣  דוגמה",style="Blue.TButton",command=self._set_example).pack(side="left",padx=4)
        ttk.Button(actions,text="🗑  נקה",style="Purple.TButton",command=lambda:self.prompt.delete("1.0","end")).pack(side="left",padx=4)
        keycard=tk.Frame(content,bg="#0c2445",highlightthickness=1,highlightbackground="#24558b"); keycard.pack(fill="x",pady=(0,12))
        tk.Label(keycard,text="🔑  בחירת ספק AI",bg="#0c2445",fg="white",font=("Arial",12,"bold"),anchor="e").pack(fill="x",padx=15,pady=(10,5))
        self.provider_box=ttk.Combobox(keycard,textvariable=self.provider,values=["Gemini (חינמי)","OpenAI"],state="readonly",justify="right")
        self.provider_box.pack(fill="x",padx=15,pady=(0,8))
        tk.Label(keycard,text="מפתח API של הספק שנבחר. Gemini מציע מסלול חינמי בכפוף למכסות.",bg="#0c2445",fg="#a9c2e2",anchor="e").pack(fill="x",padx=15,pady=(0,6))
        self.key_entry=tk.Entry(keycard,textvariable=self.key,show="•",justify="right",bg="#061a35",fg="white",insertbackground="white",relief="flat")
        self.key_entry.pack(fill="x",padx=15,pady=(0,12),ipady=8)
        self._enable_paste(self.key_entry)
        foldercard=tk.Frame(content,bg="#0c2445",highlightthickness=1,highlightbackground="#24558b"); foldercard.pack(fill="x",pady=(0,12))
        tk.Label(foldercard,text="📁  תיקיית שמירת הפרויקטים",bg="#0c2445",fg="white",font=("Arial",12,"bold"),anchor="e").pack(fill="x",padx=15,pady=(10,5))
        fr=tk.Frame(foldercard,bg="#0c2445"); fr.pack(fill="x",padx=15,pady=(0,11))
        tk.Entry(fr,textvariable=self.folder,justify="right",bg="#061a35",fg="white",insertbackground="white",relief="flat").pack(side="right",fill="x",expand=True,ipady=7,padx=(0,8))
        ttk.Button(fr,text="עיון",style="Dark.TButton",command=self.choose).pack(side="left")
        cards=tk.Frame(content,bg="#06152c"); cards.pack(fill="x",pady=(0,12))
        for title,lines,bg,accent in [
            ("מה תקבל בסיום?","פרויקט Android מלא\nקובץ APK להתקנה\nקוד מקור לעריכה","#211b59","#9d72ff"),
            ("כלי בניית APK","התקנה אוטומטית של JDK 17\nAndroid SDK\nGradle 8.9","#073d42","#21d4bd"),
            ("טיפים חשובים","תיאור ברור בעברית\nפרט מסכים וכפתורים\nאין צורך ב-Android Studio","#123f2b","#45df70")]:
            q=tk.Frame(cards,bg=bg,highlightthickness=1,highlightbackground=accent); q.pack(side="right",fill="both",expand=True,padx=4)
            tk.Label(q,text=title,bg=bg,fg="white",font=("Arial",12,"bold")).pack(fill="x",padx=10,pady=(10,6))
            tk.Label(q,text=lines,bg=bg,fg="#e8f1ff",font=("Arial",10),justify="right",anchor="e").pack(fill="x",padx=10,pady=(0,12))
        statuscard=tk.Frame(content,bg="#092b43",highlightthickness=1,highlightbackground="#147d8d"); statuscard.pack(fill="x",pady=(0,10))
        tk.Label(statuscard,text="●  סטטוס מערכת",bg="#092b43",fg="#37e2ad",font=("Arial",11,"bold")).pack(side="right",padx=12,pady=10)
        tk.Label(statuscard,textvariable=self.status,bg="#092b43",fg="white",anchor="e").pack(side="right",fill="x",expand=True,pady=10)
        logcard=tk.Frame(content,bg="#0c2445",highlightthickness=1,highlightbackground="#24558b"); logcard.pack(fill="both",expand=True,pady=(0,12))
        tk.Label(logcard,text="יומן פעילות והודעות",bg="#0c2445",fg="white",font=("Arial",12,"bold"),anchor="e").pack(fill="x",padx=12,pady=(9,5))
        self.log=tk.Text(logcard,wrap="word",state="disabled",height=7,bg="#061a35",fg="#cfe0f5",relief="flat",padx=9,pady=7,font=("Consolas",9))
        self.log.pack(fill="both",expand=True,padx=10,pady=(0,10))
        buildrow=tk.Frame(content,bg="#06152c"); buildrow.pack(fill="x",pady=(0,12))
        ttk.Button(buildrow,text="🤖  התקנת כלי בניית APK",style="Dark.TButton",command=self.install_toolchain).pack(side="right",padx=4)
        ttk.Button(buildrow,text="⚙  בניית APK",style="Blue.TButton",command=self.build).pack(side="right",padx=4)
        tk.Label(self.page,text="APK AI Studio  •  בונים אפליקציות באנדרואיד בעזרת AI",bg="#041329",fg="#9dbde2",font=("Arial",9)).pack(fill="x",padx=14,pady=(0,12))
        self.root.after(200,self.check_toolchain)
        self.write("ברוך הבא ל־APK AI Studio. הממשק החדש אינו תלוי בתמונת רקע חיצונית, והגלילה זמינה לאורך כל הדף.")

    def _enable_paste(self, widget):
        # Consistent clipboard shortcuts and a right-click menu for Entry and Text.
        menu = tk.Menu(widget, tearoff=0)

        def paste():
            try:
                value = self.root.clipboard_get()
                if isinstance(widget, tk.Text):
                    try:
                        widget.delete("sel.first", "sel.last")
                    except tk.TclError:
                        pass
                    widget.insert(tk.INSERT, value)
                else:
                    try:
                        widget.delete(tk.SEL_FIRST, tk.SEL_LAST)
                    except tk.TclError:
                        pass
                    widget.insert(tk.INSERT, value)
            except tk.TclError:
                self.write("הלוח ריק או שהתוכן אינו זמין להדבקה.")

        def select_all():
            if isinstance(widget, tk.Text):
                widget.tag_add("sel", "1.0", "end-1c")
                widget.mark_set(tk.INSERT, "end-1c")
            else:
                widget.select_range(0, tk.END)
                widget.icursor(tk.END)

        menu.add_command(label="הדבק", command=paste)
        menu.add_command(label="העתק", command=lambda: widget.event_generate("<<Copy>>"))
        menu.add_command(label="גזור", command=lambda: widget.event_generate("<<Cut>>"))
        menu.add_command(label="בחר הכול", command=select_all)

        def show_menu(event):
            try:
                menu.tk_popup(event.x_root, event.y_root)
            finally:
                menu.grab_release()

        widget.bind("<Button-3>", show_menu)
        widget.bind("<Control-v>", lambda event: (widget.event_generate("<<Paste>>"), "break")[1])
        widget.bind("<Control-V>", lambda event: (widget.event_generate("<<Paste>>"), "break")[1])
        widget.bind("<Shift-Insert>", lambda event: (widget.event_generate("<<Paste>>"), "break")[1])

    def _draw_brand(self,cv):
        w=max(cv.winfo_width(),600); h=max(cv.winfo_height(),130)
        cv.delete("all")
        cv.create_rectangle(0,0,w,h,fill="#071d3e",outline="")
        cv.create_oval(-100,20,390,h+180,outline="#0878d8",width=4)
        cv.create_oval(-80,32,360,h+130,outline="#11c8ee",width=2)
        # Friendly Android mascot and code tile
        cv.create_oval(54,25,154,125,fill="#8be52d",outline="#b8ff62",width=2)
        cv.create_line(78,30,63,8,fill="#8be52d",width=7); cv.create_line(130,30,145,8,fill="#8be52d",width=7)
        cv.create_oval(80,59,94,73,fill="#062b35",outline=""); cv.create_oval(116,59,130,73,fill="#062b35",outline="")
        cv.create_rectangle(40,85,168,139,fill="#8be52d",outline="")
        cv.create_rectangle(133,82,226,151,fill="#09294e",outline="#18bde9",width=3)
        cv.create_text(180,116,text="‹/›",fill="#d8f4ff",font=("Arial",25,"bold"))
        tx=260
        cv.create_text(tx,63,text="APK AI Studio",fill="white",font=("Arial",35,"bold"),anchor="w")
        cv.create_text(tx,111,text="בונים אפליקציות Android בעזרת AI",fill="#ffc928",font=("Arial",18,"bold"),anchor="w")
        cv.create_text(tx,151,text="תיאור פשוט בעברית   •   קוד מקצועי   •   APK מוכן להתקנה",fill="#e2efff",font=("Arial",11),anchor="w")

    def _wheel_scroll(self,event):
        if getattr(event,"delta",0):
            self.canvas.yview_scroll(-1 if event.delta>0 else 1,"units")
        return "break"
    def _set_example(self):
        self.prompt.delete("1.0","end")
        self.prompt.insert("1.0","בנה אפליקציה לניהול משימות בעברית: הוספה, עריכה, מחיקה, סימון כהושלם וחיפוש.")
        self.prompt.tag_add("rtl","1.0","end")
    def open_settings(self):
        win=tk.Toplevel(self.root); win.title("הגדרות"); win.geometry("820x470"); win.configure(bg="#0b2344")
        win.transient(self.root)
        tk.Label(win,text="הגדרות APK AI Studio",bg="#0b2344",fg="#79dfff",font=("Arial",16,"bold")).pack(anchor="e",padx=20,pady=(16,10))
        tk.Label(win,text="ספק AI: "+self.provider.get(),bg="#0b2344",fg="white",font=("Arial",12,"bold")).pack(anchor="e",padx=20,pady=(4,4))
        provider_box=ttk.Combobox(win,textvariable=self.provider,values=["Gemini (חינמי)","OpenAI"],state="readonly",justify="right")
        provider_box.pack(fill="x",padx=20,pady=(0,8))
        settings_key_entry = tk.Entry(win,textvariable=self.key,show="•",justify="right",bg="#061a35",fg="white",insertbackground="white",relief="flat")
        settings_key_entry.pack(fill="x",padx=20,ipady=8)
        self._enable_paste(settings_key_entry)
        tk.Label(win,text="נתיבי כלי הבנייה המקומיים (ניתן לשנות)",bg="#0b2344",fg="#21d4bd",font=("Arial",12,"bold")).pack(anchor="e",padx=20,pady=(16,8))
        def path_row(label, variable):
            row=tk.Frame(win,bg="#0b2344"); row.pack(fill="x",padx=20,pady=4)
            tk.Label(row,text=label,width=16,anchor="e",bg="#0b2344",fg="white").pack(side="right",padx=(8,0))
            tk.Entry(row,textvariable=variable,justify="left",bg="#061a35",fg="white",insertbackground="white",relief="flat").pack(side="right",fill="x",expand=True,ipady=6)
            def browse():
                chosen=filedialog.askdirectory(parent=win,title="בחר תיקייה: "+label)
                if chosen: variable.set(chosen)
            tk.Button(row,text="עיון",command=browse,bg="#174a7c",fg="white",relief="flat",padx=12).pack(side="left",padx=(8,0))
        path_row("תיקיית JDK 17",self.java_path_var)
        path_row("תיקיית Android SDK",self.sdk_path_var)
        path_row("תיקיית Gradle 8.9",self.gradle_path_var)
        tk.Label(win,text="תיקיית שמירת הפרויקטים",bg="#0b2344",fg="white",font=("Arial",11,"bold")).pack(anchor="e",padx=20,pady=(14,4))
        row=tk.Frame(win,bg="#0b2344"); row.pack(fill="x",padx=20)
        tk.Entry(row,textvariable=self.folder,justify="right",bg="#061a35",fg="white",insertbackground="white",relief="flat").pack(side="right",fill="x",expand=True,ipady=6)
        tk.Button(row,text="עיון",command=self.choose,bg="#174a7c",fg="white",relief="flat").pack(side="left",padx=8)
        def save_and_close():
            try:
                CONFIG_FILE.parent.mkdir(parents=True,exist_ok=True)
                CONFIG_FILE.write_text(json.dumps({"java":self.java_path_var.get().strip(),"sdk":self.sdk_path_var.get().strip(),"gradle":self.gradle_path_var.get().strip()},ensure_ascii=False,indent=2),encoding="utf-8")
                self.check_toolchain()
                self.write("הגדרות הנתיבים נשמרו.")
                win.destroy()
            except Exception as e: messagebox.showerror("שגיאה בשמירת הגדרות",str(e),parent=win)
        tk.Button(win,text="שמור הגדרות",command=save_and_close,bg="#0878e8",fg="white",relief="flat",font=("Arial",11,"bold"),padx=20,pady=8).pack(pady=14)
    def show_help(self):
        messagebox.showinfo("עזרה","1. בחר ספק AI והזן מפתח API מתאים.\n2. לתחילת עבודה ללא תשלום בחר Gemini ופתח https://aistudio.google.com/apikey ליצירת מפתח.\n3. תאר את האפליקציה ולחץ צור אפליקציה עם AI.\n4. התקן כלי בנייה פעם אחת ובנה APK.")
    def choose(self):
        p=filedialog.askdirectory()
        if p:self.folder.set(p)
    def write(self, msg):
        def add():
            self.log.configure(state="normal"); self.log.insert("end", msg + "\n"); self.log.see("end"); self.log.configure(state="disabled")
        self.root.after(0, add)
    def set_status(self, msg):
        self.root.after(0, lambda: self.status.set(msg))
    def choose(self):
        p = filedialog.askdirectory()
        if p: self.folder.set(p)
    def sdk_path(self):
        return Path(self.sdk_path_var.get()).expanduser()
    def gradle_path(self):
        return Path(self.gradle_path_var.get()).expanduser() / "bin" / "gradle.bat"
    def check_toolchain(self):
        java=self.jdk_path()
        ok = bool(java and self.gradle_path().exists() and (self.sdk_path() / "platforms" / "android-35" / "android.jar").exists() and (self.sdk_path() / "build-tools" / "35.0.0" / "aapt.exe").exists())
        self.status.set("כלי הבנייה המקומיים זוהו ומוכנים." if ok else "חסרים כלי בנייה או שנתיביהם אינם נכונים. בדוק בהגדרות.")
    def jdk_path(self):
        configured=Path(self.java_path_var.get()).expanduser()
        if (configured / "bin" / "java.exe").exists(): return configured
        if TOOLCHAIN.exists():
            for p in TOOLCHAIN.glob("jdk-*"):
                if (p / "bin" / "java.exe").exists(): return p
        return None
    def download(self, url, dest, label):
        dest = Path(dest); dest.parent.mkdir(parents=True, exist_ok=True)
        self.write("מוריד " + label + "...")
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 APK-AI-Studio/1.1", "Accept": "application/zip, application/octet-stream, */*"})
        try:
            with urllib.request.urlopen(req, timeout=120) as response, open(dest, "wb") as f:
                total = int(response.headers.get("Content-Length", "0")); done = 0
                final_url = response.geturl()
                content_type = response.headers.get("Content-Type", "unknown")
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk: break
                    f.write(chunk); done += len(chunk)
                    if total: self.set_status(f"{label}: {done*100//total}%")
            if done < 4:
                raise RuntimeError(f"{label}: הקובץ שהתקבל ריק או קצר מדי ({done} bytes).")
            with open(dest, "rb") as check:
                signature = check.read(4)
            if signature[:2] != b"PK":
                with open(dest, "rb") as check:
                    sample = check.read(240).decode("utf-8", "replace").replace("\\r", " ").replace("\\n", " ")
                raise RuntimeError(
                    f"{label}: השרת לא החזיר ZIP תקין. Content-Type={content_type}; "
                    f"כתובת סופית={final_url}; תחילת התשובה={sample[:180]}. "
                    "ייתכן שההורדה נחסמה/הוחלפה בדף שגיאה של סינון הרשת."
                )
            with zipfile.ZipFile(dest) as archive:
                bad = archive.testzip()
                if bad:
                    raise RuntimeError(f"{label}: קובץ ZIP פגום (הקובץ הפנימי {bad}).")
        except Exception:
            if dest.exists():
                try: dest.unlink()
                except OSError: pass
            raise
        self.write(f"{label} הורד ונבדק בהצלחה ({done//1024//1024} MB).")
    def install_toolchain(self):
        threading.Thread(target=self._install_toolchain, daemon=True).start()
    def _run_sdkmanager(self, sdkmanager, sdk_root, args, env, timeout, stage):
        # Run the .bat through the Windows shell with one correctly quoted command line.
        # Avoid nested cmd.exe /s /c quoting, which breaks paths containing spaces.
        command = '"' + str(sdkmanager) + '" --sdk_root="' + str(sdk_root) + '" --verbose'
        for arg in args:
            command += ' "' + str(arg) + '"'
        self.write("שלב התקנה: " + stage)
        p = subprocess.run(command, shell=True, input=("y\\n" * 80),
            text=True, capture_output=True, env=env, timeout=timeout)
        output = (p.stdout or "") + "\\n" + (p.stderr or "")
        self.write(output[-10000:] if output.strip() else "(Android SDK Manager לא החזיר פלט.)")
        if p.returncode != 0:
            detail = output.strip()[-1800:] or "אין פירוט מהתהליך."
            raise RuntimeError(f"{stage} נכשל (קוד {p.returncode}). פרטים: {detail}")
        return output

    def _install_toolchain(self):
        try:
            TOOLCHAIN.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory() as td:
                td = Path(td)
                jzip = td / "jdk.zip"; self.download(JDK_URL, jzip, "JDK 17")
                safe_extract(jzip, TOOLCHAIN)
                czip = td / "cmdline.zip"; self.download(CMDLINE_URL, czip, "Android command-line tools")
                unpack = td / "cmdline"; safe_extract(czip, unpack)
                src = unpack / "cmdline-tools"
                sdk = self.sdk_path(); target = sdk / "cmdline-tools" / "latest"
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists(): shutil.rmtree(target)
                shutil.move(str(src), str(target))
                gzip = td / "gradle.zip"; self.download(GRADLE_URL, gzip, "Gradle 8.9")
                safe_extract(gzip, TOOLCHAIN)
            java = self.jdk_path()
            sdk = self.sdk_path()
            sdkmanager = sdk / "cmdline-tools" / "latest" / "bin" / "sdkmanager.bat"
            if not java or not (java / "bin" / "java.exe").exists():
                raise RuntimeError("לא נמצא java.exe לאחר חילוץ JDK 17.")
            if not sdkmanager.exists():
                raise RuntimeError("לא נמצא sdkmanager.bat בתיקיית Android command-line tools.")
            env = os.environ.copy()
            env["JAVA_HOME"] = str(java); env["ANDROID_HOME"] = str(sdk); env["ANDROID_SDK_ROOT"] = str(sdk)
            env["PATH"] = str(java / "bin") + os.pathsep + env["PATH"]
            version = subprocess.run([str(java / "bin" / "java.exe"), "-version"],capture_output=True,text=True,env=env,timeout=30)
            self.write("בדיקת Java: " + ((version.stderr or version.stdout).strip()[-500:]))
            if version.returncode != 0: raise RuntimeError("Java 17 לא מצליח לפעול: " + (version.stderr or version.stdout)[-1000:])
            self._run_sdkmanager(sdkmanager,sdk,["--licenses"],env,900,"קבלת רישיונות Android")
            self._run_sdkmanager(sdkmanager,sdk,["platform-tools","platforms;android-35","build-tools;35.0.0"],env,1800,"התקנת Android SDK (Platform 35, Build Tools ו-Platform Tools)")
            required=[sdk/"platform-tools"/"adb.exe",sdk/"platforms"/"android-35"/"android.jar",sdk/"build-tools"/"35.0.0"/"aapt.exe"]
            missing=[str(x) for x in required if not x.exists()]
            if missing: raise RuntimeError("ההתקנה הסתיימה אך חסרים קבצים: " + ", ".join(missing))
            self.write("התקנת כלי הבנייה הסתיימה בהצלחה.")
            self.set_status("כלי הבנייה מותקנים ומוכנים.")
        except Exception as e:
            self.write("שגיאה בהתקנת כלי הבנייה: " + str(e))
            self.set_status("ההתקנה נכשלה — פתח את יומן הפעילות לפרטים.")
    def generate(self):
        key = self.key.get().strip(); prompt = self.prompt.get("1.0", "end").strip()
        if not key or not prompt:
            messagebox.showwarning(APP_NAME, "יש להזין מפתח API של הספק שנבחר ותיאור אפליקציה."); return
        threading.Thread(target=self._generate, args=(key, prompt, self.provider.get()), daemon=True).start()
    def _generate(self, key, prompt, provider):
        try:
            self.project = None
            if provider.startswith("Gemini"):
                self.write("פונה ל-Google Gemini ומייצר את קובצי האפליקציה...")
                payload = {
                    "systemInstruction":{"parts":[{"text":SYSTEM}]},
                    "contents":[{"role":"user","parts":[{"text":"Return the complete Android project as JSON. The response must be a JSON object with a files property. User request:\\n"+prompt}]}],
                    "generationConfig":{"responseMimeType":"application/json","temperature":0.2}
                }
                url="https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"
                headers={"x-goog-api-key":key,"Content-Type":"application/json"}
            else:
                self.write("פונה ל-OpenAI ומייצר את קובצי האפליקציה...")
                payload={"model":"gpt-4.1-mini","instructions":SYSTEM,"input":"Return the complete Android project as JSON. The response must be a JSON object with a files property. User request:\\n"+prompt,"text":{"format":{"type":"json_object"}}}
                url="https://api.openai.com/v1/responses"
                headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"}
            req=urllib.request.Request(url,data=json.dumps(payload).encode("utf-8"),headers=headers,method="POST")
            with urllib.request.urlopen(req,timeout=300) as res: data=json.loads(res.read().decode("utf-8"))
            if provider.startswith("Gemini"):
                candidates=data.get("candidates",[])
                out="".join(p.get("text","") for p in (candidates[0].get("content",{}).get("parts",[]) if candidates else []))
                if not out:
                    reason=candidates[0].get("finishReason","לא ידוע") if candidates else "ללא תשובת מועמד"
                    raise ValueError("Gemini לא החזיר קוד. סיבת הסיום: "+str(reason)+". בדוק את המכסה או נסה שוב מאוחר יותר.")
            else:
                out=data.get("output_text") or "".join(c.get("text","") for item in data.get("output",[]) for c in item.get("content",[]) if c.get("type")=="output_text")
            result=json.loads(out)
            files=result.get("files",{}) if isinstance(result,dict) else {}
            if not isinstance(files,dict) or not files: raise ValueError("לא התקבלו קובצי פרויקט תקינים מה-AI.")
            required=["settings.gradle","build.gradle","app/build.gradle","app/src/main/AndroidManifest.xml"]
            missing=[n for n in required if n not in files]
            if missing: raise ValueError("ה-AI לא החזיר את קובצי Android החיוניים: "+", ".join(missing))
            base=Path(self.folder.get()); base.mkdir(parents=True,exist_ok=True)
            dest=base/("AndroidApp_"+datetime.now().strftime("%Y%m%d_%H%M%S"))
            written=0
            for name,content in files.items():
                rel=Path(str(name))
                if rel.is_absolute() or ".." in rel.parts or not isinstance(content,str): continue
                full=(dest/rel).resolve()
                if dest.resolve() not in full.parents: continue
                full.parent.mkdir(parents=True,exist_ok=True); full.write_text(content,encoding="utf-8"); written+=1
            if not (dest/"app/src/main/AndroidManifest.xml").is_file() or not (dest/"app/build.gradle").is_file():
                raise ValueError("שמירת קובצי הפרויקט לא הושלמה. לא נוצר פרויקט Android תקין.")
            self.project=dest
            self.write(f"הפרויקט נוצר בהצלחה ({written} קבצים): "+str(dest))
            self.write("כעת ניתן ללחוץ על ׳בניית APK׳.")
        except HTTPError as e:
            detail=e.read().decode("utf-8","replace")[:1800]
            self.write("שגיאת API: "+str(e.code)+" "+detail)
        except Exception as e: self.write("שגיאה ביצירת הפרויקט: "+str(e))
    def build(self):
        folder = self.project or filedialog.askdirectory(title="בחר תיקיית פרויקט Android או תיקיית האב שלה")
        if not folder: return
        selected = Path(folder)
        def has_gradle_root(p):
            return any((p / n).is_file() for n in ("settings.gradle", "settings.gradle.kts", "settings.gradle.dcl")) and any((p / n).is_file() for n in ("build.gradle", "build.gradle.kts", "build.gradle.dcl"))
        if has_gradle_root(selected):
            project_root = selected
        else:
            # Users sometimes select the output parent folder instead of the generated project.
            candidates = []
            try:
                for p in selected.glob("*"):
                    if p.is_dir() and has_gradle_root(p):
                        candidates.append(p)
                if not candidates:
                    for p in selected.glob("*/*"):
                        if p.is_dir() and has_gradle_root(p):
                            candidates.append(p)
            except OSError:
                pass
            if candidates:
                project_root = max(candidates, key=lambda p: p.stat().st_mtime)
                self.write("נבחרה אוטומטית תיקיית הפרויקט: " + str(project_root))
            elif (selected / "app" / "build.gradle").is_file() or (selected / "app" / "build.gradle.kts").is_file():
                # Repair missing root Gradle configuration when the Android app module exists.
                (selected / "settings.gradle").write_text(
                    "pluginManagement {\\n    repositories { google(); mavenCentral(); gradlePluginPortal() }\\n}\\n"
                    "dependencyResolutionManagement {\\n    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)\\n    repositories { google(); mavenCentral() }\\n}\\n"
                    "rootProject.name = 'GeneratedAndroidApp'\\ninclude ':app'\\n", encoding="utf-8")
                (selected / "build.gradle").write_text(
                    "plugins { id 'com.android.application' version '8.7.3' apply false }\\n", encoding="utf-8")
                project_root = selected
                self.write("נוצרו קובצי Gradle ראשיים שחסרו בפרויקט.")
            else:
                messagebox.showerror(APP_NAME,
                    "לא נמצאה תיקיית פרויקט Android תקינה בתוך התיקייה שנבחרה.\\n"
                    "ודא שיצרת אפליקציה באמצעות 'צור אפליקציה עם AI' לפני בניית APK.")
                self.write("לא נמצאו settings.gradle ו-build.gradle בתיקייה שנבחרה או בתיקיות שמתחתיה.")
                return
        self.project = project_root
        threading.Thread(target=self._build, daemon=True).start()
    def _build(self):
        try:
            java = self.jdk_path()
            gradle = self.gradle_path()
            sdk = self.sdk_path()
            if not java or not gradle.exists() or not (sdk / "platforms" / "android-35").exists():
                self.write("כלי הבנייה אינם מותקנים. לחץ תחילה על ׳התקנת כלי בניית APK׳."); return
            env = os.environ.copy(); env["JAVA_HOME"] = str(java); env["ANDROID_HOME"] = str(sdk); env["ANDROID_SDK_ROOT"] = str(sdk)
            env["PATH"] = str(java / "bin") + os.pathsep + str(sdk / "platform-tools") + os.pathsep + env["PATH"]
            self.write("מתחיל לבנות APK. הבנייה הראשונה עשויה להימשך זמן רב ולהוריד תלויות.")
            p = subprocess.run([str(gradle), "--no-daemon", "assembleDebug"], cwd=str(self.project), capture_output=True, text=True, timeout=2400, env=env)
            self.write((p.stdout + "\n" + p.stderr)[-12000:])
            apk = self.project / "app" / "build" / "outputs" / "apk" / "debug" / "app-debug.apk"
            if p.returncode == 0 and apk.exists(): self.write("הצלחה! קובץ APK מוכן: " + str(apk))
            else: self.write("בניית APK נכשלה. הודעת Gradle מופיעה למעלה.")
        except subprocess.TimeoutExpired: self.write("הבנייה חרגה ממגבלת הזמן.")
        except Exception as e: self.write("שגיאה בבניית APK: " + str(e))

if __name__ == "__main__":
    root = tk.Tk(); App(root); root.mainloop()
