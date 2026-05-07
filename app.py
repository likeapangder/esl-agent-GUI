import os
import sys
import streamlit as st
from pathlib import Path
from datetime import datetime

# Add the current directory to sys.path so we can import our modules
current_dir = Path(__file__).parent
sys.path.insert(0, str(current_dir))

from data_manager import DataManager
from agent_logic import ESLAgent

# Initialize components
@st.cache_resource
def get_data_manager():
    base_dir = Path(__file__).parent
    return DataManager(students_dir=str(base_dir / "students"), plans_dir=str(base_dir / "plans"))

@st.cache_resource(show_spinner=False)
def get_agent():
    # Make sure we re-instantiate if the class definition changes during dev
    import importlib
    import agent_logic
    importlib.reload(agent_logic)
    from agent_logic import ESLAgent

    anthropic_key = os.environ.get("ANTHROPIC_API_KEY")
    google_key = os.environ.get("GOOGLE_API_KEY")

    if anthropic_key:
        return ESLAgent(api_key=anthropic_key, provider="anthropic")
    elif google_key:
        return ESLAgent(api_key=google_key, provider="google")
    else:
        st.error("Error: Neither ANTHROPIC_API_KEY nor GOOGLE_API_KEY environment variables are set.")
        st.stop()

# Initialize session state
if 'messages' not in st.session_state:
    st.session_state.messages = []
if 'current_student' not in st.session_state:
    st.session_state.current_student = None

# Streamlit App Configuration
st.set_page_config(page_title="Personalized ESL Agent", page_icon="🎓", layout="wide")

data_manager = get_data_manager()
agent = get_agent()

# --- Sidebar ---
with st.sidebar:
    st.title("🎓 ESL Agent Pro")

    # Student Selection
    students = data_manager.list_students()

    if not students:
        st.warning("No students found. Please create a student profile first.")
    else:
        # Determine index for selectbox based on current_student
        index = 0
        if st.session_state.current_student in students:
            index = students.index(st.session_state.current_student)

        selected_student = st.selectbox("Select Student:", students, index=index)

        # If student changed, reset chat and load new profile
        if selected_student != st.session_state.current_student:
            st.session_state.current_student = selected_student
            st.session_state.messages = []

            # Re-initialize agent chat
            agent.start_chat(selected_student)

            # Do NOT trigger initial profile load automatically to prevent blocking errors.
            # Instead, we just let the user initiate the chat when they are ready.

    st.divider()

    # Navigation
    # Removed radio button navigation, will use tabs in the main area instead.

# --- Main Area ---

if not st.session_state.current_student:
    st.info("👈 Please select or create a student profile in the sidebar to begin.")
