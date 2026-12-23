"""
BP Chatbot Brain
================
Pure rule-based NLP — no external API, no dependencies beyond the stdlib.
Matches the customer's message to an intent using keyword/phrase scoring,
then renders a reply.  Returns structured JSON consumed by the front-end.
"""

import re
from dataclasses import dataclass, field
from typing import Optional


# ── quick-reply button definition ──────────────────────────────────────────
@dataclass
class QuickReply:
    label: str
    payload: str          # sent back as the next user message


# ── a single bot response ──────────────────────────────────────────────────
@dataclass
class BotResponse:
    text: str
    quick_replies: list[QuickReply] = field(default_factory=list)
    action: Optional[str] = None   # "open_support" | "open_track" | "open_plans"


# ── intents ────────────────────────────────────────────────────────────────
# Each intent: (name, keyword_groups, reply_fn_name)
# keyword_groups: list of lists – at least one word from each group must match
# for the intent to fire.  Empty inner list = wildcard (always matches).
INTENTS = [
    # greetings
    {
        "name": "greeting",
        "patterns": [
            r"\b(hi|hello|hey|good\s*(morning|afternoon|evening)|howdy|greetings|sup|hiya)\b"
        ],
        "reply": "greeting",
    },
    # farewell
    {
        "name": "farewell",
        "patterns": [r"\b(bye|goodbye|see\s*you|take\s*care|later|ciao|cheerio)\b"],
        "reply": "farewell",
    },
    # thanks
    {
        "name": "thanks",
        "patterns": [r"\b(thank(s|you)?|thx|appreciate|great\s*help|helpful)\b"],
        "reply": "thanks",
    },
    # plans / pricing
    {
        "name": "plans",
        "patterns": [r"\b(plans?|packages?|prices?|pricing|costs?|how\s*much|rates?|monthly|gbps|mbps|speeds?|bandwidth|data|fibre|fiber|broadband|internet|offer\w*|subscri\w*)"],
        "reply": "plans",
    },
    # coverage / availability
    {
        "name": "coverage",
        "patterns": [r"\b(coverage|covered|cover|areas?|availab\w*|locations?|located|where|my\s*(area|location|address)|do\s*you\s*(serve|cover|reach)|region|zone|barangay|brgy|palayan|bongabon|nueva\s*ecija)"],
        "reply": "coverage",
    },
    # repair / technical
    {
        "name": "repair",
        "patterns": [r"\b(repair|fix|broken|not\s*working|slow|disconnect(ed|ing)?|drop(ping)?|outage|down|no\s*internet|no\s*signal|problem|issue|fault|technical|techni|troubleshoot)\b"],
        "reply": "repair",
    },
    # complaint
    {
        "name": "complaint",
        "patterns": [r"\b(complain|complaint|unhappy|dissatisfied|terrible|horrible|bad\s*service|poor|refund|disappointed|angry|frustrated)\b"],
        "reply": "complaint",
    },
    # billing / payment
    {
        "name": "billing",
        "patterns": [r"\b(bill|billing|payment|pay|invoice|charge|overcharged|receipt|statement|due|balance|renew|subscription)\b"],
        "reply": "billing",
    },
    # track ticket
    {
        "name": "track",
        "patterns": [r"\b(track|status|follow\s*(up)?|reference|ref\s*(number)?|my\s*(ticket|request|case)|check\s*(my|on|the))\b"],
        "reply": "track",
    },
    # contact / talk to human
    {
        "name": "human",
        "patterns": [r"\b(human|agent|staff|person|representative|rep|operator|talk\s*to|speak\s*to|real\s*person|live\s*(chat|support)|escalate)\b"],
        "reply": "human",
    },
    # installation
    {
        "name": "installation",
        "patterns": [r"\b(install(ation)?|set\s*up|setup|connect|new\s*(connection|customer|subscriber)|sign\s*up|get\s*connected|onboard)\b"],
        "reply": "installation",
    },
    # hours / open
    {
        "name": "hours",
        "patterns": [r"\b(hours?|open|close|time|when|office|working\s*hours?|business\s*hours?)"],
        "reply": "hours",
    },
    # about BP
    {
        "name": "about",
        "patterns": [r"\b(who\s*(are\s*you|is\s*bp)|about\s*(bp|you|the\s*company)|company|founded|established|history|background)\b"],
        "reply": "about",
    },
    # router / equipment
    {
        "name": "equipment",
        "patterns": [r"\b(router|modem|equipment|device|box|cable|wire|hardware|rent|own)\b"],
        "reply": "equipment",
    },
    # upgrade / change plan
    {
        "name": "upgrade",
        "patterns": [r"\b(upgrade|downgrade|change\s*(my\s*)?plan|switch\s*(plan)?|better\s*plan|faster)\b"],
        "reply": "upgrade",
    },
    # number of tickets question
    {
        "name": "submit_ticket",
        "patterns": [r"\b(submit|open|create|raise|log|new)\b", r"\b(ticket|request|case|support|inquiry|enquiry|complaint|repair)\b"],
        "reply": "submit_ticket",
    },
    # catch-all (must be last)
    {
        "name": "fallback",
        "patterns": [],
        "reply": "fallback",
    },
]


