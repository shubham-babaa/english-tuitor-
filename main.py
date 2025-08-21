import streamlit as st
import tempfile
import speech_recognition as sr
from gtts import gTTS
from audio_recorder_streamlit import audio_recorder
from openai import OpenAI
import os
from dotenv import load_dotenv
import random
import base64

# ----------------------------
# 🔑 Load API Key
# ----------------------------
load_dotenv()
api_key = os.getenv("OPENAI_API_KEY")
endpoint = os.getenv("ENDPOINT")

client = OpenAI(api_key=api_key, base_url=endpoint)

# ----------------------------
# 🎯 CONFIG
# ----------------------------
st.set_page_config(page_title="🎙️ SpeakGenie Tutor", page_icon="🎙️", layout="wide")

st.title("🎙️ SpeakGenie - AI English Tutor")
st.write("Talk to your friendly AI tutor. Practice grammar, roleplay conversations, and get feedback!")

# ----------------------------
# MODE SELECTION
# ----------------------------
mode = st.radio("Choose Learning Mode:", ["📘 Lesson Mode", "🎭 Roleplay Mode"])

# Roleplay scenarios
scenario = None
if mode == "🎭 Roleplay Mode":
    scenario = st.selectbox(
        "Pick a roleplay scenario:",
        ["🏫 At School", "🛒 At the Store", "👨‍👩‍👧 At Home"]
    )

# ----------------------------
# SESSION STATE INIT
# ----------------------------
if "chat" not in st.session_state:
    st.session_state.chat = [
        {"role": "assistant", "content": "Hello! 👋 I’m Genie, your English tutor. Ask me anything!"}
    ]
if "last_mode" not in st.session_state:
    st.session_state.last_mode = mode
if "last_scenario" not in st.session_state:
    st.session_state.last_scenario = scenario

# ----------------------------
# RESET CHAT ON MODE/SCENARIO CHANGE
# ----------------------------
if mode != st.session_state.last_mode:
    if mode == "📘 Lesson Mode":
        st.session_state.chat = [
            {"role": "assistant", "content": "Welcome to Lesson Mode 📘. Ask me any English question!"}
        ]
    else:  # 🎭 Roleplay Mode
        st.session_state.chat = [
            {"role": "assistant", "content": "Welcome to Roleplay Mode 🎭. Pick a scenario to begin!"}
        ]
    st.session_state.last_mode = mode
    st.session_state.last_scenario = None

elif mode == "🎭 Roleplay Mode" and scenario != st.session_state.last_scenario and scenario:
    st.session_state.chat = [
        {"role": "assistant", "content": f"Welcome to roleplay: **{scenario}** 🎭. Let's practice together!"}
    ]
    st.session_state.last_scenario = scenario

# ----------------------------
# RESET BUTTON
# ----------------------------
if st.button("🔄 Reset Conversation"):
    if mode == "📘 Lesson Mode":
        st.session_state.chat = [
            {"role": "assistant", "content": "Conversation reset! 📘 Let's continue with a new lesson."}
        ]
    elif mode == "🎭 Roleplay Mode" and scenario:
        st.session_state.chat = [
            {"role": "assistant", "content": f"Conversation reset! 🎭 Starting fresh in **{scenario}**."}
        ]

# ----------------------------
# DISPLAY CHAT
# ----------------------------
for msg in st.session_state.chat:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# ----------------------------
# AUDIO INPUT
# ----------------------------
st.header("🎤 Speak to Genie")
audio_bytes = audio_recorder(
    text="Click to Record", 
    recording_color="#e74c3c", 
    neutral_color="#2ecc71"
)

user_input = None

if audio_bytes:
    st.audio(audio_bytes, format="audio/wav")

    # Save temporary WAV file
    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as f:
        f.write(audio_bytes)
        temp_path = f.name

    if os.path.getsize(temp_path) < 3000:
        st.warning("⚠️ Recording too short. Please speak for at least 2–3 seconds.")
    else:
        recognizer = sr.Recognizer()
        with sr.AudioFile(temp_path) as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
            audio_data = recognizer.record(source)

            try:
                user_input = recognizer.recognize_google(audio_data)
                st.success("✅ Transcription successful!")
                st.write(f"📝 You said: **{user_input}**")

            except sr.UnknownValueError:
                st.error("❌ Could not understand the audio.")
            except sr.RequestError:
                st.error("⚠️ Google Speech Recognition service error.")

# ----------------------------
# TEXT INPUT (Fallback if no audio)
# ----------------------------
if not user_input:
    user_input = st.chat_input("💬 Or type your question here...")

# ----------------------------
# AI RESPONSE
# ----------------------------
if user_input:
    st.session_state.chat.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    # Build system prompt
    system_prompt = (
        "You are Genie, a fun and friendly English tutor for kids aged 6–16. "
        "Always explain concepts simply, encourage practice, and stay positive."
    )
    if mode == "🎭 Roleplay Mode" and scenario:
        system_prompt += f" Right now you are roleplaying with the student in the scenario: {scenario}. " \
                         f"Stay in character and make it feel like a real conversation."

    with st.spinner("🤖 Genie is thinking..."):
        try:
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    *st.session_state.chat
                ],
                max_tokens=200,
            )
            answer = response.choices[0].message.content.strip()
        except Exception as e:
            answer = f"⚠️ Error: {e}"

    # Add encouraging emoji feedback randomly
    feedback = random.choice([
        "🌟 Great job!", 
        "✅ Keep it up!", 
        "👏 Excellent effort!", 
        "🔥 You’re improving fast!"
    ])
    answer = f"{answer}\n\n{feedback}"

    st.session_state.chat.append({"role": "assistant", "content": answer})
    with st.chat_message("assistant"):
        st.markdown(answer)

    # ----------------------------
    # TEXT TO SPEECH (Auto-play)
    # ----------------------------
try:
    tts = gTTS(text=answer, lang="en")
    tts.save("reply.mp3")
    with open("reply.mp3", "rb") as f:
        audio_base64 = base64.b64encode(f.read()).decode()
    audio_html = f"""
        <audio autoplay>
            <source src="data:audio/mp3;base64,{audio_base64}" type="audio/mp3">
        </audio>
    """
    st.markdown(audio_html, unsafe_allow_html=True)
except Exception as e:
    st.error(f"TTS failed: {e}")
