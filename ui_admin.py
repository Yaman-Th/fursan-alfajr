import streamlit as st
import pandas as pd
import streamlit.components.v1 as components
from datetime import datetime, date

import db
import stats
from storage import get_status, reload_all, data_fingerprint
from design_export import (
    leaderboard_to_jpeg,
    leaderboard_to_html,
    daily_attendance_to_html,
    daily_attendance_to_jpeg,
)
from config import ADMIN_PASSWORD_SECRET, DEFAULT_ADMIN_PASSWORD


def _admin_password():
    try:
        return str(st.secrets.get(ADMIN_PASSWORD_SECRET, DEFAULT_ADMIN_PASSWORD))
    except Exception:
        return DEFAULT_ADMIN_PASSWORD


def ensure_admin_auth():
    if st.session_state.get("is_admin"):
        return True
    st.title("🌅 فرسان الفجر - لوحة المدير")
    st.write("أدخل كلمة مرور المدير للمتابعة.")
    pw = st.text_input("كلمة المرور", type="password")
    col1, col2 = st.columns([1, 3])
    with col1:
        if st.button("دخول", type="primary", width="stretch"):
            if pw == _admin_password():
                st.session_state["is_admin"] = True
                st.rerun()
            else:
                st.error("كلمة المرور غير صحيحة")
    st.caption("يمكن تغيير كلمة المرور من secrets (ADMIN_PASSWORD).")
    return False


def admin_logout_button():
    if st.sidebar.button("تسجيل خروج المدير"):
        st.session_state["is_admin"] = False
        st.rerun()


def _date_bounds():
    settings = db.get_settings()
    start = datetime.strptime(settings.get("competition_start"), "%Y-%m-%d").date()
    end = datetime.strptime(settings.get("competition_end"), "%Y-%m-%d").date()
    return start, end


def _location_select(key, include_all=True, allow_none=False, label="مكان السكن"):
    locs = db.get_locations()
    options = []
    if include_all:
        options.append(("all", "كل أماكن السكن"))
    if allow_none:
        options.append((None, "— بدون —"))
    options += [(int(l["id"]), l["name"]) for l in locs]
    if not options:
        options = [(None, "لا يوجد أماكن سكن")]
    return st.selectbox(label, options=options, format_func=lambda x: x[1], key=key)


def _group_select(key, include_all=True, allow_none=False, label="المجموعة"):
    groups = db.get_groups()
    options = []
    if include_all:
        options.append(("all", "كل المجموعات"))
    if allow_none:
        options.append((None, "— بدون —"))
    options += [(int(g["id"]), g["name"]) for g in groups]
    if not options:
        options = [(None, "لا يوجد مجموعات")]
    return st.selectbox(label, options=options, format_func=lambda x: x[1], key=key)


@st.fragment(run_every=20)
def _auto_sync_watch_fragment():
    status = get_status()
    if status["mode"] != "google_sheets":
        return
    if not st.session_state.get("auto_sync_enabled", True):
        return
    try:
        fp = data_fingerprint(force_remote=True)
    except Exception:
        return
    last = st.session_state.get("_last_data_fingerprint")
    if last is None:
        st.session_state["_last_data_fingerprint"] = fp
        return
    if fp != last:
        st.session_state["_last_data_fingerprint"] = fp
        st.toast("تم رصد تحديث في Google Sheet - جارٍ تحديث الصفحة...")
        st.rerun(scope="app")


def _auto_sync_watcher():
    """Auto-refresh data from Google Sheets and rerun UI when changes are detected."""
    status = get_status()
    if status["mode"] != "google_sheets":
        return

    st.sidebar.toggle("مزامنة تلقائية مع Google Sheet", value=True, key="auto_sync_enabled")
    st.sidebar.caption("يتم فحص Google Sheet تلقائياً كل 20 ثانية وتحديث الصفحة عند وجود تغيير.")
    _auto_sync_watch_fragment()


