import json, os, re, sys, subprocess, threading, tkinter as tk, urllib.request, zipfile, shutil, tempfile
from pathlib import Path
from tkinter import ttk, filedialog, messagebox
from urllib.error import HTTPError, URLError
from datetime import datetime
from PIL import Image, ImageTk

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
    DESIGN_W, DESIGN_H = 1536, 1024
    def __init__(self, root):
        self.root=root
        root.overrideredirect(True)
        root.geometry("1280x850")
        root.minsize(900,620)
        self.project=None
        self.key=tk.StringVar()
        self.folder=tk.StringVar(value=str(Path.home()/"APK_AI_Projects"))
        self.status=tk.StringVar(value="מוכן להתחלה! בואו ליצור את האפליקציה הראשונה שלך...")
        self.bg_original=Image.open(self.asset_path("main_screen.png")).convert("RGB")
        self.DESIGN_W,self.DESIGN_H=self.bg_original.size
        # Keep the source artwork at its exact pixel dimensions. The viewport scrolls;
        # the artwork is never stretched, cropped, or resampled.
        self.bg_photo=ImageTk.PhotoImage(self.bg_original)
        self.viewport=tk.Frame(root,bg="#06152c")
        self.viewport.pack(fill="both",expand=True)
        self.canvas=tk.Canvas(self.viewport,bg="#06152c",highlightthickness=0,bd=0)
        self.vbar=ttk.Scrollbar(self.viewport,orient="vertical",command=self.canvas.yview)
        self.hbar=ttk.Scrollbar(self.viewport,orient="horizontal",command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=self.vbar.set,xscrollcommand=self.hbar.set)
        self.vbar.pack(side="right",fill="y")
        self.hbar.pack(side="bottom",fill="x")
        self.canvas.pack(side="left",fill="both",expand=True)
        self.surface=tk.Frame(self.canvas,width=self.DESIGN_W,height=self.DESIGN_H,bg="#06152c")
        self.surface.pack_propagate(False)
        self.canvas_window=self.canvas.create_window((0,0),window=self.surface,anchor="nw",
                                                      width=self.DESIGN_W,height=self.DESIGN_H)
        self.bg_label=tk.Label(self.surface,image=self.bg_photo,bd=0,highlightthickness=0)
        self.bg_label.place(x=0,y=0,width=self.DESIGN_W,height=self.DESIGN_H)
        self.canvas.configure(scrollregion=(0,0,self.DESIGN_W,self.DESIGN_H))
        self.surface.bind("<Configure>",lambda e:self.canvas.configure(scrollregion=(0,0,self.DESIGN_W,self.DESIGN_H)))
        # Wheel scrolling works even when the pointer is over an entry or button.
        self.root.bind_all("<MouseWheel>",self._wheel_scroll)
        self.root.bind_all("<Shift-MouseWheel>",self._wheel_horizontal)
        self.root.bind_all("<Button-4>",lambda e:self.canvas.yview_scroll(-3,"units"))
        self.root.bind_all("<Button-5>",lambda e:self.canvas.yview_scroll(3,"units"))
        # Drag the faux title bar in the supplied image to move the frameless window.
        self._drag_data=(0,0)
        self.bg_label.bind("<ButtonPress-1>",self._drag_start)
        self.bg_label.bind("<B1-Motion>",self._drag_move)
        # Controls positioned in exact source-image pixel coordinates.
        self._overlay_button(1312,5,68,44,"—",self._minimize,"#071a35")
        self._overlay_button(1400,5,68,44,"□",self._toggle_maximize,"#071a35")
        self._overlay_button(1478,5,50,44,"×",root.destroy,"#071a35")
        self.prompt=tk.Text(self.surface,wrap="word",font=("Arial",13),bg="#061a35",fg="#f2f7ff",
                            insertbackground="white",relief="flat",bd=0,padx=12,pady=8)
        self.prompt.insert("1.0","בנה אפליקציה פשוטה לניהול משימות עם הוספה, סימון כהושלם ומחיקה.")
        self.prompt.tag_configure("rtl",justify="right"); self.prompt.tag_add("rtl","1.0","end")
        self.prompt.place(x=289,y=440,width=1204,height=130)
        self._overlay_button(289,601,202,77,"🗑  נקה",lambda:self.prompt.delete("1.0","end"),"#7735d8")
        self._overlay_button(512,601,226,77,"▣  דוגמה",self._set_example,"#0878e8")
        self._overlay_button(758,596,734,87,"✨  צור אפליקציה עם AI   ▶",self.generate,"#21b52e",font=("Arial",18,"bold"))
        self._overlay_button(21,449,230,68,"🤖  התקנת כלי בנייה",self.install_toolchain,"#081d3b",fg="#c78cff")
        self._overlay_button(21,558,230,68,"⚙  הגדרות",self.open_settings,"#081d3b",fg="#ffd02e")
        self._overlay_button(21,662,230,68,"ⓘ  עזרה",self.show_help,"#081d3b",fg="#43d86b")
        self._overlay_button(21,753,230,68,"↪  יציאה",root.destroy,"#081d3b",fg="#ff5968")
        self._overlay_button(1221,855,265,56,"בנה APK",self.build,"#0878e8",font=("Arial",11,"bold"))
        self.status_label=tk.Label(self.surface,textvariable=self.status,bg="#041329",fg="#43df43",
                                   font=("Arial",11,"bold"),anchor="e",bd=0)
        self.status_label.place(x=70,y=968,width=1000,height=45)
        self.log_window=None
        self.log=tk.Text(self.root,wrap="word",state="disabled",height=10,bg="#061a35",fg="#d9e9ff")
        self.root.after(200,self.check_toolchain)
        self.write("ברוך הבא ל־APK AI Studio. תמונת המקור מוצגת בפיקסלים המקוריים; אפשר לגלול בעזרת גלגלת העכבר או פסי הגלילה.")

    def asset_path(self,name):
        base=Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parent))
        return base/name

    def _overlay_button(self,x,y,w,h,text,command,bg,fg="white",font=("Arial",12,"bold")):
        b=tk.Button(self.surface,text=text,command=command,bg=bg,fg=fg,activebackground=bg,
                    activeforeground="white",relief="flat",bd=0,font=font,cursor="hand2")
        b.place(x=x,y=y,width=w,height=h)
        return b

    def _wheel_scroll(self,event):
        if getattr(event,"delta",0):
            self.canvas.yview_scroll(int(-event.delta/120) if abs(event.delta)>=120 else (-1 if event.delta>0 else 1),"units")
        return "break"
    def _wheel_horizontal(self,event):
        if getattr(event,"delta",0): self.canvas.xview_scroll(int(-event.delta/120),"units")
        return "break"
    def _drag_start(self,event):
        self._drag_data=(event.x_root-self.root.winfo_x(),event.y_root-self.root.winfo_y())
    def _drag_move(self,event):
        self.root.geometry(f"+{event.x_root-self._drag_data[0]}+{event.y_root-self._drag_data[1]}")
    def _minimize(self):
        self.root.overrideredirect(False); self.root.iconify()
        self.root.after(300,lambda:self.root.overrideredirect(True))
    def _toggle_maximize(self):
        if getattr(self,"_maximized",False):
            self.root.geometry("1280x850"); self._maximized=False
        else:
            self.root.state("zoomed"); self._maximized=True
    def _set_example(self):
        self.prompt.delete("1.0","end")
        self.prompt.insert("1.0","בנה אפליקציה לניהול משימות בעברית: הוספה, עריכה, מחיקה, סימון כהושלם וחיפוש.")
        self.prompt.tag_add("rtl","1.0","end")
    def open_settings(self):
        win=tk.Toplevel(self.root); win.title("הגדרות"); win.geometry("620x300"); win.configure(bg="#0b2344")
        win.transient(self.root)
        tk.Label(win,text="מפתח OpenAI",bg="#0b2344",fg="white",font=("Arial",13,"bold")).pack(anchor="e",padx=20,pady=(20,5))
        ent=tk.Entry(win,textvariable=self.key,show="•",justify="right",bg="#061a35",fg="white",insertbackground="white",relief="flat")
        ent.pack(fill="x",padx=20,ipady=9)
        tk.Label(win,text="תיקיית שמירת הפרויקטים",bg="#0b2344",fg="white",font=("Arial",12,"bold")).pack(anchor="e",padx=20,pady=(18,5))
        row=tk.Frame(win,bg="#0b2344"); row.pack(fill="x",padx=20)
        tk.Entry(row,textvariable=self.folder,justify="right").pack(side="right",fill="x",expand=True,ipady=7)
        tk.Button(row,text="עיון",command=self.choose).pack(side="left",padx=8)
        tk.Button(win,text="סגור",command=win.destroy,bg="#0878e8",fg="white",relief="flat").pack(pady=20)
    def show_help(self):
        messagebox.showinfo("עזרה","1. פתח הגדרות והזן מפתח OpenAI.\n2. תאר את האפליקציה בתיבה.\n3. צור אפליקציה עם AI.\n4. התקן כלי בנייה פעם אחת ובנה APK.")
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
