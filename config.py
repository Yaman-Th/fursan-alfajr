# إعدادات تطبيق فرسان الفجر

APP_TITLE = "فرسان الفجر"
APP_ICON = "🌅"

# ملف اعتماد Google Service Account (للتشغيل المحلي)
GOOGLE_SHEETS_CREDENTIALS_FILE = "service_account.json"

# معرف Google Sheet المستخدم كقاعدة بيانات (اتركه فارغاً للتشغيل المحلي فقط)
# يمكن ضبطه أيضاً عبر st.secrets["DB_SHEET_ID"]
DB_SHEET_ID = ""

# بادئة تبويبات قاعدة البيانات داخل ملف Google Sheet
DB_TAB_PREFIX = "fa_"

# مجلد التخزين المحلي (كاش/نسخة احتياطية)
TEMP_DATA_DIR = "data_cache"

# الإعدادات الافتراضية للمسابقة
DEFAULT_COMPETITION_START = "2026-01-01"
DEFAULT_COMPETITION_END = "2026-12-31"

# اسم مفتاح كلمة مرور المدير في secrets
ADMIN_PASSWORD_SECRET = "ADMIN_PASSWORD"
# كلمة مرور افتراضية للتطوير المحلي فقط (غيّرها في secrets)
DEFAULT_ADMIN_PASSWORD = "admin123"
