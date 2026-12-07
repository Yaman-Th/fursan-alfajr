import secrets
from datetime import datetime, date

from config import DEFAULT_COMPETITION_START, DEFAULT_COMPETITION_END
from storage import load_collection, save_collection

DATE_FMT = "%Y-%m-%d"


def _today_str():
    return date.today().strftime(DATE_FMT)


def _now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _next_id(rows):
    return max([int(r.get("id", 0)) for r in rows], default=0) + 1


def _norm_date(d):
    if d is None:
        return None
    if isinstance(d, (datetime, date)):
        return d.strftime(DATE_FMT)
    s = str(d).strip()
    # accept YYYY-MM-DD or ISO datetime
    if len(s) >= 10:
        return s[:10]
    return s


# ---------- settings ----------
def get_settings():
    rows = load_collection("settings")
    # settings stored as single-item list (dict) for simplicity
    if isinstance(rows, list) and rows and isinstance(rows[0], dict):
        s = rows[0]
    elif isinstance(rows, dict):
        s = rows
    else:
        s = {}
    s.setdefault("competition_start", DEFAULT_COMPETITION_START)
    s.setdefault("competition_end", DEFAULT_COMPETITION_END)
    s.setdefault("title", "فرسان الفجر")
    return s


def save_settings(settings):
    save_collection("settings", [settings])


# ---------- locations (مكان السكن) ----------
def get_locations(include_inactive=False):
    rows = load_collection("locations")
    if include_inactive:
        return rows
    return [r for r in rows if r.get("active", True)]


def add_location(name):
    name = (name or "").strip()
    if not name:
        return False, "اسم الموقع مطلوب"
    rows = load_collection("locations")
    if any(r.get("name", "").strip() == name and r.get("active", True) for r in rows):
        return False, "الموقع موجود مسبقاً"
    rows.append({"id": _next_id(rows), "name": name, "active": True})
    save_collection("locations", rows)
    return True, "تمت الإضافة"


def update_location(loc_id, name=None, active=None):
    rows = load_collection("locations")
    for r in rows:
        if int(r.get("id")) == int(loc_id):
            if name is not None:
                r["name"] = name.strip()
            if active is not None:
                r["active"] = bool(active)
            save_collection("locations", rows)
            return True
    return False


def delete_location(loc_id):
    # soft delete
    return update_location(loc_id, active=False)


def get_location_name(loc_id, locations=None):
    if loc_id is None or loc_id == "":
        return "—"
    locations = locations if locations is not None else load_collection("locations")
    for r in locations:
        if int(r.get("id", -1)) == int(loc_id):
            return r.get("name", "—")
    return "—"


# ---------- groups (غير مرتبطة بالموقع) ----------
def get_groups(include_inactive=False):
    rows = load_collection("groups")
    if not include_inactive:
        rows = [r for r in rows if r.get("active", True)]
    rows.sort(key=lambda x: (str(x.get("name", "")), int(x.get("id", 0))))
    return rows


def add_group(name):
    name = (name or "").strip()
    if not name:
        return False, "اسم المجموعة مطلوب"
    rows = load_collection("groups")
    if any(r.get("name", "").strip() == name and r.get("active", True) for r in rows):
        return False, "المجموعة موجودة مسبقاً"
    rows.append({
        "id": _next_id(rows),
        "name": name,
        "token": secrets.token_urlsafe(16),
        "active": True,
    })
    save_collection("groups", rows)
    return True, "تمت الإضافة"


def update_group(group_id, name=None, active=None):
    rows = load_collection("groups")
    for r in rows:
        if int(r.get("id")) == int(group_id):
            if name is not None:
                r["name"] = name.strip()
            if active is not None:
                r["active"] = bool(active)
            save_collection("groups", rows)
            return True
    return False


def delete_group(group_id):
    return update_group(group_id, active=False)


def regenerate_group_token(group_id):
    rows = load_collection("groups")
    for r in rows:
        if int(r.get("id")) == int(group_id):
            r["token"] = secrets.token_urlsafe(16)
            save_collection("groups", rows)
            return r["token"]
    return None


def get_group(group_id, groups=None):
    groups = groups if groups is not None else load_collection("groups")
    for r in groups:
        if int(r.get("id", -1)) == int(group_id):
            return r
    return None


def get_group_by_token(group_id, token):
    g = get_group(group_id)
    if not g:
        return None
    if not g.get("active", True):
        return None
    if str(g.get("token", "")) != str(token):
        return None
    return g


# ---------- students (ينتمي لمجموعة + مكان سكن) ----------
def get_students(include_inactive=False, group_id=None, location_id=None):
    rows = load_collection("students")
    if group_id is not None:
        rows = [r for r in rows if int(r.get("group_id", -1)) == int(group_id)]
    if location_id is not None:
        rows = [r for r in rows if str(r.get("location_id", "")) != "" and int(r.get("location_id", -1)) == int(location_id)]
    if not include_inactive:
        rows = [r for r in rows if r.get("active", True)]
    # stable sort by name
    rows.sort(key=lambda x: (str(x.get("name", "")), int(x.get("id", 0))))
    return rows


