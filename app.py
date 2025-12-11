import streamlit as st
import google.generativeai as genai
from PIL import Image
import base64
import json
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from datetime import datetime

# Pobieranie kluczy z bezpiecznego schowka w chmurze (st.secrets)
GENAI_API_KEY = st.secrets["GOOGLE_API_KEY"]
genai.configure(api_key=GENAI_API_KEY)
folder_id = st.secrets["GOOGLE_DRIVE_FOLDER_ID"]

client = genai.configure(api_key=GENAI_API_KEY)

def get_drive_service():
    # Tworzenie poświadczeń z sekretów (zamiast pliku json)
    creds_dict = json.loads(st.secrets["GOOGLE_CREDENTIALS_JSON"])
    creds = service_account.Credentials.from_service_account_info(
        creds_dict, scopes=['https://www.googleapis.com/auth/drive.file'])
    return build('drive', 'v3', credentials=creds)

def upload_to_drive(file_bytes, filename, student_name):
    try:
        service = get_drive_service()
        file_metadata = {
            'name': f"{student_name}_{datetime.now().strftime('%Y-%m-%d_%H-%M')}.jpg",
            'parents': [folder_id]
        }
        
        # Zapis tymczasowy w pamięci RAM/buforze do wysyłki
        from io import BytesIO
        from googleapiclient.http import MediaIoBaseUpload
        
        fh = BytesIO(file_bytes)
        media = MediaIoBaseUpload(fh, mimetype='image/jpeg')
        
        file = service.files().create(
            body=file_metadata,
            media_body=media,
            fields='id'
        ).execute()
        return True, file.get('id')
    except Exception as e:
        return False, str(e)

# --- NOWA FUNKCJA ANALIZY (GEMINI) ---
def analyze_homework(image_bytes):
    """Analiza obrazu przez Google Gemini 1.5 Flash (szybki i tani/darmowy)"""
    
    # Gemini wymaga obiektu PIL Image, a nie base64
    image = Image.open(io.BytesIO(image_bytes))

    prompt = """
    Jesteś nauczycielem języka angielskiego. Sprawdź tę pracę domową ze zdjęcia.
    1. Przeanalizuj treść (pismo odręczne).
    2. Wypisz listę błędów i wyjaśnij po polsku dlaczego to jest błąd.
    3. Jeśli zadanie jest dobrze, pochwal.
    4. Wystaw ocenę procentową.
    Użyj formatowania Markdown.
    """

    model = genai.GenerativeModel('gemini-1.5-flash')
    response = model.generate_content([prompt, image])
    
    return response.text

# --- UI APLIKACJI ---
st.set_page_config(page_title="Homework Checker", page_icon="📚")
st.title("📚 Sprawdź swój angielski")

with st.form("homework_form"):
    name = st.text_input("Twoje imię i nazwisko")
    uploaded_file = st.file_uploader("Zdjęcie zadania", type=['jpg', 'png', 'jpeg'])
    submit = st.form_submit_button("Sprawdź zadanie")

if submit and uploaded_file and name:
    bytes_data = uploaded_file.getvalue()
    
    with st.spinner("Nauczyciel AI sprawdza Twoją pracę..."):
        # 1. Analiza AI
        try:
            feedback = analyze_homework(bytes_data)
            st.markdown("---")
            st.markdown(feedback)
        except Exception as e:
            st.error(f"Błąd AI: {e}")
            
        # 2. Upload na Drive (w tle)
        success, msg = upload_to_drive(bytes_data, uploaded_file.name, name)
        if success:
            st.caption(f"Kopia wysłana do nauczyciela (ID: {msg})")
        else:
            st.caption("Nie udało się zarchiwizować pracy, ale wynik jest powyżej.")