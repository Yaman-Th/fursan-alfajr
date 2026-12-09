from datetime import datetime
import pandas as pd

import db


def _in_range(date_str, start, end):
    if start and date_str < start:
        return False
    if end and date_str > end:
        return False
    return True


def _date_range_days(start, end):
    if not start or not end:
        return None
    try:
        s = datetime.strptime(start, "%Y-%m-%d").date()
        e = datetime.strptime(end, "%Y-%m-%d").date()
        if e < s:
            return None
        return (e - s).days + 1
    except Exception:
        return None


def attendance_days_map(start_date=None, end_date=None, group_id=None, location_id=None):
    """Return dict student_id -> set of attended dates (within filters)."""
    start = db._norm_date(start_date) if start_date else None
    end = db._norm_date(end_date) if end_date else None

    students = db.get_students(include_inactive=False, group_id=group_id, location_id=location_id)
    student_ids = {int(s["id"]) for s in students}
    group_ids = None
    if group_id is not None:
        group_ids = {int(group_id)}

    att = db.get_attendance()
    result = {sid: set() for sid in student_ids}
    for r in att:
        sid = int(r.get("student_id", -1))
        if sid not in student_ids:
            continue
        gid = int(r.get("group_id", -1))
        if group_ids is not None and gid not in group_ids:
            continue
        d = db._norm_date(r.get("date"))
        if not d or not _in_range(d, start, end):
            continue
        if int(r.get("present", 0)) == 1:
            result.setdefault(sid, set()).add(d)
    return result, students


def leaderboard(start_date=None, end_date=None, group_id=None, location_id=None):
    start = db._norm_date(start_date) if start_date else None
    end = db._norm_date(end_date) if end_date else None
    days_map, students = attendance_days_map(start, end, group_id=group_id, location_id=location_id)
    groups = {int(g["id"]): g for g in db.get_groups(include_inactive=True)}
    locations = {int(l["id"]): l for l in db.load_collection("locations")}

    period_days = _date_range_days(start, end)

    rows = []
    for s in students:
        sid = int(s["id"])
        days = len(days_map.get(sid, set()))
        gid = int(s.get("group_id")) if s.get("group_id") is not None and str(s.get("group_id")) != "" else None
        g = groups.get(gid, {}) if gid is not None else {}
        loc_id = s.get("location_id")
        loc = locations.get(int(loc_id), {}) if loc_id not in (None, "") else {}
        pct = (days / period_days * 100.0) if period_days else None
        rows.append({
            "student_id": sid,
            "name": s.get("name", ""),
            "group_id": gid,
            "group": g.get("name", "—"),
            "location_id": loc_id,
            "location": loc.get("name", "—"),
            "days_attended": days,
            "attendance_pct": round(pct, 1) if pct is not None else None,
        })

    # rank: days desc, name asc
    rows.sort(key=lambda x: (-x["days_attended"], str(x["name"])))
    rank = 0
    last_days = None
    for i, r in enumerate(rows, start=1):
        if r["days_attended"] != last_days:
            rank = i
            last_days = r["days_attended"]
        r["rank"] = rank
    return rows


def leaderboard_df(start_date=None, end_date=None, group_id=None, location_id=None):
    rows = leaderboard(start_date, end_date, group_id, location_id)
    if not rows:
        return pd.DataFrame(columns=["الترتيب", "الطالب", "المجموعة", "مكان السكن", "أيام الحضور", "نسبة الحضور %"])
    df = pd.DataFrame(rows)
    df = df.rename(columns={
        "rank": "الترتيب",
        "name": "الطالب",
        "group": "المجموعة",
        "location": "مكان السكن",
        "days_attended": "أيام الحضور",
        "attendance_pct": "نسبة الحضور %",
    })
    cols = ["الترتيب", "الطالب", "المجموعة", "مكان السكن", "أيام الحضور", "نسبة الحضور %"]
    return df[cols]


