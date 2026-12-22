import json, os, re, subprocess, threading, tkinter as tk
from tkinter import ttk, filedialog, messagebox
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

APP_NAME = "APK AI Studio"
SYSTEM = """You generate a minimal Android app project. Return ONLY valid JSON:
{"files":{"settings.gradle":"...","build.gradle":"...","app/build.gradle":"...","app/src/main/AndroidManifest.xml":"...","app/src/main/java/com/example/generated/MainActivity.java":"...","app/src/main/res/values/strings.xml":"..."}}
Use Android Gradle Plugin 8.7.3, compileSdk 35, minSdk 23, Java. No markdown fences. Keep code complete. App UI should be simple and functional. Package com.example.generated."""

class App:
    def __init__(self, root):
        self.root=root; root.title(APP_NAME); root.geometry("850x680"); root.minsize(700,560)
        style=ttk.Style(); style.configure("TButton", padding=7); style.configure("TLabel", font=("Arial",10))
        main=ttk.Frame(root,padding=14); main.pack(fill="both",expand=True)
        ttk.Label(main,text="APK AI Studio",font=("Arial",22,"bold")).pack(anchor="e")
        ttk.Label(main,text="מתארים את האפליקציה, יוצרים פרויקט Android ושומרים אותו במחשב",font=("Arial",11)).pack(anchor="e",pady=(0,12))
        row=ttk.Frame(main); row.pack(fill="x")
        ttk.Label(row,text="מפתח OpenAI:").pack(side="right")
        self.key=tk.StringVar(); ttk.Entry(row,textvariable=self.key,show="•",width=55).pack(side="right",padx=8,fill="x",expand=True)
        ttk.Label(main,text="מה האפליקציה צריכה לעשות?").pack(anchor="e",pady=(14,4))
        self.prompt=tk.Text(main,height=9,wrap="word",font=("Arial",11)); self.prompt.pack(fill="x")
        self.prompt.insert("1.0","בנה אפליקציה פשוטה לניהול משימות עם הוספה, סימון כהושלם ומחיקה.")
        buttons=ttk.Frame(main); buttons.pack(fill="x",pady=10)
        ttk.Button(buttons,text="יצירת פרויקט",command=self.generate).pack(side="right")
        ttk.Button(buttons,text="בחירת תיקייה",command=self.choose).pack(side="right",padx=8)
        ttk.Button(buttons,text="בניית APK",command=self.build).pack(side="left")
        self.folder=tk.StringVar(value=os.path.join(os.path.expanduser("~"),"APK_AI_Projects"))
        ttk.Label(main,text="תיקיית שמירה:").pack(anchor="e")
        ttk.Entry(main,textvariable=self.folder).pack(fill="x",pady=4)
        self.log=tk.Text(main,wrap="word",state="disabled",height=13); self.log.pack(fill="both",expand=True,pady=(8,0))
        self.project=None
        self.write("מוכן. הזן מפתח API ותיאור אפליקציה. המפתח נשאר במחשב ואינו נשמר בקובץ הפרויקט.")
    def write(self,s):
        self.log.configure(state="normal"); self.log.insert("end",s+"\n"); self.log.see("end"); self.log.configure(state="disabled")
    def choose(self):
        p=filedialog.askdirectory()
        if p: self.folder.set(p)
    def generate(self):
        key=self.key.get().strip(); prompt=self.prompt.get("1.0","end").strip()
        if not key or not prompt: messagebox.showwarning(APP_NAME,"יש להזין מפתח API ותיאור."); return
        threading.Thread(target=self._generate,args=(key,prompt),daemon=True).start()
    def _generate(self,key,prompt):
        self.write("פונה ל-OpenAI ומייצר קובצי פרויקט...")
        payload={"model":"gpt-4.1-mini","instructions":SYSTEM,"input":prompt,"text":{"format":{"type":"json_object"}}}
        req=Request("https://api.openai.com/v1/responses",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"},method="POST")
        try:
            with urlopen(req,timeout=180) as res: data=json.loads(res.read().decode("utf-8"))
            out=data.get("output_text")
            if not out:
                chunks=[]
                for item in data.get("output",[]):
                    for c in item.get("content",[]):
                        if c.get("type")=="output_text": chunks.append(c.get("text",""))
                out="".join(chunks)
            obj=json.loads(out); files=obj.get("files",{})
            if not files: raise ValueError("לא התקבלו קבצים מהמודל.")
            base=self.folder.get(); os.makedirs(base,exist_ok=True)
            name="AndroidApp_"+__import__("datetime").datetime.now().strftime("%Y%m%d_%H%M%S")
            dest=os.path.join(base,name)
            for path,content in files.items():
                clean=os.path.normpath(path)
                if clean.startswith("..") or os.path.isabs(clean): continue
                full=os.path.join(dest,clean); os.makedirs(os.path.dirname(full),exist_ok=True)
                with open(full,"w",encoding="utf-8") as f: f.write(content)
            self.project=dest
            self.write("הפרויקט נוצר בהצלחה: "+dest)
            self.write("הערה: יצירת קוד אינה מבטיחה שהפרויקט ייבנה ללא התאמות.")
        except HTTPError as e:
            self.write("שגיאת API: "+str(e.code)+" "+e.read().decode("utf-8","replace")[:1200])
        except Exception as e: self.write("שגיאה: "+str(e))
    def build(self):
        folder=self.project or filedialog.askdirectory(title="בחר תיקיית פרויקט Android")
        if not folder: return
        self.project=folder
        def run():
            gradle=os.path.join(folder,"gradlew.bat")
            cmd=[gradle,"assembleDebug"] if os.path.isfile(gradle) else ["gradle","assembleDebug"]
            self.write("מתחיל בניית APK. נדרשים JDK, Android SDK ו-Gradle מותקנים ומוגדרים.")
            try:
                p=subprocess.run(cmd,cwd=folder,capture_output=True,text=True,timeout=1800)
                self.write((p.stdout+"\n"+p.stderr)[-9000:])
                apk=os.path.join(folder,"app","build","outputs","apk","debug","app-debug.apk")
                if p.returncode==0 and os.path.isfile(apk): self.write("נבנה APK בהצלחה: "+apk)
                else: self.write("הבנייה נכשלה. בדוק את הודעות Gradle למעלה.")
            except Exception as e: self.write("לא ניתן להפעיל Gradle: "+str(e))
        threading.Thread(target=run,daemon=True).start()

if __name__=="__main__":
    root=tk.Tk(); App(root); root.mainloop()