def render_admin():
    if not ensure_admin_auth():
        return

    st.sidebar.title("فرسان الفجر")
    st.sidebar.caption("لوحة المدير")
    admin_logout_button()

    status = get_status()
    mode_label = "Google Sheets" if status["mode"] == "google_sheets" else "محلي (بدون مزامنة)"
    st.sidebar.write(f"وضع التخزين: **{mode_label}**")
    if status.get("error"):
        st.sidebar.warning("تعذر المزامنة مع Google Sheets، يتم استخدام التخزين المحلي.")
        with st.sidebar.expander("تفاصيل الخطأ"):
            st.code(status["error"])

    _auto_sync_watcher()

    if st.sidebar.button("إعادة تحميل البيانات", width="stretch"):
        reload_all()
        st.rerun()

    tab_dash, tab_att, tab_today, tab_manage, tab_export, tab_settings = st.tabs([
        "📊 لوحة الصدارة والإحصائيات",
        "✅ الحضور",
        "🌅 فرسان اليوم",
        "🗂️ الإدارة",
        "🖼️ التصدير",
        "⚙️ الإعدادات",
    ])

    with tab_dash:
        _tab_dashboard()
    with tab_att:
        _tab_attendance()
    with tab_today:
        _tab_today()
    with tab_manage:
        _tab_manage()
    with tab_export:
        _tab_export()
    with tab_settings:
        _tab_settings()


def _tab_dashboard():
    st.subheader("لوحة الصدارة والإحصائيات")
    start_def, end_def = _date_bounds()
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        d_from = st.date_input("من", value=start_def, key="dash_from")
    with c2:
        d_to = st.date_input("إلى", value=end_def, key="dash_to")
    with c3:
        loc_sel = _location_select("dash_loc", include_all=True)
    with c4:
        grp_sel = _group_select("dash_grp", include_all=True)

    loc_id = None if loc_sel[0] == "all" else loc_sel[0]
    group_id = None if grp_sel[0] == "all" else grp_sel[0]
    s_from = d_from.strftime("%Y-%m-%d")
    s_to = d_to.strftime("%Y-%m-%d")

    k = stats.kpis(s_from, s_to, group_id=group_id, location_id=loc_id)
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("عدد الطلاب", k["total_students"])
    k2.metric("مجموع أيام الحضور", k["total_attendances"])
    k3.metric("متوسط الأيام لكل طالب", k["avg_days"])
    k4.metric("الأعلى حضوراً", f"{k['best_name']} ({k['best_days']})")

    st.markdown("### لوحة الصدارة")
    df = stats.leaderboard_df(s_from, s_to, group_id=group_id, location_id=loc_id)
    st.dataframe(df, width="stretch", hide_index=True)

    cdl1, cdl2 = st.columns(2)
    with cdl1:
        st.download_button("تنزيل CSV", data=df.to_csv(index=False).encode("utf-8-sig"), file_name="leaderboard.csv", mime="text/csv")
    with cdl2:
        jpg = leaderboard_to_jpeg(df, title="لوحة الصدارة - فرسان الفجر", subtitle=f"الفترة: {s_from} - {s_to}")
        if jpg:
            st.download_button("تنزيل JPEG", data=jpg, file_name="leaderboard.jpg", mime="image/jpeg")

    st.markdown("### ملخص المجموعات")
    gdf = stats.group_summary(s_from, s_to, location_id=loc_id)
    if not gdf.empty:
        gdisp = gdf.rename(columns={
            "group": "المجموعة",
            "students_count": "عدد الطلاب",
            "total_attendance_days": "مجموع أيام الحضور",
            "avg_days_per_student": "متوسط الأيام/طالب",
            "top_student": "الأعلى حضوراً",
        })
        st.dataframe(gdisp, width="stretch", hide_index=True)
    else:
        st.info("لا توجد بيانات مجموعات بعد.")

    st.markdown("### ملخص أماكن السكن")
    ldf = stats.location_summary(s_from, s_to, group_id=group_id)
    if not ldf.empty:
        ldisp = ldf.rename(columns={
            "location": "مكان السكن",
            "students_count": "عدد الطلاب",
            "total_attendance_days": "مجموع أيام الحضور",
            "avg_days_per_student": "متوسط الأيام/طالب",
            "top_student": "الأعلى حضوراً",
        })
        st.dataframe(ldisp, width="stretch", hide_index=True)
    else:
        st.info("لا توجد بيانات أماكن سكن بعد.")

    st.markdown("### الحضور اليومي")
    ddf = stats.daily_totals(s_from, s_to, group_id=group_id, location_id=loc_id)
    if not ddf.empty:
        st.dataframe(ddf, width="stretch", hide_index=True)
        chart_df = ddf.set_index("التاريخ")
        st.bar_chart(chart_df)
    else:
        st.info("لا يوجد حضور مسجل في هذه الفترة.")


