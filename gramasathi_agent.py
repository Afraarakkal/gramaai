import os
import pandas as pd
from datetime import datetime
from dotenv import load_dotenv
import google.generativeai as genai
from rapidfuzz import fuzz, process

# ==============================
#  1️⃣ Setup
# ==============================
load_dotenv()
google_key = os.getenv("GOOGLE_API_KEY")

if not google_key:
    raise Exception("❌ GOOGLE_API_KEY not found in .env file. Please add your Gemini API key in .env")

genai.configure(api_key=google_key)
model = genai.GenerativeModel("gemini-1.5-flash")

complaint_file = "complaints.csv"
chat_log_file = "chat_log.csv"

# ==============================
#  2️⃣ Load Knowledge Base from CSV
# ==============================
try:
    kb_df = pd.read_csv("knowledge_base_clean.csv", encoding="utf-8")
    knowledge_base = dict(zip(kb_df["keyword"], kb_df["answer"]))
    print(f"✅ Knowledge base loaded with {len(knowledge_base)} entries.")
except Exception as e:
    print("⚠️ Error loading knowledge base:", e)
    knowledge_base = {}

# ==============================
#  3️⃣ Complaint Keywords
# ==============================
complaint_keywords = [
    "പരാതി", "വെള്ളം", "ജലം", "കുടിവെള്ളം",
    "വെള്ളം വരുന്നില്ല", "വെള്ളം കിട്ടുന്നില്ല", "വെള്ളമില്ല", "ജലം ഇല്ല",
    "vellam", "vellam illa", "jalam"
]

def is_complaint(text, threshold=80):
    """Check if user message is a complaint (fuzzy matching)"""
    text = text.lower().strip()
    for kw in complaint_keywords:
        score = fuzz.partial_ratio(kw, text)
        if score >= threshold:
            return True
    return False

def check_status(text):
    """Check if user is asking for complaint status"""
    text = text.lower().replace("-", "").replace(" ", "")
    for word in text.split():
        if word.upper().startswith("KWA"):
            return word.upper()
    return None

def fuzzy_kb_lookup(text, threshold=70):
    """Fuzzy search in knowledge base"""
    if not knowledge_base:
        return None
    best_match = process.extractOne(text, knowledge_base.keys(), scorer=fuzz.partial_ratio)
    if best_match and best_match[1] >= threshold:
        return knowledge_base[best_match[0]]
    return None

def log_chat(user_input, bot_reply):
    """Save all interactions to chat_log.csv"""
    log_entry = pd.DataFrame([{
        "DateTime": datetime.now(),
        "UserInput": user_input,
        "BotReply": bot_reply
    }])
    if os.path.exists(chat_log_file):
        log_entry.to_csv(chat_log_file, mode='a', header=False, index=False, encoding="utf-8")
    else:
        log_entry.to_csv(chat_log_file, index=False, encoding="utf-8")

print("✅ GramaSathi Agentic Version Started!\n")

# ==============================
#  4️⃣ Main Chat Loop
# ==============================
while True:
    user_input = input("ഉപയോക്താവ് ചോദിക്കുന്നു (അല്ലെങ്കിൽ 'exit' അടിക്കൂ): ")

    if user_input.lower() in ["exit", "quit", "bye"]:
        print("👋 ഗ്രാമസഖി: നന്ദി! വീണ്ടും കാണാം!")
        break

    bot_reply = ""

    # 0️⃣ Complaint status check
    complaint_id = check_status(user_input)
    if complaint_id:
        if os.path.exists(complaint_file):
            df = pd.read_csv(complaint_file)
            if complaint_id in df["ComplaintID"].values:
                bot_reply = f"📄 ഗ്രാമസഖി: പരാതി {complaint_id} നിലവിൽ Received (Pending)."
            else:
                bot_reply = f"⚠️ ഗ്രാമസഖി: പരാതി {complaint_id} കണ്ടെത്താനായില്ല."
        else:
            bot_reply = "⚠️ ഗ്രാമസഖി: Complaint records not found."
        print(bot_reply)
        log_chat(user_input, bot_reply)
        continue

    # 1️⃣ Complaint Handling
    if is_complaint(user_input):
        print("ഗ്രാമസഖി: നിങ്ങളുടെ പേര്, വീടിന്റെ നമ്പർ നൽകൂ.")
        name = input("പേര്: ")
        house = input("വീട് നമ്പർ: ")

        complaint_id = f"KWA{datetime.now().strftime('%H%M%S')}"

        new_complaint = pd.DataFrame([{
            "ComplaintID": complaint_id,
            "Name": name,
            "HouseNo": house,
            "Complaint": user_input,
            "DateTime": datetime.now(),
            "Status": "Received"
        }])

        if os.path.exists(complaint_file):
            new_complaint.to_csv(complaint_file, mode='a', header=False, index=False, encoding="utf-8")
        else:
            new_complaint.to_csv(complaint_file, index=False, encoding="utf-8")

        bot_reply = f"\n✅ ഗ്രാമസഖി: നിങ്ങളുടെ പരാതി സമർപ്പിച്ചു. പരാതി നമ്പർ: {complaint_id}\n"
        print(bot_reply)
        log_chat(user_input, bot_reply)
        continue

    # 2️⃣ Knowledge Base Lookup (fuzzy)
    answer_found = fuzzy_kb_lookup(user_input)
    if answer_found:
        bot_reply = f"\nഗ്രാമസഖി (പ്രാദേശിക വിവരം): {answer_found}\n"
        print(bot_reply)
        log_chat(user_input, bot_reply)
        continue

    # 3️⃣ AI Fallback using Gemini
    response = model.generate_content(
        f"നിങ്ങൾ ഗ്രാമസഖി, കേരള ഗ്രാമവാസികൾക്കുള്ള സൗഹൃദ AI സഹായി. "
        f"ഉപയോക്താവിന്റെ ചോദ്യം: {user_input}\n\n"
        f"മലയാളത്തിൽ സൗഹൃദപരമായി മറുപടി നൽകുക."
    )
    bot_reply = f"\nഗ്രാമസഖി (AI മറുപടി): {response.text}\n"
    print(bot_reply)
    log_chat(user_input, bot_reply)
