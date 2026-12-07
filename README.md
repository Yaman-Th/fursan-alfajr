# فرسان الفجر (Fursan Al-Fajr)

نظام بسيط لمسابقة المواظبة على صلاة الفجر في المسجد، مبني بـ Streamlit (بنفس أسلوب مشروع metabase_data).

## المزايا
- لوحة مدير (محميّة بكلمة مرور) لإدارة: **المواقع، المجموعات، الطلاب، المعلّمين**.
- توليد **رابط خاص لكل مجموعة** للمعلّم: يفتح صفحة المجموعة فقط لتسجيل حضور الطلاب (✅ حاضر) بدون حسابات.
- حفظ الحضور يومياً (سجل واحد لكل طالب/يوم) مع إمكانية تعديل الأيام السابقة ضمن فترة المسابقة.
- إحصائيات ولوحة صدارة (الترتيب حسب عدد أيام الحضور) مع فلترة حسب: **الموقع / المجموعة / الكل** وفترة زمنية متغيرة.
- تصدير لوحة الصدارة: **CSV / JPEG / HTML**.

## التشغيل محلياً
1. ثبّت المتطلبات:
   ```bash
   pip install -r requirements.txt
   ```
2. (اختياري) أنشئ ملف الأسرار:
   - انسخ `.streamlit/secrets.toml.example` إلى `.streamlit/secrets.toml`
   - عيّن `ADMIN_PASSWORD`.
3. شغّل التطبيق:
   ```bash
   streamlit run streamlit_app.py
   ```

> بدون إعداد Google Sheets سيعمل التطبيق بالتخزين المحلي داخل `data_cache/db/` (مناسب للتطوير).

## الربط مع Google Sheets (قاعدة بيانات مشتركة)
1. أنشئ Google Sheet فارغاً وشاركَه مع حساب الخدمة (Service Account) بصلاحية Editor.
2. ضع `DB_SHEET_ID` في secrets.
3. أضف بيانات اعتماد الخدمة في secrets (`GOOGLE_SHEETS_CREDENTIALS` أو قسم `gcp_service_account`) كما في ملف المثال.
4. سيقوم التطبيق تلقائياً بإنشاء تبويبات البيانات (`fa_locations`, `fa_groups`, `fa_students`, `fa_teachers`, `fa_attendance`, `fa_settings`).

## رابط المعلّم
من لوحة المدير > الإدارة > المجموعات ستجد رابطاً مثل:
```
https://YOUR-APP/?mode=teacher&group=1&key=TOKEN
```
أرسل الرابط للمعلّم. الرابط يمنح الوصول **لمجموعة واحدة فقط** (حماية بسيطة برمز ثابت). يمكن إعادة توليد الرمز لإلغاء الرابط القديم.

## هيكل الملفات
- `streamlit_app.py` نقطة الدخول والتوجيه (مدير/معلّم).
- `db.py` عمليات البيانات (مواقع/مجموعات/طلاب/معلّمون/حضور/إعدادات).
- `storage.py` تخزين على Google Sheets + كاش محلي.
- `stats.py` حساب الإحصائيات ولوحة الصدارة.
- `ui_admin.py` لوحة المدير.
- `ui_teacher.py` صفحة المعلّم (تسجيل الحضور).
- `design_export.py` تصدير JPEG/HTML.
- `config.py` الإعدادات.

## النشر على Streamlit Cloud
المستودع: `https://github.com/Yaman-Th/fursan-alfajr`

1. افتح https://share.streamlit.io واربط المستودع `Yaman-Th/fursan-alfajr`، الفرع `main`، وملف الدخول `streamlit_app.py`.
2. في إعدادات التطبيق → Secrets، الصق القيم التالية (بدون مشاركتها):
   ```toml
   ADMIN_PASSWORD = "كلمة-مرور-المدير"
   DB_SHEET_ID = "معرف-ملف-الجوجل-شيت"

   [gcp_service_account]
   type = "service_account"
   project_id = "..."
   private_key_id = "..."
   private_key = "-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n"
   client_email = "...@...iam.gserviceaccount.com"
   client_id = "..."
   token_uri = "https://oauth2.googleapis.com/token"
   ```
3. تأكد أن حساب الخدمة (`client_email`) مشارك كـ Editor على ملف Google Sheet.
4. بعد النشر، افتح لوحة المدير واضبط **رابط التطبيق الأساسي** حتى تُولَّد روابط المعلّمين بالدومين العام.

## ملاحظة
هذا نظام بفلترة بسيطة (كلمة مرور للمدير + رمز رابط للمجموعة) وليس نظام حسابات وصلاحيات كامل.