MENU_QR = [
    QuickReply("📶 View Plans",        "What internet plans do you offer?"),
    QuickReply("🔧 Report Issue",      "I have a technical problem"),
    QuickReply("📬 Submit Request",    "I want to submit a support request"),
    QuickReply("🔍 Track My Ticket",   "How do I track my ticket?"),
    QuickReply("📞 Contact Support",   "I want to speak to a person"),
]

PLAN_QR = [
    QuickReply("📶 See All Plans",     "Show me all plans"),
    QuickReply("💡 Which Plan?",       "Help me choose a plan"),
    QuickReply("📬 Get a Plan",        "I want to sign up for a plan"),
]

SUPPORT_QR = [
    QuickReply("📬 Submit Request",    "I want to submit a support request"),
    QuickReply("🔍 Track Ticket",      "How do I track my ticket?"),
    QuickReply("🏠 Main Menu",         "menu"),
]


def _replies(db_plans=None) -> dict[str, BotResponse]:
    plan_lines = ""
    if db_plans:
        for p in db_plans:
            plan_lines += f"\n• **{p.name}** — {p.speed} @ ₱{p.price:,.0f}/mo"
    else:
        plan_lines = (
            "\n• **Plan 999**  — 200 Mbps @ ₱999/mo"
            "\n• **Plan 1399** — 250 Mbps @ ₱1,399/mo"
            "\n• **Plan 1599** — 300 Mbps @ ₱1,599/mo"
            "\n• **Plan 1799** — 350 Mbps @ ₱1,799/mo"
            "\n• **Plan 1999** — 400 Mbps @ ₱1,999/mo"
            "\n• **Plan 2499** — 500 Mbps @ ₱2,499/mo"
        )

    return {
        "greeting": BotResponse(
            "👋 Hi there! I'm **BP**, your virtual assistant from BP Network ICT Corporation.\n\n"
            "How can I help you today?",
            quick_replies=MENU_QR,
        ),
        "farewell": BotResponse(
            "👋 Thanks for chatting with BP Network! Have a great day.\n"
            "Feel free to come back if you need anything. 😊"
        ),
        "thanks": BotResponse(
            "You're very welcome! 😊 Is there anything else I can help you with?",
            quick_replies=MENU_QR,
        ),
        "plans": BotResponse(
            f"📶 Here are our current internet plans:{plan_lines}\n\n"
            "All plans include unlimited data, free installation, and 24/7 support.\n"
            "Would you like more details or help choosing?",
            quick_replies=PLAN_QR,
            action="open_plans",
        ),
        "coverage": BotResponse(
            "📍 BP Network ICT Corporation currently serves **Bongabon**, **Palayan City**, and surrounding barangays in Nueva Ecija.\n\n"
            "To check if we cover your specific address, please submit an **inquiry** with your complete address "
            "and our team will confirm coverage within 24 hours.",
            quick_replies=[
                QuickReply("📬 Submit Inquiry",  "I want to submit a support request"),
                QuickReply("📞 Call Us",         "I want to speak to a person"),
                QuickReply("🏠 Main Menu",        "menu"),
            ],
            action="open_support",
        ),
        "repair": BotResponse(
            "🔧 Sorry to hear you're having trouble! Let's get that sorted.\n\n"
            "**Quick checks before logging a repair:**\n"
            "1. Restart your router (unplug for 30 seconds)\n"
            "2. Check all cables are firmly connected\n"
            "3. Try connecting a different device\n\n"
            "Still not working? Submit a **repair request** and a technician will be assigned to you.",
            quick_replies=[
                QuickReply("🔧 Submit Repair",   "I want to submit a support request"),
                QuickReply("🔍 Track Ticket",    "How do I track my ticket?"),
                QuickReply("🏠 Main Menu",        "menu"),
            ],
            action="open_support",
        ),
        "complaint": BotResponse(
            "😔 We're sorry to hear you're not satisfied. Your feedback matters to us.\n\n"
            "Please submit a **complaint ticket** and a senior member of our team will "
            "personally follow up with you within 48 hours.",
            quick_replies=[
                QuickReply("⚠️ Submit Complaint", "I want to submit a support request"),
                QuickReply("📞 Speak to Someone", "I want to speak to a person"),
                QuickReply("🏠 Main Menu",         "menu"),
            ],
            action="open_support",
        ),
        "billing": BotResponse(
            "💳 For billing and payment queries:\n\n"
            "• Payment is due on your monthly billing date\n"
            "• All payments are made **in person at our branch office**\n"
            "• 📍 Visit us at the **Bongabon-Palayan City Branch** during office hours\n"
            "• For billing disputes or change of billing date, please submit a request or visit us directly\n\n"
            "Need help with a specific billing issue?",
            quick_replies=[
                QuickReply("📬 Billing Request",  "I want to submit a support request"),
                QuickReply("📞 Speak to Someone", "I want to speak to a person"),
                QuickReply("🏠 Main Menu",         "menu"),
            ],
        ),
        "track": BotResponse(
            "🔍 You can track your ticket anytime using your **reference number** and **email address**.\n\n"
            "Your reference looks like: `BP-XXXXXXXX`\n\n"
            "Click the button below to go to the tracking page.",
            quick_replies=[
                QuickReply("🔍 Track My Ticket",  "open_track"),
                QuickReply("❓ Lost Reference?",   "I lost my ticket reference number"),
                QuickReply("🏠 Main Menu",          "menu"),
            ],
            action="open_track",
        ),
        "human": BotResponse(
            "👤 Of course! You can reach our support team through:\n\n"
            "• 📧 **Email:** support@bpnetwork.com\n"
            "• 📞 **Phone:** +63 919 670 5951\n"
            "• 📍 **Branch:** Bongabon-Palayan City, Nueva Ecija\n"
            "• 🕐 **Hours:** Monday – Saturday, 8am – 6pm\n\n"
            "Or submit a ticket and a staff member will respond directly.",
            quick_replies=[
                QuickReply("📬 Submit Request",   "I want to submit a support request"),
                QuickReply("🏠 Main Menu",         "menu"),
            ],
        ),
        "installation": BotResponse(
            "🔌 Getting connected with BP Network is easy!\n\n"
            "1. Choose your preferred plan\n"
            "2. Submit an **inquiry** with your address\n"
            "3. Our team will confirm coverage and schedule a free installation\n"
            "4. A technician visits and sets everything up — usually within 3–5 working days\n\n"
            "Ready to get started?",
            quick_replies=[
                QuickReply("📶 View Plans",        "What internet plans do you offer?"),
                QuickReply("📬 Submit Inquiry",    "I want to submit a support request"),
                QuickReply("🏠 Main Menu",          "menu"),
            ],
            action="open_support",
        ),
        "hours": BotResponse(
            "🕐 **BP Network Office Hours (Bongabon-Palayan City Branch):**\n\n"
            "• Monday – Friday: **8:00am – 6:00pm**\n"
            "• Saturday: **8:00am – 5:00pm**\n"
            "• Sunday & Public Holidays: **Closed**\n\n"
            "Outside office hours? Submit a ticket and we'll reply first thing in the morning!",
            quick_replies=SUPPORT_QR,
        ),
        "about": BotResponse(
            "🏢 **BP Network ICT Corporation** was established in **2024** with the mission to "
            "deliver fast, reliable, and affordable internet to homes and businesses in "
            "**Bongabon**, **Palayan City**, and surrounding areas of Nueva Ecija.\n\n"
            "We offer boosted-speed plans from **200 Mbps up to 500 Mbps** starting at just "
            "**₱999/month**, with free installation and 24/7 local support.",
            quick_replies=[
                QuickReply("📶 Our Plans",         "What internet plans do you offer?"),
                QuickReply("🌐 Visit Website",     "menu"),
                QuickReply("🏠 Main Menu",          "menu"),
            ],
        ),
        "equipment": BotResponse(
            "📦 **Equipment & Routers:**\n\n"
            "• A router/modem is provided as part of the free installation\n"
            "• The equipment is included in your plan — no extra charge\n"
            "• If your router is faulty, submit a repair request and we'll replace it\n\n"
            "Need a replacement or have an equipment issue?",
            quick_replies=[
                QuickReply("🔧 Report Equipment Issue", "I have a technical problem"),
                QuickReply("🏠 Main Menu",               "menu"),
            ],
        ),
        "upgrade": BotResponse(
            "⬆️ Want to upgrade or change your plan? Great choice!\n\n"
            "Submit a **plan change request** through our support form. Include:\n"
            "• Your name and account email\n"
            "• The plan you'd like to switch to\n\n"
            "Changes are usually processed within **1–2 business days** with no downtime.",
            quick_replies=[
                QuickReply("📶 View Plans",        "What internet plans do you offer?"),
                QuickReply("📬 Submit Request",    "I want to submit a support request"),
                QuickReply("🏠 Main Menu",          "menu"),
            ],
            action="open_support",
        ),
        "submit_ticket": BotResponse(
            "📬 Submitting a request is quick and easy!\n\n"
            "On the **Support** page you can:\n"
            "• Ask a question or make an inquiry\n"
            "• File a complaint\n"
            "• Request a repair or technician visit\n"
            "• Send a general message\n\n"
            "You'll receive a **reference number** to track your request.",
            quick_replies=[
                QuickReply("📬 Go to Support Page", "open_support"),
                QuickReply("🔍 Track a Ticket",     "How do I track my ticket?"),
                QuickReply("🏠 Main Menu",            "menu"),
            ],
            action="inline_form",
        ),
        "fallback": BotResponse(
            "🤔 I'm not sure I understood that. Here's what I can help with:",
            quick_replies=MENU_QR,
        ),
    }


def _normalise(text: str) -> str:
    """Lowercase, collapse whitespace, strip punctuation."""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text


def _match_intent(text: str) -> str:
    normalised = _normalise(text)
    for intent in INTENTS:
        patterns = intent["patterns"]
        if not patterns:            # fallback
            return intent["name"]
        if all(re.search(p, normalised) for p in patterns):
            return intent["name"]
    return "fallback"


def get_response(user_message: str, db_plans=None) -> BotResponse:
    """
    Main entry point.
    Pass db_plans as a list of Plan ORM objects to include live plan data.
    """
    msg = user_message.strip()

    # special payloads from quick-reply buttons
    if msg.lower() in ("menu", "main menu", "hi", "hello", "start"):
        replies = _replies(db_plans)
        return replies["greeting"]

    if msg.lower() in ("open_support",):
        replies = _replies(db_plans)
        r = replies["submit_ticket"]
        r.action = "open_support"
        return r

    if msg.lower() in ("open_track",):
        replies = _replies(db_plans)
        return replies["track"]

    intent_name = _match_intent(msg)
    replies = _replies(db_plans)
    response = replies.get(intent_name, replies["fallback"])
    return response
