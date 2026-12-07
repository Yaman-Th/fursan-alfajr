import streamlit as st

from config import APP_TITLE, APP_ICON
from ui_teacher import get_teacher_context, render_teacher_page
from ui_admin import render_admin


st.set_page_config(page_title=APP_TITLE, page_icon=APP_ICON, layout="wide")


def main():
    ctx = get_teacher_context()
    if ctx is not None:
        if ctx.get("error"):
            st.title(f"{APP_ICON} {APP_TITLE}")
            st.error(ctx["error"])
            st.info("اطلب من المدير إرسال الرابط الصحيح لمجموعتك.")
            return
        render_teacher_page(ctx)
        return

    # Default: admin dashboard (password protected)
    render_admin()


if __name__ == "__main__":
    main()
