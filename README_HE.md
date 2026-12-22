# APK AI Studio

כלי שולחני ל-Windows ליצירת שלד פרויקט Android בעזרת OpenAI.

## מצב נוכחי

זוהי גרסת אב-טיפוס. היא יוצרת קובצי מקור לפרויקט Android מתוך תיאור בעברית ושומרת אותם בתיקייה לבחירת המשתמש. בניית APK מחייבת JDK, Android SDK ו-Gradle תקינים במחשב; רכיבים אלה אינם כלולים עדיין בתוכנה.

## דרישות

- Windows 10/11
- Python 3.11 ומעלה להרצה מתוך קוד המקור
- מפתח API של OpenAI, שמזינים בתוך התוכנה בלבד
- לבניית APK: JDK, Android SDK ו-Gradle

## הרצה מקוד מקור

```powershell
py -m pip install -r requirements.txt
py apk_ai_studio.py
```

## בניית EXE

הריצו `BUILD_EXE.bat` במחשב Windows שבו מותקן Python.

**חשוב:** ה-EXE שנבנה כך אינו כולל Android SDK או JDK, ולכן אינו EXE עצמאי מלא לבניית APK.