def _tab_attendance():
    st.subheader("تسجيل / عرض الحضور")
    start_def, end_def = _date_bounds()

    c1, c2, c3 = st.columns(3)
    with c1:
        att_date = st.date_input("التاريخ", value=date.today(), min_value=start_def, max_value=end_def, key="att_date_admin")
    with c2:
        loc_sel = _location_select("att_loc", include_all=True)
    with c3:
        grp_sel = _group_select("att_grp", include_all=False)

    group_id = None if (grp_sel[0] in (None, "all")) else grp_sel[0]
    loc_id = None if (loc_sel[0] in (None, "all")) else loc_sel[0]
    if not group_id:
        st.info("اختر مجموعة لعرض الطلاب وتسجيل الحضور.")
        return

    students = db.get_students(include_inactive=False, group_id=group_id, location_id=loc_id)
    if not students:
        st.warning("لا يوجد طلاب مطابقون (تحقق من المجموعة/مكان السكن).")
        return

    existing = db.get_attendance_for_group_date(group_id, att_date)
    present_ids = {int(sid) for sid in existing.keys()}

    st.write(f"عدد الطلاب: {len(students)} | الحاضرون المسجلون (ضمن المجموعة): {len([s for s in students if int(s['id']) in present_ids])}")

    with st.form(f"admin_att_{group_id}_{loc_id}_{att_date}"):
        new_present = []
        cols = st.columns(2)
        for i, s in enumerate(students):
            sid = int(s["id"])
            col = cols[i % 2]
            label = s.get("name", "")
            checked = col.checkbox(label, value=(sid in present_ids), key=f"adm_att_{group_id}_{att_date}_{sid}")
            if checked:
                new_present.append(sid)
        submitted = st.form_submit_button("حفظ حضور الطلاب الظاهرين", type="primary")
    if submitted:
        # merge: keep existing present students in group who are NOT in current filtered list,
        # then set present for filtered list based on checkboxes.
        all_group_existing = db.get_attendance_for_group_date(group_id, att_date)
        visible_ids = {int(s["id"]) for s in students}
        merged = {sid for sid in all_group_existing.keys() if sid not in visible_ids}
        merged.update(new_present)
        count = db.set_attendance_for_group_date(group_id, att_date, merged)
        st.success(f"تم حفظ الحضور: {count} طالب حاضرين في المجموعة.")
        st.rerun()


