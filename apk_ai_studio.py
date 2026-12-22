import json, os, re, sys, subprocess, threading, tkinter as tk, urllib.request, zipfile, shutil, tempfile
from pathlib import Path
from tkinter import ttk, filedialog, messagebox
from urllib.error import HTTPError, URLError
from datetime import datetime

APP_NAME = "APK AI Studio"
TOOLCHAIN = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "APK AI Studio" / "toolchain"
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
        root.geometry("1280x900"); root.minsize(980,720); root.configure(bg="#06152c")
        try: root.iconbitmap(str(Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parent))/"apk_ai_studio.ico"))
        except Exception: pass
        self.colors={"bg":"#06152c","panel":"#0b2c59","green":"#27bd37","blue":"#0878e8"}
        st=ttk.Style(); st.theme_use("clam"); st.configure(".",font=("Arial",11))
        for name,bg,fg in [("Green.TButton","#22b934","white"),("Blue.TButton","#0878e8","white"),("Purple.TButton","#7735d8","white"),("Dark.TButton","#173b66","white")]:
            st.configure(name,background=bg,foreground=fg,font=("Arial",11,"bold"),padding=(13,10),borderwidth=0)
            st.map(name,background=[("active",bg)])
        wrap=tk.Frame(root,bg="#06152c"); wrap.pack(fill="both",expand=True)
        self.canvas=tk.Canvas(wrap,bg="#06152c",highlightthickness=0)
        sb=ttk.Scrollbar(wrap,orient="vertical",command=self.canvas.yview); sb.pack(side="right",fill="y")
        self.canvas.configure(yscrollcommand=sb.set); self.canvas.pack(side="left",fill="both",expand=True)
        page=tk.Frame(self.canvas,bg="#06152c"); win=self.canvas.create_window((0,0),window=page,anchor="nw")
        page.bind("<Configure>",lambda e:self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>",lambda e:self.canvas.itemconfigure(win,width=e.width))
        self.canvas.bind_all("<MouseWheel>",lambda e:self.canvas.yview_scroll(int(-e.delta/120),"units"))
        hero=tk.Canvas(page,height=250,bg="#061a39",highlightthickness=1,highlightbackground="#1761a8")
        hero.pack(fill="x",padx=14,pady=(14,10)); hero.bind("<Configure>",lambda e:self._draw_hero(hero,e.width,e.height))
        self._draw_hero(hero,1200,250)
        body=tk.Frame(page,bg="#06152c"); body.pack(fill="both",expand=True,padx=14,pady=(0,12))
        nav=tk.Frame(body,bg="#081d3b",width=205,highlightthickness=1,highlightbackground="#1559a2")
        nav.pack(side="left",fill="y",padx=(0,12)); nav.pack_propagate(False)
        tk.Label(nav,text="תפריט ראשי",bg="#081d3b",fg="#7ddfff",font=("Arial",14,"bold")).pack(pady=(18,14))
        for label,sym,color,cmd in [("בית","⌂","#20a9ff",lambda:self.canvas.yview_moveto(0)),("התקנת כלי בנייה","🤖","#b36aff",self.install_toolchain),("בניית APK","⚙","#ffc928",self.build),("עזרה","ⓘ","#39d66b",lambda:messagebox.showinfo("עזרה","הזן מפתח, תאר אפליקציה, צור פרויקט ובנה APK.")),("יציאה","↪","#ff5968",root.destroy)]:
            tk.Button(nav,text=f"{sym}   {label}",command=cmd,anchor="e",bg="#102c52",fg=color,activebackground="#174779",activeforeground="white",relief="flat",bd=0,font=("Arial",12,"bold"),padx=13,pady=15,cursor="hand2").pack(fill="x",padx=9,pady=5)
        content=tk.Frame(body,bg="#06152c"); content.pack(side="right",fill="both",expand=True)
        card=tk.Frame(content,bg="#0b2c59",highlightthickness=1,highlightbackground="#147de0"); card.pack(fill="x",pady=(0,12))
        tk.Label(card,text="💬  תאר את האפליקציה שלך",bg="#0b2c59",fg="white",font=("Arial",19,"bold"),anchor="e").pack(fill="x",padx=20,pady=(16,5))
        tk.Label(card,text="כתוב כאן בעברית מה אתה רוצה שהאפליקציה תעשה:",bg="#0b2c59",fg="#d8e9ff",anchor="e").pack(fill="x",padx=20,pady=(0,8))
        self.prompt=tk.Text(card,height=6,wrap="word",font=("Arial",12),bg="#061a35",fg="#f5f8ff",insertbackground="white",relief="flat",padx=14,pady=12,highlightthickness=1,highlightbackground="#4b83bd")
        self.prompt.pack(fill="x",padx=18,pady=(0,14)); self.prompt.tag_configure("rtl",justify="right")
        self.prompt.insert("1.0","בנה אפליקציה פשוטה לניהול משימות עם הוספה, סימון כהושלם ומחיקה."); self.prompt.tag_add("rtl","1.0","end")
        keycard=tk.Frame(content,bg="#0c2445",highlightthickness=1,highlightbackground="#24558b"); keycard.pack(fill="x",pady=(0,12))
        tk.Label(keycard,text="🔑  מפתח OpenAI",bg="#0c2445",fg="white",font=("Arial",13,"bold"),anchor="e").pack(fill="x",padx=17,pady=(12,5))
        tk.Label(keycard,text="המפתח נשאר במחשב שלך ומשמש ליצירת קוד האפליקציה.",bg="#0c2445",fg="#a9c2e2",anchor="e").pack(fill="x",padx=17,pady=(0,8))
        self.key=tk.StringVar(); self.key_entry=tk.Entry(keycard,textvariable=self.key,show="•",justify="right",bg="#061a35",fg="white",insertbackground="white",relief="flat",font=("Arial",11)); self.key_entry.pack(fill="x",padx=17,pady=(0,14),ipady=9)
        pathcard=tk.Frame(content,bg="#0c2445",highlightthickness=1,highlightbackground="#24558b"); pathcard.pack(fill="x",pady=(0,12))
        tk.Label(pathcard,text="📁  מיקום שמירת הפרויקטים",bg="#0c2445",fg="white",font=("Arial",12,"bold"),anchor="e").pack(fill="x",padx=17,pady=(12,6))
        prow=tk.Frame(pathcard,bg="#0c2445"); prow.pack(fill="x",padx=17,pady=(0,13))
        self.folder=tk.StringVar(value=str(Path.home()/"APK_AI_Projects"))
        self.folder_entry=tk.Entry(prow,textvariable=self.folder,justify="right",bg="#061a35",fg="white",insertbackground="white",relief="flat"); self.folder_entry.pack(side="right",fill="x",expand=True,ipady=8,padx=(0,9))
        ttk.Button(prow,text="עיון בתיקיות",style="Dark.TButton",command=self.choose).pack(side="left")
        actions=tk.Frame(content,bg="#06152c"); actions.pack(fill="x",pady=(2,13))
        ttk.Button(actions,text="✨  צור אפליקציה עם AI  ▶",style="Green.TButton",command=self.generate).pack(side="right",fill="x",expand=True,padx=(8,0))
        ttk.Button(actions,text="🗑 נקה",style="Purple.TButton",command=lambda:self.prompt.delete("1.0","end")).pack(side="left",padx=5)
        ttk.Button(actions,text="⚙ כלי בנייה",style="Dark.TButton",command=self.install_toolchain).pack(side="left",padx=5)
        ttk.Button(actions,text="בנה APK",style="Blue.TButton",command=self.build).pack(side="left",padx=5)
        cards=tk.Frame(content,bg="#06152c"); cards.pack(fill="x",pady=(0,12))
        for title,txt,bg,accent in [("מה תקבל בסיום?","פרויקט Android מלא\nקובץ APK להתקנה\nקוד מקור לעריכה","#211b59","#9d72ff"),("כלי בניית APK","JDK 17\nAndroid SDK\nGradle 8.9","#073d42","#21d4bd"),("טיפים חשובים","תיאור פשוט בעברית\nפרט מסכים וכפתורים\nאין צורך ב-Android Studio","#123f2b","#45df70")]:
            q=tk.Frame(cards,bg=bg,highlightthickness=1,highlightbackground=accent); q.pack(side="right",fill="both",expand=True,padx=4)
            tk.Label(q,text=title,bg=bg,fg="white",font=("Arial",13,"bold")).pack(fill="x",padx=12,pady=(12,7))
            tk.Label(q,text=txt,bg=bg,fg="#e8f1ff",font=("Arial",10),justify="right",anchor="e").pack(fill="x",padx=12,pady=(0,14))
        status=tk.Frame(content,bg="#092b43",highlightthickness=1,highlightbackground="#147d8d"); status.pack(fill="x",pady=(0,10))
        tk.Label(status,text="●  סטטוס מערכת",bg="#092b43",fg="#37e2ad",font=("Arial",11,"bold")).pack(side="right",padx=13,pady=11)
        self.status=tk.StringVar(value="בודק רכיבי בנייה..."); tk.Label(status,textvariable=self.status,bg="#092b43",fg="white",anchor="e").pack(side="right",fill="x",expand=True,pady=11)
        logcard=tk.Frame(content,bg="#0c2445",highlightthickness=1,highlightbackground="#24558b"); logcard.pack(fill="both",expand=True,pady=(0,12))
        tk.Label(logcard,text="יומן פעילות והתקדמות",bg="#0c2445",fg="white",font=("Arial",12,"bold"),anchor="e").pack(fill="x",padx=14,pady=(10,6))
        self.log=tk.Text(logcard,wrap="word",state="disabled",height=8,bg="#061a35",fg="#cfe0f5",relief="flat",padx=10,pady=8,font=("Consolas",9)); self.log.pack(fill="both",expand=True,padx=12,pady=(0,12))
        tk.Label(page,text="♥  APK AI Studio  •  נבנה במיוחד עבורך",bg="#041329",fg="#a9c7ec",font=("Arial",10)).pack(fill="x",padx=14,pady=(0,14))
        self.project=None; self.root.after(200,self.check_toolchain); self.write("ברוך הבא ל־APK AI Studio. בפעם הראשונה יש להתקין את כלי הבנייה.")
    def _draw_hero(self,cv,w,h):
        cv.delete("all"); cv.create_rectangle(0,0,w,h,fill="#061a39",outline="")
        for i,col in enumerate(["#063b83","#0758b0","#0878d8"]): cv.create_arc(-100+i*20,10+i*15,510+i*30,260-i*8,start=195,extent=145,style="arc",outline=col,width=3)
        x,y=140,128
        cv.create_oval(x-55,y-70,x+55,y+40,fill="#8be52d",outline="#b8ff62",width=3); cv.create_rectangle(x-55,y-20,x+55,y+40,fill="#8be52d",outline="")
        cv.create_line(x-30,y-65,x-48,y-100,fill="#8be52d",width=8); cv.create_line(x+30,y-65,x+48,y-100,fill="#8be52d",width=8)
        cv.create_oval(x-30,y-38,x-16,y-24,fill="#062b35",outline=""); cv.create_oval(x+16,y-38,x+30,y-24,fill="#062b35",outline="")
        cv.create_rectangle(180,132,340,222,fill="#09294e",outline="#18bde9",width=4); cv.create_text(260,176,text="‹ / ›",fill="#d8f4ff",font=("Arial",36,"bold"))
        tx=max(380,int(w*.40)); cv.create_text(tx,78,text="APK AI Studio",fill="white",font=("Arial",44,"bold"),anchor="w")
        cv.create_text(tx,140,text="בונים אפליקציות Android בעזרת AI",fill="#ffc928",font=("Arial",22,"bold"),anchor="w")
        cv.create_text(tx,185,text="תיאור פשוט בעברית  •  קוד מקצועי  •  APK מוכן להתקנה",fill="#e2efff",font=("Arial",13),anchor="w")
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
    def check_toolchain(self):
        ok = self.jdk_path() and (TOOLCHAIN / "gradle-8.9" / "bin" / "gradle.bat").exists() and (TOOLCHAIN / "android-sdk" / "platforms" / "android-35").exists()
        self.status.set("כלי הבנייה מותקנים ומוכנים." if ok else "כלי הבנייה עדיין לא הותקנו. לחץ על ׳התקנת כלי בניית APK׳.")
    def jdk_path(self):
        if not TOOLCHAIN.exists(): return None
        for p in TOOLCHAIN.glob("jdk-*"):
            if (p / "bin" / "java.exe").exists(): return p
        return None
    def download(self, url, dest, label):
        dest = Path(dest); dest.parent.mkdir(parents=True, exist_ok=True)
        self.write("מוריד " + label + "...")
        req = urllib.request.Request(url, headers={"User-Agent": "APK-AI-Studio"})
        with urllib.request.urlopen(req, timeout=90) as response, open(dest, "wb") as f:
            total = int(response.headers.get("Content-Length", "0")); done = 0
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk: break
                f.write(chunk); done += len(chunk)
                if total: self.set_status(f"{label}: {done*100//total}%")
        self.write(label + " הורד.")
    def install_toolchain(self):
        threading.Thread(target=self._install_toolchain, daemon=True).start()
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
                sdk = TOOLCHAIN / "android-sdk"; target = sdk / "cmdline-tools" / "latest"
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists(): shutil.rmtree(target)
                shutil.move(str(src), str(target))
                gzip = td / "gradle.zip"; self.download(GRADLE_URL, gzip, "Gradle 8.9")
                safe_extract(gzip, TOOLCHAIN)
            java = self.jdk_path()
            sdkmanager = TOOLCHAIN / "android-sdk" / "cmdline-tools" / "latest" / "bin" / "sdkmanager.bat"
            env = os.environ.copy(); env["JAVA_HOME"] = str(java); env["ANDROID_HOME"] = str(TOOLCHAIN / "android-sdk"); env["ANDROID_SDK_ROOT"] = env["ANDROID_HOME"]
            env["PATH"] = str(java / "bin") + os.pathsep + env["PATH"]
            self.write("מקבל רישיונות Android ומתקין Platform 35, Build Tools ו-Platform Tools...")
            p = subprocess.run([str(sdkmanager), "--sdk_root=" + env["ANDROID_HOME"], "--licenses"], input=("y\n" * 40), text=True, capture_output=True, env=env, timeout=900)
            self.write((p.stdout + "\n" + p.stderr)[-5000:])
            packages = ["platform-tools", "platforms;android-35", "build-tools;35.0.0"]
            p = subprocess.run([str(sdkmanager), "--sdk_root=" + env["ANDROID_HOME"]] + packages, input=("y\n" * 40), text=True, capture_output=True, env=env, timeout=1800)
            self.write((p.stdout + "\n" + p.stderr)[-7000:])
            if p.returncode != 0: raise RuntimeError("התקנת Android SDK נכשלה. בדוק את הודעות ההתקנה.")
            self.write("התקנת כלי הבנייה הסתיימה בהצלחה.")
            self.set_status("כלי הבנייה מותקנים ומוכנים.")
        except Exception as e:
            self.write("שגיאה בהתקנת כלי הבנייה: " + str(e))
            self.set_status("ההתקנה לא הושלמה. אפשר לנסות שוב.")
    def generate(self):
        key = self.key.get().strip(); prompt = self.prompt.get("1.0", "end").strip()
        if not key or not prompt:
            messagebox.showwarning(APP_NAME, "יש להזין מפתח API ותיאור אפליקציה."); return
        threading.Thread(target=self._generate, args=(key, prompt), daemon=True).start()
    def _generate(self, key, prompt):
        try:
            self.write("פונה ל-OpenAI ומייצר את קובצי האפליקציה...")
            payload = {"model":"gpt-4.1-mini", "instructions":SYSTEM, "input":prompt, "text":{"format":{"type":"json_object"}}}
            req = urllib.request.Request("https://api.openai.com/v1/responses", data=json.dumps(payload).encode(), headers={"Authorization":"Bearer " + key, "Content-Type":"application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=240) as res: data = json.loads(res.read().decode("utf-8"))
            out = data.get("output_text") or ""
            if not out:
                out = "".join(c.get("text","") for item in data.get("output",[]) for c in item.get("content",[]) if c.get("type") == "output_text")
            files = json.loads(out).get("files", {})
            if not files: raise ValueError("לא התקבלו קובצי פרויקט.")
            base = Path(self.folder.get()); base.mkdir(parents=True, exist_ok=True)
            dest = base / ("AndroidApp_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
            for name, content in files.items():
                rel = Path(name)
                if rel.is_absolute() or ".." in rel.parts: continue
                full = dest / rel; full.parent.mkdir(parents=True, exist_ok=True); full.write_text(content, encoding="utf-8")
            self.project = dest
            self.write("הפרויקט נוצר: " + str(dest))
            self.write("כעת ניתן ללחוץ על ׳בניית APK׳. אם חסר קובץ בפרויקט, ניתן לבקש מה-AI ליצור אותו מחדש.")
        except HTTPError as e: self.write("שגיאת API: " + str(e.code) + " " + e.read().decode("utf-8","replace")[:1500])
        except Exception as e: self.write("שגיאה ביצירת הפרויקט: " + str(e))
    def build(self):
        folder = self.project or filedialog.askdirectory(title="בחר תיקיית פרויקט Android")
        if not folder: return
        self.project = Path(folder)
        threading.Thread(target=self._build, daemon=True).start()
    def _build(self):
        try:
            java = self.jdk_path()
            gradle = TOOLCHAIN / "gradle-8.9" / "bin" / "gradle.bat"
            sdk = TOOLCHAIN / "android-sdk"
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
