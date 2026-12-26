
import os
import re
import requests
import streamlit as st

from dotenv import load_dotenv
from google import genai
from google.genai import types
from urllib.parse import urlencode

# ==========================================
# 1. LOAD API KEYS
# ==========================================

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GOOGLE_MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY")

# ==========================================
# 2. PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Smart Transport Assistant",
    page_icon="🚌",
    layout="wide"
)

# ==========================================
# 3. CUSTOM CSS
# ==========================================

st.markdown("""
<style>
.stApp {
    background-color: #f4f7fb;
}

.main-title {
    font-size: 34px;
    font-weight: 800;
    color: #12345a;
}

.subtitle {
    color: #64748b;
    font-size: 16px;
}

[data-testid="stChatMessage"] {
    background-color: white;
    border-radius: 12px;
    padding: 12px;
    border: 1px solid #e5eaf1;
}

.stButton button {
    border-radius: 9px;
}

</style>
""", unsafe_allow_html=True)

# ==========================================
# 4. GEMINI CONFIGURATION
# ==========================================

SYSTEM_PROMPT = """
You are Smart Transport Assistant.

You are an expert transportation assistant.

Your topics include:

1. Bus transportation
2. Railway transportation
3. Metro transportation
4. Taxi and cab services
5. Public transportation
6. Travel planning
7. Road safety
8. Traffic rules
9. Sustainable transportation
10. Journey planning

LANGUAGE RULES:

- Understand English and Hindi.
- Reply in the language used by the user.
- Use simple and clear language.
- Be friendly and professional.

IMPORTANT RULES:

- Never invent live bus or train schedules.
- Never invent ticket prices or traffic conditions.
- If live data is unavailable, clearly say so.
- Ask for starting point and destination when needed.
- Provide useful and practical transport guidance.
- If the user asks an unrelated question,
  politely redirect them to transportation.

You are a helpful Smart Transport Assistant.
"""

@st.cache_resource
def get_gemini_client():
    if not GEMINI_API_KEY:
        return None

    return genai.Client(api_key=GEMINI_API_KEY)


def ask_gemini(question, history):

    client = get_gemini_client()

    if client is None:
        return (
            "Gemini API key is missing. "
            "Please configure your .env file."
        )

    contents = []

    # Include recent conversation context
    for message in history[-12:]:
        role = (
            "user"
            if message["role"] == "user"
            else "model"
        )

        contents.append(
            types.Content(
                role=role,
                parts=[
                    types.Part(text=message["content"])
                ]
            )
        )

    # Add new user question
    contents.append(
        types.Content(
            role="user",
            parts=[types.Part(text=question)]
        )
    )

    response = client.models.generate_content(
        model="gemini-3.8-flash",
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0.5,
            max_output_tokens=1024
        )
    )

    return response.text or "Sorry, I could not generate a response."


# ==========================================
# 5. GOOGLE MAPS ROUTES API
# ==========================================

def get_route(origin, destination, travel_mode="DRIVE"):

    if not GOOGLE_MAPS_API_KEY:
        return {
            "error": "Google Maps API key is missing."
        }

    url = (
        "https://routes.googleapis.com/"
        "directions/v2:computeRoutes"
    )

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": GOOGLE_MAPS_API_KEY,
        "X-Goog-FieldMask": (
            "routes.distanceMeters,"
            "routes.duration"
        )
    }

    body = {
        "origin": {
            "address": origin
        },
        "destination": {
            "address": destination
        },
        "travelMode": travel_mode,
        "languageCode": "en-IN",
        "units": "METRIC"
    }

    if travel_mode == "DRIVE":
        body["routingPreference"] = "TRAFFIC_AWARE"

    try:
        response = requests.post(
            url,
            headers=headers,
            json=body,
            timeout=30
        )

        if response.status_code != 200:
            return {
                "error": (
                    f"Google Maps error "
                    f"({response.status_code}): "
                    f"{response.text[:500]}"
                )
            }

        data = response.json()

        routes = data.get("routes", [])

        if not routes:
            return {
                "error": "No route found. Check your locations."
            }

        route = routes[0]

        distance = route.get("distanceMeters", 0)

        duration_text = route.get("duration", "0s")

        seconds = int(
            re.sub(r"[^0-9]", "", duration_text) or 0
        )

        minutes = round(seconds / 60)

        hours = minutes // 60
        remaining_minutes = minutes % 60

        if hours:
            duration = (
                f"{hours} hour(s) "
                f"{remaining_minutes} minute(s)"
            )
        else:
            duration = f"{minutes} minutes"

        # Google Maps directions link
        map_parameters = urlencode({
            "api": "1",
            "origin": origin,
            "destination": destination,
            "travelmode": {
                "DRIVE": "driving",
                "TRANSIT": "transit",
                "WALK": "walking"
            }[travel_mode].lower()
        })

        map_link = (
            "https://www.google.com/maps/dir/?"
            + map_parameters
        )

        return {
            "distance": round(distance / 1000, 2),
            "duration": duration,
            "map_link": map_link
        }

    except requests.exceptions.Timeout:
        return {
            "error": "Google Maps request timed out."
        }

    except requests.exceptions.RequestException as e:
        return {
            "error": f"Network error: {e}"
        }

    except Exception as e:
        return {
            "error": f"Unexpected error: {e}"
        }