def _tab_manage():
    st.subheader("الإدارة")
    m_loc, m_grp, m_stu, m_tch = st.tabs(["أماكن السكن", "المجموعات", "الطلاب", "المعلّمون"])

    # ---- locations ----
    with m_loc:
        st.markdown("#### إضافة مكان سكن")
        with st.form("add_loc", clear_on_submit=True):
            name = st.text_input("اسم مكان السكن (المنطقة/الحي)")
            ok = st.form_submit_button("إضافة")
        if ok:
            success, msg = db.add_location(name)
            (st.success if success else st.error)(msg)
            if success:
                st.rerun()

        locs = db.get_locations(include_inactive=True)
        if locs:
            st.markdown("#### أماكن السكن")
            for l in locs:
                c1, c2, c3 = st.columns([4, 1, 1])
                c1.write(("✅ " if l.get("active", True) else "⛔ ") + l.get("name", ""))
                new_name = c2.text_input("تعديل الاسم", value=l.get("name", ""), key=f"loc_name_{l['id']}", label_visibility="collapsed")
                if c3.button("حفظ", key=f"loc_save_{l['id']}"):
                    db.update_location(l["id"], name=new_name)
                    st.rerun()
                if c3.button("تعطيل" if l.get("active", True) else "تفعيل", key=f"loc_toggle_{l['id']}"):
                    db.update_location(l["id"], active=not l.get("active", True))
                    st.rerun()

    # ---- groups ----
    with m_grp:
        st.markdown("#### إضافة مجموعة")
        with st.form("add_grp", clear_on_submit=True):
            gname = st.text_input("اسم المجموعة")
            ok = st.form_submit_button("إضافة المجموعة")
        if ok:
            success, msg = db.add_group(gname)
            (st.success if success else st.error)(msg)
            if success:
                st.rerun()

        groups = db.get_groups(include_inactive=True)
        if groups:
            st.markdown("#### المجموعات وروابط المعلّمين")
            settings = db.get_settings()

            def _save_base_app_url():
                current = db.get_settings()
                current["base_app_url"] = str(st.session_state.get("base_app_url", "")).strip()
                db.save_settings(current)

            base_url = st.text_input(
                "رابط التطبيق الأساسي (لإنشاء روابط المعلّمين)",
                value=settings.get("base_app_url", ""),
                placeholder="https://your-app.streamlit.app",
                key="base_app_url",
                on_change=_save_base_app_url,
            )
            for g in groups:
                gid = int(g["id"])
                active = g.get("active", True)
                with st.expander(("✅ " if active else "⛔ ") + f"{g.get('name','')}"):
                    st.write(f"المعرف: {gid} | token: `{g.get('token','')}`")
                    link = f"?mode=teacher&group={gid}&key={g.get('token','')}"
                    if base_url.strip():
                        link = base_url.strip().rstrip("/") + "/" + link
                    st.code(link, language=None)
                    st.caption("انسخ هذا الرابط وأرسله لمعلّم المجموعة. الرابط يمنحه الوصول لهذه المجموعة فقط.")

                    c1, c2, c3 = st.columns(3)
                    if c1.button("إعادة توليد الرابط (إلغاء القديم)", key=f"regen_{gid}"):
                        db.regenerate_group_token(gid)
                        st.success("تم توليد رابط جديد.")
                        st.rerun()
                    if c2.button("تعطيل المجموعة" if active else "تفعيل المجموعة", key=f"gtoggle_{gid}"):
                        db.update_group(gid, active=not active)
                        st.rerun()

                    new_name = st.text_input("اسم المجموعة", value=g.get("name", ""), key=f"gname_{gid}")
                    if st.button("حفظ التعديل", key=f"gsave_{gid}"):
                        db.update_group(gid, name=new_name)
                        st.success("تم الحفظ")
                        st.rerun()

    # ---- students ----
    with m_stu:
        st.markdown("#### إضافة طالب")
        groups = db.get_groups()
        locs = db.get_locations()
        if not groups:
            st.info("أضف مجموعة أولاً.")
        else:
            grp_options = [(int(g["id"]), g.get("name", "")) for g in groups]
            loc_options = [(None, "— بدون —")] + [(int(l["id"]), l["name"]) for l in locs]
            with st.form("add_student", clear_on_submit=True):
                sname = st.text_input("اسم الطالب")
                sgrp = st.selectbox("المجموعة", options=grp_options, format_func=lambda x: x[1])
                sloc = st.selectbox("مكان السكن", options=loc_options, format_func=lambda x: x[1])
                ok = st.form_submit_button("إضافة الطالب")
            if ok:
                success, msg = db.add_student(sname, sgrp[0], sloc[0])
                (st.success if success else st.error)(msg)
                if success:
                    st.rerun()

        st.markdown("#### قائمة الطلاب")
        loc_filter = _location_select("stu_loc_filter", include_all=True)
        grp_filter = _group_select("stu_grp_filter", include_all=True)
        loc_id = None if loc_filter[0] == "all" else loc_filter[0]
        group_id = None if grp_filter[0] == "all" else grp_filter[0]
        students = db.get_students(include_inactive=True, group_id=group_id, location_id=loc_id)
        if students:
            groups_all = {int(g["id"]): g for g in db.load_collection("groups")}
            loc_all = {int(l["id"]): l.get("name", "—") for l in db.load_collection("locations")}
            rows = []
            for s in students:
                g = groups_all.get(int(s.get("group_id", -1)), {})
                loc_name = loc_all.get(int(s.get("location_id")), "—") if s.get("location_id") not in (None, "") else "—"
                rows.append({
                    "id": s["id"],
                    "الاسم": s.get("name", ""),
                    "المجموعة": g.get("name", "—"),
                    "مكان السكن": loc_name,
                    "الحالة": "مفعّل" if s.get("active", True) else "معطّل",
                })
            st.dataframe(pd.DataFrame(rows).drop(columns=["id"]), width="stretch", hide_index=True)

            st.markdown("#### تعديل طالب")
            stu_opt = [(int(s["id"]), f"{s.get('name','')} (id:{s['id']})") for s in students]
            sel = st.selectbox("اختر طالباً للتعديل/التعطيل", options=stu_opt, format_func=lambda x: x[1], key="stu_edit_sel")
            if sel:
                s_obj = db.get_student(sel[0])
                if s_obj:
                    c1, c2, c3 = st.columns([3, 2, 2])
                    new_name = c1.text_input("الاسم", value=s_obj.get("name", ""), key=f"stuname_{s_obj['id']}")
                    grp_options2 = [(int(g["id"]), g.get("name", "")) for g in db.get_groups()]
                    loc_options2 = [(None, "— بدون —")] + [(int(l["id"]), l.get("name", "")) for l in db.get_locations()]
                    if grp_options2:
                        cur_idx = 0
                        for i, opt in enumerate(grp_options2):
                            if opt[0] == int(s_obj.get("group_id", -1)):
                                cur_idx = i
                        new_grp = c2.selectbox("المجموعة", options=grp_options2, index=cur_idx, format_func=lambda x: x[1], key=f"stugrp_{s_obj['id']}")
                    else:
                        new_grp = (None, "")
                    cur_loc_idx = 0
                    for i, opt in enumerate(loc_options2):
                        if opt[0] is not None and s_obj.get("location_id") not in (None, "") and opt[0] == int(s_obj.get("location_id")):
                            cur_loc_idx = i
                    new_loc = c3.selectbox("مكان السكن", options=loc_options2, index=cur_loc_idx, format_func=lambda x: x[1], key=f"stuloc_{s_obj['id']}")
                    b1, b2 = st.columns([1, 1])
                    if b1.button("حفظ التعديل", key=f"stusave_{s_obj['id']}", type="primary"):
                        db.update_student(s_obj["id"], name=new_name, group_id=new_grp[0], location_id=(new_loc[0] if new_loc[0] is not None else "none"))
                        st.success("تم الحفظ")
                        st.rerun()
                    if b2.button(("تعطيل" if s_obj.get("active", True) else "تفعيل") + " الطالب", key=f"stutog_{s_obj['id']}"):
                        db.update_student(s_obj["id"], active=not s_obj.get("active", True))
                        st.rerun()
        else:
            st.info("لا يوجد طلاب.")

    # ---- teachers ----
    with m_tch:
        st.markdown("#### إضافة معلّم")
        locs = db.get_locations()
        groups = db.get_groups()
        loc_opts = [(None, "— بدون —")] + [(int(l["id"]), l["name"]) for l in locs]
        grp_opts = [(None, "— بدون مجموعة محددة —")] + [(int(g["id"]), g.get("name", "")) for g in groups]
        with st.form("add_teacher", clear_on_submit=True):
            tname = st.text_input("اسم المعلّم")
            tloc = st.selectbox("مكان السكن/الموقع (اختياري)", options=loc_opts, format_func=lambda x: x[1])
            tgrp = st.selectbox("المجموعة (اختياري)", options=grp_opts, format_func=lambda x: x[1])
            ok = st.form_submit_button("إضافة المعلّم")
        if ok:
            success, msg = db.add_teacher(tname, tloc[0], tgrp[0])
            (st.success if success else st.error)(msg)
            if success:
                st.rerun()

        teachers = db.get_teachers(include_inactive=True)
        if teachers:
            loc_all = {int(l["id"]): l.get("name", "—") for l in db.load_collection("locations")}
            grp_all = {int(g["id"]): g.get("name", "—") for g in db.load_collection("groups")}
            rows = []
            for t in teachers:
                rows.append({
                    "الاسم": t.get("name", ""),
                    "الموقع": loc_all.get(int(t.get("location_id")), "—") if t.get("location_id") not in (None, "") else "—",
                    "المجموعة": grp_all.get(int(t.get("group_id"))) if t.get("group_id") not in (None, "") else "—",
                    "الحالة": "مفعّل" if t.get("active", True) else "معطّل",
                    "id": t.get("id"),
                })
            st.dataframe(pd.DataFrame(rows).drop(columns=["id"]), width="stretch", hide_index=True)
            t_opts = [(int(t["id"]), t.get("name", "")) for t in teachers]
            sel = st.selectbox("اختر معلماً للتعطيل/التفعيل", options=t_opts, format_func=lambda x: x[1], key="t_toggle_sel")
            t_obj = next((x for x in teachers if int(x["id"]) == int(sel[0])), None) if sel else None
            if t_obj and st.button(("تعطيل" if t_obj.get("active", True) else "تفعيل") + " المعلّم", key=f"ttog_{t_obj['id']}"):
                db.update_teacher(t_obj["id"], active=not t_obj.get("active", True))
                st.rerun()
        else:
            st.info("لا يوجد معلّمون بعد.")


