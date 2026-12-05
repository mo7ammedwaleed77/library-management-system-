# دليل الشغل للتيم (ملف داخلي)

مشروع كورس بايثون: نظام إدارة مكتبة (Python + Tkinter + SQLite).

## التشغيل

```
python main.py
```

- لو `library.db` مش موجود، البرنامج بيبنيه لوحده بالداتا التجريبية.
- لإعادة بناء الداتا من الصفر: `python -m database.seed_data` (بيمسح القديم).
- لتشغيل الاختبارات التلقائية: `python -m unittest discover -s tests -v`

## حسابات الاختبار

| الدور | Username | Password |
|---|---|---|
| Admin | `admin` | `admin123` |
| Librarian | `librarian` | `lib123` |

الـ Admin بيشوف كل حاجة (التقارير وإدارة المستخدمين وحذف الكتب والأعضاء). الـ Librarian مش بيشوف التقارير ولا المستخدمين ومفيش عنده زرار Delete.

## مين مسؤول عن إيه

| الملفات | المسؤول |
|---|---|
| `database/` كلها، `gui/theme.py`, `gui/widgets.py`, `gui/dialogs.py`، الـ ERD | الشخص 1 (محمد وليد سعيد توفيق) |
| `services/auth.py`, `services/validators.py`, `gui/login.py`, `gui/users_frame.py`, `main.py`, `gui/main_window.py` | الشخص 2 (رحيم الدين احمد السيسي) |
| `services/books.py`, `gui/books_frame.py` | الشخص 3 (سيف الدين ممدوح طلبه) |
| `services/members.py`, `services/loans.py`, `gui/members_frame.py`, `gui/loans_frame.py` | الشخص 4 (صلاح احمد محمد حسيني) |
| `services/reports.py`, `services/dashboard.py`, `services/export.py`, `gui/reports_frame.py`, `gui/dashboard_frame.py`, `tests/`, `docs/` | الشخص 5 (احمد مصطفي حسن عبدالله) |

**كل واحد لازم يفهم ويقدر يشرح كل سطر في ملفاته.** الدليل ده بيقولك تبدأ منين: [`STUDY_GUIDE_AR.md`](STUDY_GUIDE_AR.md).

## قواعد الشغل

1. قبل ما تبدأ كل يوم: `git pull`
2. بعد ما تخلص حاجة شغالة: `git add .` ثم `git commit -m "وصف قصير"` ثم `git push`
3. اشتغل في ملفاتك بس. لو محتاج تغير في ملف حد تاني، قوله الأول.
4. متغيروش أسماء الدوال الموجودة من غير ما تقولوا للكل (الشاشات معتمدة عليها).
5. ممنوع تكتب SQL بـ f-string. استخدم `?` دايماً.
6. بعد أي تعديل شغّل الاختبارات: `python -m unittest discover -s tests`
7. سجلوا استخدام الـ AI في `docs/AI_usage.md` أول بأول.
8. `library.db` في `.gitignore` علشان ما يعملش مشاكل دمج. **قبل التسليم** امسحوا السطر ده وحطوا الملف في التسليم.

## الشكل والتصميم (Design System)

الألوان والخطوط والأزرار في ملفين مشتركين، متعدلوش فيهم من غير ما تقولوا للتيم:

| الملف | فيه إيه |
|---|---|
| `gui/theme.py` | الألوان (كحلي + ذهبي + عاجي)، الخطوط، وستايل الأزرار والجداول وحقول الإدخال |
| `gui/widgets.py` | عناصر جاهزة: `Page` و`Section` و`DataTable` و`StatCard` و`Field` و`SearchCombobox` |
| `gui/dialogs.py` | نافذة النموذج (`FormDialog`) المستخدمة في الإضافة والتعديل |
| `gui/main_window.py` | القايمة الجانبية. شاشة جديدة = سطر واحد في `ROUTES` |

```python
from gui.widgets import Page, DataTable
from tkinter import ttk

class MyScreen(Page):                       # كل شاشة بتورّث من Page
    def __init__(self, parent, user):
        super().__init__(parent, "Title", "وصف صغير")
        self.table = DataTable(self.body, columns=[
            ("id", "ID", 55, "center"), ("name", "Name", 200, "w")])
        self.table.pack(fill="both", expand=True)
        self.table.load([(1, "Ahmed"), (2, "Sara")])
        ttk.Button(self.body, text="Save", style="Primary.TButton")
        # styles تانية: Secondary.TButton | Danger.TButton
```

- لو الشاشة فيها دالة `refresh()` القايمة بتستدعيها كل ما تفتحوا الشاشة، فالبيانات بتفضل محدّثة.
- متكتبوش ألوان بإيدكم (`"#ff0000"`). استخدموا `theme.DANGER` و`theme.GOLD`... إلخ.