def add_student(name, group_id, location_id=None):
    name = (name or "").strip()
    if not name:
        return False, "اسم الطالب مطلوب"
    if not group_id:
        return False, "اختر المجموعة"
    rows = load_collection("students")
    if any(r.get("name", "").strip() == name and int(r.get("group_id", -1)) == int(group_id) and r.get("active", True) for r in rows):
        return False, "الطالب موجود مسبقاً في هذه المجموعة"
    rows.append({
        "id": _next_id(rows),
        "name": name,
        "group_id": int(group_id),
        "location_id": int(location_id) if location_id not in (None, "", "none") else None,
        "active": True,
    })
    save_collection("students", rows)
    return True, "تمت الإضافة"


def update_student(student_id, name=None, group_id=None, location_id=None, active=None):
    rows = load_collection("students")
    for r in rows:
        if int(r.get("id")) == int(student_id):
            if name is not None:
                r["name"] = name.strip()
            if group_id is not None:
                r["group_id"] = int(group_id)
            if location_id is not None:
                r["location_id"] = int(location_id) if location_id not in ("", "none") else None
            if active is not None:
                r["active"] = bool(active)
            save_collection("students", rows)
            return True
    return False


def delete_student(student_id):
    return update_student(student_id, active=False)


def get_student(student_id, students=None):
    students = students if students is not None else load_collection("students")
    for r in students:
        if int(r.get("id", -1)) == int(student_id):
            return r
    return None


# ---------- teachers ----------
def get_teachers(include_inactive=False, location_id=None, group_id=None):
    rows = load_collection("teachers")
    if location_id is not None:
        rows = [r for r in rows if str(r.get("location_id", "")) != "" and int(r.get("location_id", -1)) == int(location_id)]
    if group_id is not None:
        rows = [r for r in rows if str(r.get("group_id", "")) != "" and int(r.get("group_id", -1)) == int(group_id)]
    if not include_inactive:
        rows = [r for r in rows if r.get("active", True)]
    rows.sort(key=lambda x: (str(x.get("name", "")), int(x.get("id", 0))))
    return rows


def add_teacher(name, location_id=None, group_id=None):
    name = (name or "").strip()
    if not name:
        return False, "اسم المعلّم مطلوب"
    rows = load_collection("teachers")
    rows.append({
        "id": _next_id(rows),
        "name": name,
        "location_id": int(location_id) if location_id not in (None, "", "none") else None,
        "group_id": int(group_id) if group_id not in (None, "", "none") else None,
        "active": True,
    })
    save_collection("teachers", rows)
    return True, "تمت الإضافة"


def update_teacher(teacher_id, name=None, location_id=None, group_id=None, active=None):
    rows = load_collection("teachers")
    for r in rows:
        if int(r.get("id")) == int(teacher_id):
            if name is not None:
                r["name"] = name.strip()
            if location_id is not None:
                r["location_id"] = int(location_id) if location_id not in ("", "none") else None
            if group_id is not None:
                r["group_id"] = int(group_id) if group_id not in ("", "none") else None
            if active is not None:
                r["active"] = bool(active)
            save_collection("teachers", rows)
            return True
    return False


def delete_teacher(teacher_id):
    return update_teacher(teacher_id, active=False)


# ---------- attendance ----------
def get_attendance(date_str=None, group_id=None, student_id=None):
    rows = load_collection("attendance")
    if date_str is not None:
        ds = _norm_date(date_str)
        rows = [r for r in rows if _norm_date(r.get("date")) == ds]
    if group_id is not None:
        rows = [r for r in rows if int(r.get("group_id", -1)) == int(group_id)]
    if student_id is not None:
        rows = [r for r in rows if int(r.get("student_id", -1)) == int(student_id)]
    return rows


def get_attendance_for_group_date(group_id, date_str):
    ds = _norm_date(date_str)
    rows = get_attendance(date_str=ds, group_id=group_id)
    # map student_id -> record
    return {int(r["student_id"]): r for r in rows if r.get("student_id") is not None}


def set_attendance_for_group_date(group_id, date_str, present_student_ids):
    """Replace attendance for a group on a date with the given present student IDs.
    present_student_ids: iterable of student ids marked present."""
    ds = _norm_date(date_str)
    present_set = {int(sid) for sid in present_student_ids}
    rows = load_collection("attendance")
    # keep records not for this group+date
    kept = [r for r in rows if not (_norm_date(r.get("date")) == ds and int(r.get("group_id", -1)) == int(group_id))]
    now = _now_str()
    for sid in present_set:
        kept.append({
            "date": ds,
            "student_id": int(sid),
            "group_id": int(group_id),
            "present": 1,
            "marked_at": now,
        })
    save_collection("attendance", kept)
    return len(present_set)


def count_attendance_days(student_id, start_date=None, end_date=None):
    start = _norm_date(start_date) if start_date else None
    end = _norm_date(end_date) if end_date else None
    rows = get_attendance(student_id=student_id)
    days = set()
    for r in rows:
        d = _norm_date(r.get("date"))
        if not d:
            continue
        if start and d < start:
            continue
        if end and d > end:
            continue
        if int(r.get("present", 0)) == 1:
            days.add(d)
    return len(days)