def _tab_export():
    st.subheader("تصدير لوحة الصدارة (معاينة)")
    start_def, end_def = _date_bounds()
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        d_from = st.date_input("من", value=start_def, key="ex_from")
    with c2:
        d_to = st.date_input("إلى", value=end_def, key="ex_to")
    with c3:
        loc_sel = _location_select("ex_loc", include_all=True)
    with c4:
        grp_sel = _group_select("ex_grp", include_all=True)

    loc_id = None if loc_sel[0] == "all" else loc_sel[0]
    group_id = None if grp_sel[0] == "all" else grp_sel[0]
    s_from = d_from.strftime("%Y-%m-%d")
    s_to = d_to.strftime("%Y-%m-%d")

    df = stats.leaderboard_df(s_from, s_to, group_id=group_id, location_id=loc_id)
    st.dataframe(df, width="stretch", hide_index=True)

    title = "لوحة الصدارة - فرسان الفجر"
    if group_id:
        g = db.get_group(group_id)
        if g:
            title = f"لوحة الصدارة - {g.get('name','')}"
    subtitle = f"الفترة: {s_from} - {s_to}"

    html = leaderboard_to_html(df, title=title, subtitle=subtitle)
    jpg = leaderboard_to_jpeg(df, title=title, subtitle=subtitle)

    st.markdown("#### معاينة لوحة الصدارة (HTML)")
    components.html(html, height=720, scrolling=True)

    if jpg:
        st.markdown("#### معاينة صورة JPEG (جاهزة للتحميل)")
        st.image(jpg, caption="معاينة لوحة الصدارة", width="stretch")
    else:
        st.info("لا يمكن إنشاء معاينة JPEG حالياً (تأكد من وجود بيانات وتثبيت matplotlib).")

    st.markdown("#### تنزيل")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.download_button("تنزيل CSV", data=df.to_csv(index=False).encode("utf-8-sig"), file_name="leaderboard.csv", mime="text/csv", width="stretch")
    with c2:
        st.download_button("تنزيل صورة JPEG", data=jpg if jpg else b"", file_name="leaderboard.jpg", mime="image/jpeg", width="stretch", disabled=not bool(jpg))
    with c3:
        st.download_button("تنزيل صفحة HTML", data=html.encode("utf-8"), file_name="leaderboard.html", mime="text/html", width="stretch")

    st.caption("يمكنك تحميل الصورة مباشرة، أو تحميل HTML وفتحه ثم حفظه/طباعته.")