else:
    # Explicitly clear any old views/layouts to force streamlit to rerender the tabs
    st.write(f"### Currently active student: {st.session_state.current_student}")

    # Top level tabs
    tab1, tab2, tab3 = st.tabs(["📚 Lesson Planning", "🎬 Lesson Summary", "👤 Student Profile Management"])

    with tab1:
        st.header(f"Lesson Planning: {st.session_state.current_student}")

        # PDF Upload Section
        with st.expander("📄 Upload Material (PDF)", expanded=False):
            st.info("Upload an Ellii worksheet or other material to generate a tailored lesson plan based on the student's profile.")
            uploaded_pdf = st.file_uploader("Upload Worksheet PDF", type=['pdf'])

            if uploaded_pdf and st.button("Generate Initial Plan from PDF"):
                with st.spinner("Extracting text and generating plan..."):
                    try:
                        import PyPDF2
                        pdf_reader = PyPDF2.PdfReader(uploaded_pdf)
                        pdf_text = "".join(page.extract_text() for page in pdf_reader.pages)

                        # Fetch profile
                        profile = data_manager.get_student_profile(st.session_state.current_student)
                        profile_text = f"Basic Info:\n{profile.get('basic_info', '')}\n\nProgress Summary:\n{profile.get('progress_summary', '')}"

                        # Construct prompt
                        agent.load_system_prompt("prep")
                        prep_prompt = f"Using this student profile:\n\n{profile_text}\n\nAnd this PDF content:\n\n{pdf_text}\n\nPlease generate an initial lesson plan. We will refine it in the chat."

                        st.session_state.messages.append({"role": "user", "content": f"Uploaded PDF: {uploaded_pdf.name}"})
                        response = agent.chat(prep_prompt, data_manager)
                        st.session_state.messages.append({"role": "assistant", "content": response})
                        st.rerun() # Refresh to show new message
                    except Exception as e:
                        st.error(f"Error processing PDF: {e}")

        # Finalize Button
        col1, col2 = st.columns([8, 2])
        with col2:
            if st.button("Finalize & Save Plan", type="primary", use_container_width=True):
                with st.spinner("Compiling and saving..."):
                    response = agent.chat("SYSTEM COMMAND: Compile everything we just discussed into the final 4-part Markdown format, and execute the save_lesson_plan tool.", data_manager)
                    st.session_state.messages.append({"role": "assistant", "content": response})
                    st.success("Plan saved successfully!")

        # Display Chat History
        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])

        # Chat Input
        if prompt := st.chat_input("Type your message here..."):
            # Display user message
            st.session_state.messages.append({"role": "user", "content": prompt})
            with st.chat_message("user"):
                st.markdown(prompt)

            # Display assistant response
            with st.chat_message("assistant"):
                with st.spinner("Thinking..."):
                    response = agent.chat(prompt, data_manager)
                    st.markdown(response)
                    st.session_state.messages.append({"role": "assistant", "content": response})

    with tab2:
        st.header("Lesson Summary")
        st.info("Upload a lesson recording to transcribe, draft a summary email, and automatically log the lesson.")

        # Explicit student selection to prevent accidental logging to the wrong profile
        all_students = data_manager.list_students()
        default_idx = all_students.index(st.session_state.current_student) if st.session_state.current_student in all_students else 0
        target_student = st.selectbox("Confirm Student for this Summary:", all_students, index=default_idx, key="summary_student_selector")

        uploaded_media = st.file_uploader("Upload Lesson Recording", type=['mp4', 'mp3', 'm4a', 'wav'])

        if uploaded_media and st.button("Transcribe & Summarize", type="primary"):
            with st.spinner("Processing audio... (This may take a while)"):
                st.warning("Transcription integration placeholder. In a full deployment, faster-whisper would run here.")
                # Placeholder for Whisper transcription
                dummy_transcript = "This is a placeholder transcript. The student did well but needs to practice past tense verbs. We discussed travel."

                st.success("Transcription complete!")

                with st.spinner("Drafting email and extracting notes..."):
                    agent.load_system_prompt("summary")
                    summary_prompt = f"Draft a post-class summary email for {target_student} based on this transcript:\n\n{dummy_transcript}\n\nAlso provide a brief 1-sentence summary of what was taught."
                    email_draft = agent.chat(summary_prompt, data_manager)

                    st.markdown("### Email Draft")
                    st.text_area("Review Email", value=email_draft, height=300)

                    import urllib.parse
                    # Create a mailto link with the email body
                    subject = urllib.parse.quote(f"ESL Lesson Summary - {target_student}")
                    body = urllib.parse.quote(email_draft)
                    mailto_url = f"mailto:?subject={subject}&body={body}"

                    st.link_button("Open in Gmail (or Default Email Client)", mailto_url, type="primary")

                    # Log to profile automatically
                    data_manager.add_lesson_log(target_student, "Auto-Summarized Lesson", "Extracted from transcript. Student practiced past tense verbs.")
                    st.success(f"Automatically logged to {target_student}'s profile!")

    with tab3:
        st.header(f"Profile & History: {st.session_state.current_student}")
        profile = data_manager.get_student_profile(st.session_state.current_student)

        if profile:
            with st.form("profile_form"):
                st.subheader("Basic Information")
                basic_info = st.text_area("Basic Info (Markdown)", value=profile.get('basic_info', ''), height=150)

                st.subheader("Progress Summary")
                progress = st.text_area("Progress (Markdown)", value=profile.get('progress_summary', ''), height=150)

                submitted = st.form_submit_button("Save Changes")
                if submitted:
                    updated_profile = profile.copy()
                    updated_profile.update({
                        "basic_info": basic_info,
                        "progress_summary": progress
                    })
                    if data_manager.save_student_profile(updated_profile):
                        st.success("Profile updated successfully!")
                    else:
                        st.error("Failed to update profile.")

            st.divider()
            st.subheader("Lesson History")

            # Manual Entry form
            with st.expander("➕ Log New Lesson Manually"):
                with st.form("log_form"):
                    topic = st.text_input("Topic Taught")
                    notes = st.text_area("Student Performance Notes")
                    submitted_log = st.form_submit_button("Submit Log")

                    if submitted_log:
                        if topic and notes:
                            if data_manager.add_lesson_log(st.session_state.current_student, topic, notes):
                                st.success("Lesson logged successfully!")
                                st.rerun()
                            else:
                                st.error("Failed to log lesson.")
                        else:
                            st.warning("Please fill in all fields.")

            # Display history
            if 'lesson_history' in profile and profile['lesson_history']:
                for log in profile['lesson_history']:
                    st.markdown(f"**{log.get('date', 'Unknown Date')} - {log.get('topic', 'No Topic')}**")
                    st.markdown(f"{log.get('notes', '')}")
                    st.markdown("---")
            elif 'lesson_history_raw' in profile and profile['lesson_history_raw']:
                 st.markdown(profile['lesson_history_raw'])
            else:
                st.info("No lesson history found for this student.")
        else:
            st.error("Could not load profile.")