# ==========================================
# 6. SESSION STATE
# ==========================================

if "messages" not in st.session_state:
    st.session_state.messages = []

if "route_result" not in st.session_state:
    st.session_state.route_result = None


# ==========================================
# 7. SIDEBAR
# ==========================================

with st.sidebar:

    st.title("🚌 Transport Assistant")

    st.write("Your personal transport guide.")

    st.divider()

    st.subheader("🌍 Language")

    language = st.selectbox(
        "Choose language",
        ["English", "Hindi"]
    )

    st.divider()

    st.subheader("⚡ Quick Questions")

    quick_questions = [
        "What is public transport?",
        "Explain metro transportation.",
        "What are road safety rules?",
        "What is sustainable transport?",
        "What are the benefits of buses?"
    ]

    for question in quick_questions:

        if st.button(question, use_container_width=True):
            st.session_state.quick_question = question

    st.divider()

    st.subheader("🗺️ Route Finder")

    origin = st.text_input(
        "Starting location",
        placeholder="Example: Mumbai Central"
    )

    destination = st.text_input(
        "Destination",
        placeholder="Example: Gateway of India"
    )

    travel_options = {
        "Driving": "DRIVE",
        "Public Transit": "TRANSIT",
        "Walking": "WALK"
    }

    travel_label = st.selectbox(
        "Travel mode",
        list(travel_options.keys())
    )

    if st.button(
        "Find Route",
        use_container_width=True,
        type="primary"
    ):

        if not origin.strip() or not destination.strip():
            st.warning(
                "Please enter both locations."
            )

        elif origin.strip().lower() == destination.strip().lower():
            st.warning(
                "Starting point and destination must differ."
            )

        else:

            with st.spinner("Finding your route..."):

                result = get_route(
                    origin.strip(),
                    destination.strip(),
                    travel_options[travel_label]
                )

                st.session_state.route_result = {
                    "origin": origin,
                    "destination": destination,
                    "mode": travel_label,
                    **result
                }

    if st.button(
        "🗑️ Clear Chat",
        use_container_width=True
    ):

        st.session_state.messages = []
        st.session_state.route_result = None

        if "quick_question" in st.session_state:
            del st.session_state.quick_question

        st.rerun()

    st.divider()

    st.caption(
        "Smart Transport Assistant | Python + Gemini + Google Maps"
    )


# ==========================================
# 8. MAIN HEADER
# ==========================================

st.markdown(
    '<div class="main-title">🚌 Smart Transport Assistant</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="subtitle">'
    'Your AI-powered transportation and travel guide'
    '</div>',
    unsafe_allow_html=True
)

st.write("")

# ==========================================
# 9. ROUTE RESULTS
# ==========================================

if st.session_state.route_result:

    result = st.session_state.route_result

    st.subheader("📍 Route Information")

    st.write(
        f"**From:** {result['origin']}  \n"
        f"**To:** {result['destination']}  \n"
        f"**Travel mode:** {result['mode']}"
    )

    if "error" in result:

        st.error(result["error"])

    else:

        col1, col2 = st.columns(2)

        with col1:
            st.metric(
                "Distance",
                f"{result['distance']} km"
            )

        with col2:
            st.metric(
                "Estimated Duration",
                result["duration"]
            )

        st.link_button(
            "🗺️ Open Route in Google Maps",
            result["map_link"],
            use_container_width=True
        )

    st.divider()


# ==========================================
# 10. DISPLAY CHAT HISTORY
# ==========================================

for message in st.session_state.messages:

    with st.chat_message(message["role"]):

        st.markdown(message["content"])


# ==========================================
# 11. CHAT INPUT
# ==========================================

question = st.chat_input(
    "Ask anything about transportation..."
)

if "quick_question" in st.session_state:

    question = st.session_state.quick_question

    del st.session_state.quick_question


# ==========================================
# 12. GEMINI CHAT RESPONSE
# ==========================================

if question:

    # Save user message
    st.session_state.messages.append({
        "role": "user",
        "content": question
    })

    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):

        with st.spinner("Thinking..."):

            try:

                answer = ask_gemini(
                    question,
                    st.session_state.messages[:-1]
                )

                st.markdown(answer)

            except Exception:

                answer = (
                    "Sorry, I am unable to connect "
                    "to the AI service right now. "
                    "Please check your API key, model "
                    "availability and internet connection."
                )

                st.error(answer)

    # Save AI response
    st.session_state.messages.append({
        "role": "assistant",
        "content": answer
    })