def _tab_today():
    st.subheader("🌅 فرسان اليوم")
    st.caption("عرض حضور اليوم حسب المجموعات (معاينة HTML + تحميل كصورة).")

    c1, c2, c3 = st.columns([1, 1, 2])
    with c1:
        day = st.date_input("التاريخ", value=date.today(), key="today_day")
    with c2:
        loc_sel = _location_select("today_loc", include_all=True)
    loc_id = None if loc_sel[0] == "all" else loc_sel[0]

    ds = day.strftime("%Y-%m-%d")
    sections = stats.daily_attendance_by_group(ds, location_id=loc_id)
    total_present = sum(int(s.get("count", 0)) for s in sections)
    groups_with = sum(1 for s in sections if int(s.get("count", 0)) > 0)

    m1, m2, m3 = st.columns(3)
    m1.metric("عدد الحاضرين اليوم", total_present)
    m2.metric("مجموعات بها حضور", groups_with)
    m3.metric("إجمالي المجموعات", len(sections))

    title = "فرسان اليوم"
    subtitle = f"تاريخ: {ds}"
    if loc_id is not None:
        # show selected location name
        locs = {int(l["id"]): l.get("name", "") for l in db.load_collection("locations")}
        subtitle += f" - مكان السكن: {locs.get(int(loc_id), '')}"

    html = daily_attendance_to_html(ds, sections, title=title, subtitle=subtitle)
    jpg = daily_attendance_to_jpeg(ds, sections, title=title, subtitle=subtitle)

    d1, d2 = st.columns(2)
    with d1:
        st.download_button(
            "تنزيل كصورة JPEG",
            data=jpg if jpg else b"",
            file_name=f"fursan_today_{ds}.jpg",
            mime="image/jpeg",
            disabled=not bool(jpg),
            width="stretch",
        )
        if not jpg:
            st.caption("تعذر إنشاء الصورة (matplotlib غير متاح).")
    with d2:
        st.download_button(
            "تنزيل صفحة HTML",
            data=html.encode("utf-8"),
            file_name=f"fursan_today_{ds}.html",
            mime="text/html",
            width="stretch",
        )

    st.markdown("#### المعاينة (HTML)")
    components.html(html, height=760, scrolling=True)

    if jpg:
        st.markdown("#### معاينة الصورة")
        st.image(jpg, caption="فرسان اليوم - معاينة الصورة", width="stretch")

    # Also show a simple text/table summary for quick reading
    with st.expander("عرض ملخص نصي"):
        for sec in sections:
            names = sec.get("attendees") or []
            st.markdown(f"**{sec.get('group_name','')}** ({sec.get('count',0)})")
            if names:
                st.write("، ".join(names))
            else:
                st.write("—")


