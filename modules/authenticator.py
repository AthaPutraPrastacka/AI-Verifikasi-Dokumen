# modules/authenticator.py
import streamlit as st
from modules.database_handler import verify_user # <-- Ganti import

# Ganti fungsi check_login
def check_login(username, password):
    """Memanggil verifikasi dari database."""
    return verify_user(username, password)

# Fungsi authenticated_prosedur tidak perlu diubah sama sekali!
# Ia akan secara otomatis menggunakan fungsi check_login yang baru.
def authenticated_prosedur():
    if 'authenticated' not in st.session_state:
        st.session_state.authenticated = False
    if 'username' not in st.session_state:
        st.session_state.username = ""

    if not st.session_state.authenticated:
        st.sidebar.title("🔐 Login")
        with st.sidebar.form("login_form"):
            username = st.text_input("Username", key="login_username")
            password = st.text_input("Password", type="password", key="login_password")
            submitted = st.form_submit_button("Login")

            if submitted:
                if check_login(username, password):
                    st.session_state.authenticated = True
                    st.session_state.username = username
                    st.rerun()
                else:
                    st.sidebar.error("Username atau password salah!")
        st.info("Silakan login melalui form di sidebar untuk mengakses aplikasi.")
        return False
    else:
        st.sidebar.success(f"Anda masuk sebagai **{st.session_state.username}**")
        if st.sidebar.button("Logout", type="primary"):
            st.session_state.authenticated = False
            st.session_state.username = ""
            st.rerun()
        return True