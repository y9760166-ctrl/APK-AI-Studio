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
        self.root = root
        root.title(APP_NAME + " | סביבת פיתוח")
        root.geometry("1000x820")
        root.minsize(820, 700)
        root.configure(bg="#0b1220")
        try:
            icon_path = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "apk_ai_studio.ico"
            root.iconbitmap(str(icon_path))
        except Exception:
            pass

        # עיצוב כהה, אחיד ותומך עברית/RTL
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(".", font=("Arial", 10))
        style.configure("TFrame", background="#0b1220")
        style.configure("Card.TFrame", background="#131f33")
        style.configure("TLabel", background="#0b1220", foreground="#e7eefb")
        style.configure("Card.TLabel", background="#131f33", foreground="#e7eefb")
        style.configure("Muted.TLabel", background="#0b1220", foreground="#9aacc6")
        style.configure("CardMuted.TLabel", background="#131f33", foreground="#9aacc6")
        style.configure("Title.TLabel", background="#0b1220", foreground="#ffffff", font=("Arial", 25, "bold"))
        style.configure("Section.TLabel", background="#131f33", foreground="#ffffff", font=("Arial", 12, "bold"))
        style.configure("Accent.TButton", background="#16a6a1", foreground="#061521", font=("Arial", 10, "bold"), padding=(15, 10), borderwidth=0)
        style.map("Accent.TButton", background=[("active", "#35c5bd"), ("disabled", "#38545e")])
        style.configure("Secondary.TButton", background="#22334c", foreground="#e7eefb", padding=(13, 9), borderwidth=0)
        style.map("Secondary.TButton", background=[("active", "#304967")])
        style.configure("TEntry", fieldbackground="#0d1829", foreground="#ffffff", insertcolor="#ffffff", padding=9)
        style.configure("Horizontal.TProgressbar", troughcolor="#26364d", background="#16a6a1")

        outer = tk.Frame(root, bg="#0b1220")
        outer.pack(fill="both", expand=True, padx=24, pady=20)

        header = tk.Frame(outer, bg="#0b1220")
        header.pack(fill="x", pady=(0, 18))
        title_area = tk.Frame(header, bg="#0b1220")
        title_area.pack(side="right", fill="x", expand=True)
        tk.Label(title_area, text="APK AI Studio", bg="#0b1220", fg="#ffffff",
                 font=("Arial", 27, "bold"), anchor="e").pack(anchor="e")
        tk.Label(title_area, text="הופכים רעיון לאפליקציית Android — בעזרת בינה מלאכותית",
                 bg="#0b1220", fg="#9aacc6", font=("Arial", 11), anchor="e").pack(anchor="e", pady=(4, 0))
        # סמל המותג: רובוט Android, מסגרת אפליקציה וניצוץ AI
        logo = tk.Canvas(header, width=78, height=78, bg="#0b1220", highlightthickness=0)
        logo.pack(side="left", anchor="n", padx=(0, 12))
        logo.create_oval(3, 3, 75, 75, fill="#123b46", outline="#16a6a1", width=2)
        logo.create_rounded_rectangle = None
        logo.create_rectangle(21, 25, 57, 58, fill="#0d1829", outline="#42d9cf", width=2)
        logo.create_arc(25, 13, 53, 41, start=0, extent=180, style="arc", outline="#9be85b", width=4)
        logo.create_line(29, 15, 24, 8, fill="#9be85b", width=2)
        logo.create_line(49, 15, 54, 8, fill="#9be85b", width=2)
        logo.create_oval(31, 24, 35, 28, fill="#9be85b", outline="")
        logo.create_oval(43, 24, 47, 28, fill="#9be85b", outline="")
        logo.create_line(29, 36, 29, 49, fill="#42d9cf", width=3)
        logo.create_line(49, 36, 49, 49, fill="#42d9cf", width=3)
        logo.create_line(29, 49, 49, 49, fill="#42d9cf", width=3)
        logo.create_line(39, 34, 39, 45, fill="#ffffff", width=2)
        logo.create_line(34, 39, 44, 39, fill="#ffffff", width=2)
        logo.create_line(61, 13, 61, 22, fill="#facc15", width=2)
        logo.create_line(57, 17, 66, 17, fill="#facc15", width=2)

        # שלבי העבודה
        steps = tk.Frame(outer, bg="#10243a", padx=14, pady=11)
        steps.pack(fill="x", pady=(0, 14))
        tk.Label(steps, text="①  הגדרת מפתח", bg="#10243a", fg="#70d9d0", font=("Arial", 10, "bold")).pack(side="right", padx=12)
        tk.Label(steps, text="②  תיאור האפליקציה", bg="#10243a", fg="#d9e5f5", font=("Arial", 10, "bold")).pack(side="right", padx=12)
        tk.Label(steps, text="③  יצירת פרויקט", bg="#10243a", fg="#d9e5f5", font=("Arial", 10, "bold")).pack(side="right", padx=12)
        tk.Label(steps, text="④  בניית APK", bg="#10243a", fg="#d9e5f5", font=("Arial", 10, "bold")).pack(side="right", padx=12)

        # כרטיס מפתח
        key_card = tk.Frame(outer, bg="#131f33", padx=18, pady=15)
        key_card.pack(fill="x", pady=(0, 12))
        tk.Label(key_card, text="מפתח OpenAI", bg="#131f33", fg="#ffffff",
                 font=("Arial", 12, "bold"), anchor="e").pack(anchor="e")
        tk.Label(key_card, text="המפתח נשאר במחשב שלך ומשמש לשליחת בקשת יצירת האפליקציה.",
                 bg="#131f33", fg="#9aacc6", font=("Arial", 9), anchor="e").pack(anchor="e", pady=(3, 9))
        self.key = tk.StringVar()
        self.key_entry = tk.Entry(key_card, textvariable=self.key, show="•", justify="right",
                                  bg="#0d1829", fg="#ffffff", insertbackground="#ffffff",
                                  relief="flat", font=("Arial", 11), highlightthickness=1,
                                  highlightbackground="#30445f", highlightcolor="#16a6a1")
        self.key_entry.pack(fill="x", ipady=9)

        # כרטיס תיאור
        prompt_card = tk.Frame(outer, bg="#131f33", padx=18, pady=15)
        prompt_card.pack(fill="x", pady=(0, 12))
        tk.Label(prompt_card, text="מה תרצה שהאפליקציה תעשה?", bg="#131f33", fg="#ffffff",
                 font=("Arial", 12, "bold"), anchor="e").pack(anchor="e")
        tk.Label(prompt_card, text="כתוב בעברית חופשית. אפשר לפרט מסכים, כפתורים, צבעים והתנהגות.",
                 bg="#131f33", fg="#9aacc6", font=("Arial", 9), anchor="e").pack(anchor="e", pady=(3, 9))
        self.prompt = tk.Text(prompt_card, height=7, wrap="word", font=("Arial", 11),
                              bg="#0d1829", fg="#f2f6ff", insertbackground="#ffffff",
                              relief="flat", padx=12, pady=10, highlightthickness=1,
                              highlightbackground="#30445f", highlightcolor="#16a6a1")
        self.prompt.tag_configure("rtl", justify="right")
        self.prompt.pack(fill="x")
        self.prompt.insert("1.0", "בנה אפליקציה פשוטה לניהול משימות עם הוספה, סימון כהושלם ומחיקה.")
        self.prompt.tag_add("rtl", "1.0", "end")

        # תיקיית פרויקטים
        path_card = tk.Frame(outer, bg="#131f33", padx=18, pady=13)
        path_card.pack(fill="x", pady=(0, 12))
        tk.Label(path_card, text="מיקום שמירת הפרויקטים", bg="#131f33", fg="#ffffff",
                 font=("Arial", 11, "bold"), anchor="e").pack(anchor="e")
        path_row = tk.Frame(path_card, bg="#131f33")
        path_row.pack(fill="x", pady=(7, 0))
        self.folder = tk.StringVar(value=str(Path.home() / "APK_AI_Projects"))
        self.folder_entry = tk.Entry(path_row, textvariable=self.folder, justify="right",
                                     bg="#0d1829", fg="#ffffff", insertbackground="#ffffff",
                                     relief="flat", font=("Arial", 10), highlightthickness=1,
                                     highlightbackground="#30445f", highlightcolor="#16a6a1")
        self.folder_entry.pack(side="right", fill="x", expand=True, ipady=8, padx=(0, 9))
        ttk.Button(path_row, text="עיון בתיקיות", style="Secondary.TButton", command=self.choose).pack(side="left")

        # פעולות
        actions = tk.Frame(outer, bg="#0b1220")
        actions.pack(fill="x", pady=(2, 12))
        ttk.Button(actions, text="✦  יצירת פרויקט בעזרת AI", style="Accent.TButton",
                   command=self.generate).pack(side="right")
        ttk.Button(actions, text="⚙  התקנת כלי בניית APK", style="Secondary.TButton",
                   command=self.install_toolchain).pack(side="left")
        ttk.Button(actions, text="בנה APK  ▶", style="Secondary.TButton",
                   command=self.build).pack(side="left", padx=(8, 0))

        # מצב מערכת
        status_card = tk.Frame(outer, bg="#10243a", padx=14, pady=10)
        status_card.pack(fill="x", pady=(0, 10))
        tk.Label(status_card, text="סטטוס מערכת", bg="#10243a", fg="#70d9d0",
                 font=("Arial", 9, "bold")).pack(side="right", padx=(0, 10))
        self.status = tk.StringVar(value="בודק רכיבי בנייה...")
        tk.Label(status_card, textvariable=self.status, bg="#10243a", fg="#e7eefb",
                 font=("Arial", 10), anchor="e").pack(side="right", fill="x", expand=True)

        # יומן פעילות
        log_header = tk.Frame(outer, bg="#0b1220")
        log_header.pack(fill="x", pady=(2, 6))
        tk.Label(log_header, text="יומן פעילות", bg="#0b1220", fg="#ffffff",
                 font=("Arial", 11, "bold")).pack(side="right")
        tk.Label(log_header, text="הודעות והתקדמות", bg="#0b1220", fg="#7186a3",
                 font=("Arial", 9)).pack(side="left")
        log_frame = tk.Frame(outer, bg="#131f33", padx=8, pady=8)
        log_frame.pack(fill="both", expand=True)
        self.log = tk.Text(log_frame, wrap="word", state="disabled", height=9,
                           bg="#0a1525", fg="#cbd8ea", insertbackground="#ffffff",
                           relief="flat", padx=10, pady=8, font=("Consolas", 9))
        self.log.tag_configure("rtl", justify="right", lmargin1=8, lmargin2=8)
        self.log.pack(fill="both", expand=True)
        self.project = None
        self.root.after(200, self.check_toolchain)
        self.write("ברוך הבא ל־APK AI Studio. בפעם הראשונה יש להתקין את כלי הבנייה.")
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