def group_summary(start_date=None, end_date=None, location_id=None):
    start = db._norm_date(start_date) if start_date else None
    end = db._norm_date(end_date) if end_date else None
    groups = db.get_groups(include_inactive=False)
    rows = []
    for g in groups:
        gid = int(g["id"])
        lb = leaderboard(start, end, group_id=gid, location_id=location_id)
        students_count = len(lb)
        total_days = sum(r["days_attended"] for r in lb)
        avg_days = (total_days / students_count) if students_count else 0.0
        top = lb[0]["name"] if lb else "—"
        rows.append({
            "group": g.get("name", ""),
            "students_count": students_count,
            "total_attendance_days": total_days,
            "avg_days_per_student": round(avg_days, 2),
            "top_student": top,
        })
    rows.sort(key=lambda x: (-x["total_attendance_days"], -x["avg_days_per_student"], x["group"]))
    return pd.DataFrame(rows)


def location_summary(start_date=None, end_date=None, group_id=None):
    start = db._norm_date(start_date) if start_date else None
    end = db._norm_date(end_date) if end_date else None
    locations = db.get_locations(include_inactive=False)
    rows = []
    for loc in locations:
        lid = int(loc["id"])
        lb = leaderboard(start, end, group_id=group_id, location_id=lid)
        students_count = len(lb)
        total_days = sum(r["days_attended"] for r in lb)
        avg_days = (total_days / students_count) if students_count else 0.0
        top = lb[0]["name"] if lb else "—"
        rows.append({
            "location": loc.get("name", ""),
            "students_count": students_count,
            "total_attendance_days": total_days,
            "avg_days_per_student": round(avg_days, 2),
            "top_student": top,
        })
    rows.sort(key=lambda x: (-x["total_attendance_days"], -x["avg_days_per_student"], x["location"]))
    return pd.DataFrame(rows)


def daily_totals(start_date=None, end_date=None, group_id=None, location_id=None):
    start = db._norm_date(start_date) if start_date else None
    end = db._norm_date(end_date) if end_date else None
    days_map, students = attendance_days_map(start, end, group_id=group_id, location_id=location_id)
    totals = {}
    for sid, days in days_map.items():
        for d in days:
            totals[d] = totals.get(d, 0) + 1
    rows = [{"date": d, "present_count": c} for d, c in sorted(totals.items())]
    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.rename(columns={"date": "التاريخ", "present_count": "عدد الحاضرين"})
    return df


def daily_attendance_by_group(date_str, location_id=None):
    """Return list of {group_id, group_name, attendees:[names]} for a specific date."""
    ds = db._norm_date(date_str)
    groups = db.get_groups(include_inactive=False)
    students = db.get_students(include_inactive=False, location_id=location_id)
    students_by_id = {int(s["id"]): s for s in students}
    att = db.get_attendance(date_str=ds)

    present_by_group = {}
    for r in att:
        if int(r.get("present", 0)) != 1:
            continue
        sid = int(r.get("student_id", -1))
        gid = int(r.get("group_id", -1))
        s = students_by_id.get(sid)
        if not s:
            continue
        # respect location filter (already applied via students_by_id)
        present_by_group.setdefault(gid, []).append(s.get("name", ""))

    rows = []
    for g in groups:
        gid = int(g["id"])
        names = sorted(present_by_group.get(gid, []), key=lambda x: str(x))
        rows.append({
            "group_id": gid,
            "group_name": g.get("name", ""),
            "attendees": names,
            "count": len(names),
        })
    # show groups with attendees first, then others; keep name as tiebreaker
    rows.sort(key=lambda x: (-int(x["count"] > 0), -x["count"], str(x["group_name"])))
    return rows


def kpis(start_date=None, end_date=None, group_id=None, location_id=None):
    lb = leaderboard(start_date, end_date, group_id=group_id, location_id=location_id)
    total_students = len(lb)
    total_attendances = sum(r["days_attended"] for r in lb)
    avg = (total_attendances / total_students) if total_students else 0.0
    best = lb[0] if lb else None
    return {
        "total_students": total_students,
        "total_attendances": total_attendances,
        "avg_days": round(avg, 2),
        "best_name": best["name"] if best else "—",
        "best_days": best["days_attended"] if best else 0,
    }
