import streamlit as st
import pandas as pd
from datetime import datetime, date

import db
import stats
from storage import data_fingerprint, get_status
from design_export import leaderboard_to_jpeg, leaderboard_to_html


def _get_query_params():
    # streamlit >=1.30 uses st.query_params
    try:
        qp = st.query_params
        return {k: qp.get(k) for k in qp.keys()}
    except Exception:
        qp = st.experimental_get_query_params()
        return {k: (v[0] if isinstance(v, list) else v) for k, v in qp.items()}


def get_teacher_context():
    qp = _get_query_params()
    mode = qp.get("mode")
    if mode != "teacher":
        return None
    group_id = qp.get("group") or qp.get("group_id")
    key = qp.get("key") or qp.get("token")
    if not group_id or not key:
        return {"error": "الرابط غير مكتمل. تأكد من رابط المجموعة."}
    try:
        group_id = int(group_id)
    except Exception:
        return {"error": "معرّف المجموعة غير صالح."}
    group = db.get_group_by_token(group_id, key)
    if not group:
        return {"error": "الرابط غير صالح أو المجموعة غير مفعّلة."}
    return {"group": group}


def _auto_sync_teacher():
    status = get_status()
    if status["mode"] != "google_sheets":
        return

    @st.fragment(run_every=20)
    def _watch():
        try:
            fp = data_fingerprint(force_remote=True)
        except Exception:
            return
        last = st.session_state.get("_last_data_fingerprint_teacher")
        if last is None:
            st.session_state["_last_data_fingerprint_teacher"] = fp
            return
        if fp != last:
            st.session_state["_last_data_fingerprint_teacher"] = fp
            st.rerun()

    _watch()


def render_teacher_page(ctx):
    group = ctx["group"]
    gid = int(group["id"])

    st.title("🌅 فرسان الفجر")
    st.subheader(f"مجموعة: {group.get('name', '')}")
    st.caption("صفحة تسجيل الحضور الخاصة بهذه المجموعة فقط.")
    _auto_sync_teacher()

    msg = st.session_state.pop("teacher_save_msg", None)
    if msg:
        st.success(msg)

    # Date selection
    settings = db.get_settings()
    start = datetime.strptime(settings.get("competition_start"), "%Y-%m-%d").date()
    end = datetime.strptime(settings.get("competition_end"), "%Y-%m-%d").date()
    today = date.today()
    default_day = today if start <= today <= end else start
    att_date = st.date_input("تاريخ الحضور", value=default_day, min_value=start, max_value=end)

    # optional filter by location (student residence)
    locations = db.get_locations()
    loc_options = [("all", "كل أماكن السكن")] + [(int(l["id"]), l.get("name", "")) for l in locations]
    loc_sel = st.selectbox("مكان السكن (اختياري للفلترة)", options=loc_options, format_func=lambda x: x[1], key=f"t_loc_{gid}")
    loc_id = None if loc_sel[0] == "all" else loc_sel[0]

    students = db.get_students(include_inactive=False, group_id=gid, location_id=loc_id)
    if not students:
        st.info("لا يوجد طلاب مطابقون. اطلب من المدير إضافة الطلاب/التحقق من الفلتر.")
        return

    existing = db.get_attendance_for_group_date(gid, att_date)
    present_ids = {int(sid) for sid in existing.keys()}

    st.markdown("### تسجيل حضور صلاة الفجر")
    st.write("ضع علامة ✅ أمام الطالب الحاضر في المسجد.")

    # Select all / clear
    col_a, col_b, _ = st.columns([1, 1, 2])
    with col_a:
        if st.button("تحديد الكل", width="stretch"):
            st.session_state[f"sel_all_{gid}_{att_date}_{loc_id}"] = True
            st.session_state[f"clr_all_{gid}_{att_date}_{loc_id}"] = False
    with col_b:
        if st.button("مسح الكل", width="stretch"):
            st.session_state[f"clr_all_{gid}_{att_date}_{loc_id}"] = True
            st.session_state[f"sel_all_{gid}_{att_date}_{loc_id}"] = False

    sel_all = st.session_state.pop(f"sel_all_{gid}_{att_date}_{loc_id}", False)
    clr_all = st.session_state.pop(f"clr_all_{gid}_{att_date}_{loc_id}", False)

    with st.form(f"attendance_form_{gid}_{att_date}_{loc_id}"):
        new_present = []
        for s in students:
            sid = int(s["id"])
            default_val = True if sel_all else (False if clr_all else (sid in present_ids))
            checked = st.checkbox(s.get("name", ""), value=default_val, key=f"att_{gid}_{att_date}_{sid}")
            if checked:
                new_present.append(sid)
        submitted = st.form_submit_button("حفظ الحضور", type="primary", width="stretch")

    if submitted:
        # merge with hidden (filtered-out) students so we don't erase their attendance
        all_group_existing = db.get_attendance_for_group_date(gid, att_date)
        visible_ids = {int(s["id"]) for s in students}
        merged = {sid for sid in all_group_existing.keys() if sid not in visible_ids}
        merged.update(new_present)
        count = db.set_attendance_for_group_date(gid, att_date, merged)
        st.session_state["teacher_save_msg"] = f"تم حفظ الحضور: {count} طالب (تاريخ {att_date})."
        st.rerun()

    st.divider()
    st.markdown("### ترتيب المجموعة")
    # date range for stats
    col1, col2 = st.columns(2)
    with col1:
        d_from = st.date_input("من", value=start, min_value=start, max_value=end, key=f"t_from_{gid}")
    with col2:
        d_to = st.date_input("إلى", value=end, min_value=start, max_value=end, key=f"t_to_{gid}")

    df = stats.leaderboard_df(d_from.strftime("%Y-%m-%d"), d_to.strftime("%Y-%m-%d"), group_id=gid, location_id=loc_id)
    st.dataframe(df, width="stretch", hide_index=True)

    # downloads
    st.markdown("#### تنزيل")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.download_button(
            "تنزيل CSV",
            data=df.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"leaderboard_group_{gid}.csv",
            mime="text/csv",
            width="stretch",
        )
    with c2:
        period = f"{d_from} - {d_to}"
        jpg = leaderboard_to_jpeg(df, title=f"لوحة الصدارة - {group.get('name','')}", subtitle=f"الفترة: {period}")
        if jpg:
            st.download_button("تنزيل JPEG", data=jpg, file_name=f"leaderboard_group_{gid}.jpg", mime="image/jpeg", width="stretch")
        else:
            st.caption("JPEG غير متاح (matplotlib غير مثبت)")
    with c3:
        period = f"{d_from} - {d_to}"
        html = leaderboard_to_html(df, title=f"لوحة الصدارة - {group.get('name','')}", subtitle=f"الفترة: {period}")
        st.download_button("تنزيل HTML", data=html.encode("utf-8"), file_name=f"leaderboard_group_{gid}.html", mime="text/html", width="stretch")