def _tab_settings():
    st.subheader("إعدادات المسابقة")
    settings = db.get_settings()
    start = datetime.strptime(settings.get("competition_start"), "%Y-%m-%d").date()
    end = datetime.strptime(settings.get("competition_end"), "%Y-%m-%d").date()

    with st.form("settings_form"):
        new_start = st.date_input("تاريخ بداية المسابقة", value=start)
        new_end = st.date_input("تاريخ نهاية المسابقة", value=end)
        title = st.text_input("عنوان المسابقة", value=settings.get("title", "فرسان الفجر"))
        ok = st.form_submit_button("حفظ الإعدادات", type="primary")
    if ok:
        if new_end < new_start:
            st.error("تاريخ النهاية يجب أن يكون بعد البداية.")
        else:
            settings["competition_start"] = new_start.strftime("%Y-%m-%d")
            settings["competition_end"] = new_end.strftime("%Y-%m-%d")
            settings["title"] = title.strip() or "فرسان الفجر"
            db.save_settings(settings)
            st.success("تم حفظ الإعدادات.")
            st.rerun()

    st.markdown("### حالة التخزين")
    status = get_status()
    st.write(f"- الوضع: **{status['mode']}**")
    st.write(f"- مجلد الكاش المحلي: `{status['cache_dir']}`")
    st.write(f"- Google Sheet ID: `{status.get('sheet_id') or '(غير مضبوط - تخزين محلي فقط)'}`")
    if status.get("error"):
        st.error(status["error"])
    else:
        st.success("لا توجد أخطاء مزامنة.")

    st.markdown("### ملاحظة الأمان")
    st.info("رابط المعلّم هو رابط سري (يحوي رمز token) ويمنح الوصول لمجموعة واحدة فقط. لحماية لوحة المدير عيّن ADMIN_PASSWORD في secrets.")
