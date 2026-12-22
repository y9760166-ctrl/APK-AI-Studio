import json, os, re, subprocess, threading, tkinter as tk, urllib.request, zipfile, shutil, tempfile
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
        root.title(APP_NAME); root.geometry("900x720"); root.minsize(740, 600)
        style = ttk.Style(); style.configure("TButton", padding=8); style.configure("TLabel", font=("Arial", 10))
        main = ttk.Frame(root, padding=14); main.pack(fill="both", expand=True)
        ttk.Label(main, text="APK AI Studio", font=("Arial", 23, "bold")).pack(anchor="e")
        ttk.Label(main, text="יוצרים אפליקציית Android בעזרת AI ומפיקים קובץ APK", font=("Arial", 11)).pack(anchor="e", pady=(0, 12))
        row = ttk.Frame(main); row.pack(fill="x")
        ttk.Label(row, text="מפתח OpenAI:").pack(side="right")
        self.key = tk.StringVar()
        ttk.Entry(row, textvariable=self.key, show="•", width=55).pack(side="right", padx=8, fill="x", expand=True)
        ttk.Label(main, text="תיאור האפליקציה הרצויה:").pack(anchor="e", pady=(14, 4))
        self.prompt = tk.Text(main, height=8, wrap="word", font=("Arial", 11)); self.prompt.pack(fill="x")
        self.prompt.insert("1.0", "בנה אפליקציה פשוטה לניהול משימות עם הוספה, סימון כהושלם ומחיקה.")
        self.folder = tk.StringVar(value=str(Path.home() / "APK_AI_Projects"))
        ttk.Label(main, text="תיקיית שמירת הפרויקטים:").pack(anchor="e", pady=(10, 2))
        ttk.Entry(main, textvariable=self.folder).pack(fill="x")
        buttons = ttk.Frame(main); buttons.pack(fill="x", pady=10)
        ttk.Button(buttons, text="יצירת פרויקט בעזרת AI", command=self.generate).pack(side="right")
        ttk.Button(buttons, text="בחירת תיקייה", command=self.choose).pack(side="right", padx=8)
        ttk.Button(buttons, text="התקנת כלי בניית APK", command=self.install_toolchain).pack(side="left")
        ttk.Button(buttons, text="בניית APK", command=self.build).pack(side="left", padx=8)
        self.status = tk.StringVar(value="בודק רכיבי בנייה...")
        ttk.Label(main, textvariable=self.status).pack(anchor="e")
        self.log = tk.Text(main, wrap="word", state="disabled", height=16); self.log.pack(fill="both", expand=True, pady=(8, 0))
        self.project = None
        self.root.after(200, self.check_toolchain)
        self.write("מוכן. בפעם הראשונה יש ללחוץ על ׳התקנת כלי בניית APK׳. ההורדות עשויות להיות גדולות.")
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
