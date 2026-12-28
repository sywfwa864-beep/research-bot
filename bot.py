# -*- coding: utf-8 -*-
"""بوت تليجرام لتوليد الأبحاث المدرسية (Word + PDF) مع الدفع بفودافون كاش ولوحة أدمن."""
import asyncio
import html
import json
import logging
import os
import random
import re
from urllib.parse import quote

from telegram import InlineKeyboardButton as Btn, InlineKeyboardMarkup as Markup, Update
from telegram.constants import ParseMode
from telegram.error import TelegramError
from telegram.ext import (
    Application,
    ApplicationHandlerStop,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    TypeHandler,
    filters,
)

import ai_generator
import database as db
import doc_builder
from topics import SUBJECTS, get_curriculum

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s", level=logging.INFO
)
logging.getLogger("httpx").setLevel(logging.WARNING)  # حتى لا يظهر توكن البوت في اللوج
log = logging.getLogger("bot")

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
ADMIN_ID = int(os.getenv("ADMIN_CHAT_ID", "0") or 0)
VODA = os.getenv("VODAFONE_CASH_NUMBER", "01039242343")
PRICE = int(os.getenv("PRICE_EGP", "30"))
REFERRAL_AUTO_APPROVE = os.getenv("REFERRAL_AUTO_APPROVE", "1") != "0"  # الطلب المجانى يبدأ توليده تلقائياً
OUT_DIR = os.path.join(db.DATA_DIR, "outputs")

(MENU, SUBJECT, TOPIC, GOV, AREA, SCHOOL, TEACHER, TEAM_COUNT, NAMES,
 TEAM_NAME, DIST, MANUAL, PHONE, RECEIPT, RECOVER,
 REVIEW, EDIT_FIELD, EDIT_NAME_PICK, EDIT_NAME,
 CUSTOM_TITLE, CUSTOM_Q, CUSTOM_AXES, MODE) = range(23)

# الحقول النصية القابلة للتعديل في شاشة المراجعة: مفتاح الزر -> (الاسم الظاهر، مفتاح user_data)
EDIT_FIELDS = {
    "gov": ("المحافظة", "gov"),
    "area": ("الإدارة التعليمية", "area"),
    "school": ("اسم المدرسة", "school"),
    "teacher": ("اسم المعلم المشرف", "teacher"),
    "team": ("اسم الفريق", "team_name"),
}

H = ParseMode.HTML
ORD = ["الأول", "الثاني", "الثالث", "الرابع", "الخامس"]
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

TEAM_NAMES = {
    "chem": ["فريق الذرات المتعاونة", "فريق الرابطة", "فريق المحفز"],
    "acc": ["فريق الميزان", "فريق القيد المزدوج", "فريق المحاسبين الواعدين"],
    "bus": ["فريق رواد الأعمال", "فريق قادة الغد", "فريق القيمة"],
    "fr": ["Les Explorateurs", "Les Étoiles", "L'Équipe Lumière"],
    "de": ["Die Entdecker", "Die Sterne", "Team Zukunft"],
    "ar": ["فريق رواد المعرفة", "فريق نبراس العلم", "فريق مشكاة", "فريق بُناة المستقبل",
           "فريق الباحثون الواعدون", "فريق أولو الألباب"],
    "en": ["The Inquirers", "Pioneers of Knowledge", "The Insight Team",
           "Bright Minds Research Team", "The Curious Collective"],
    "math": ["فريق النمذجة الرياضية", "فريق المعادلة الذهبية", "فريق الرياضيين الواعدين",
             "فريق نقطة الأصل", "فريق اللانهاية"],
    "phys": ["فريق قوانين الطبيعة", "فريق الفيزيائيون الصغار", "فريق الطاقة المتجددة",
             "فريق الموجة والجسيم", "فريق نيوتن"],
    "ai": ["فريق مبرمجو المستقبل", "فريق عقول رقمية", "فريق رواد التقنية",
           "فريق الخوارزميات الواعدة", "فريق بايت"],
    "hi": ["فريق أمناء الذاكرة الوطنية", "فريق رواة التاريخ", "فريق شهود العصر",
           "فريق مؤرخو المستقبل", "فريق حُماة الذاكرة"],
}

STATUS_AR = {
    "pending": "⏳ قيد مراجعة التحويل",
    "approved": "⚙️ جاري تجهيز البحث",
    "failed": "⚙️ قيد المعالجة",
    "done": "✅ جاهز",
    "rejected": "❌ مرفوض",
}


# ----------------------------------------------------------------------
# أدوات مساعدة
# ----------------------------------------------------------------------
def e(x) -> str:
    return html.escape(str(x))


async def say(update: Update, context: ContextTypes.DEFAULT_TYPE, text: str, kb=None):
    return await context.bot.send_message(
        update.effective_chat.id, text, parse_mode=H, reply_markup=kb,
        disable_web_page_preview=True,
    )


async def strip_kb(q):
    try:
        await q.edit_message_reply_markup(reply_markup=None)
    except TelegramError:
        pass


# ----------------------------------------------------------------------
# الاشتراك الإجباري (قنوات/جروب)
# ----------------------------------------------------------------------
def _load_force_sub() -> list:
    """يقرأ FORCE_SUB_1 .. FORCE_SUB_5، كل واحد بالشكل:  المعرّف|الرابط|الاسم
    مثال:  @my_channel|https://t.me/my_channel|قناة تحديثات بوت الأبحاث
    أو للأماكن الخاصة:  -1001234567890|https://t.me/+AbCdEf|جروب البكالوريا
    (الرابط والاسم اختياريان لو المعرّف @username)."""
    items = []
    for i in range(1, 6):
        raw = os.getenv(f"FORCE_SUB_{i}", "").strip()
        if not raw:
            continue
        f = [x.strip() for x in raw.split("|")]
        chat = f[0]
        link = f[1] if len(f) > 1 else ""
        name = f[2] if len(f) > 2 and f[2] else chat
        if chat.startswith("@") and not link:
            link = "https://t.me/" + chat[1:]
        if re.fullmatch(r"-?\d+", chat):
            chat = int(chat)
        if not link:
            log.warning("FORCE_SUB_%d بدون رابط، لن يظهر له زر اشتراك", i)
        items.append({"chat": chat, "link": link, "name": name})
    return items


FORCE_SUB = _load_force_sub()
_sub_warned = set()


async def missing_subs(bot, user_id: int) -> list:
    missing = []
    for it in FORCE_SUB:
        try:
            m = await bot.get_chat_member(it["chat"], user_id)
            ok = m.status in ("member", "administrator", "creator") or (
                m.status == "restricted" and getattr(m, "is_member", False)
            )
        except TelegramError as exc:
            # غالباً البوت مش مشرف هناك أو المعرّف غلط: لا نمنع الطلاب، لكن ننبه الأدمن
            log.error("تعذر فحص الاشتراك في %s: %s", it["name"], exc)
            if it["name"] not in _sub_warned and ADMIN_ID:
                _sub_warned.add(it["name"])
                try:
                    await bot.send_message(
                        ADMIN_ID,
                        f"⚠️ البوت لا يستطيع فحص الاشتراك في «{it['name']}».\n"
                        f"تأكد أنه مُضاف كمشرف (Admin) هناك وأن المعرّف صحيح.\nالخطأ: {exc}",
                    )
                except TelegramError:
                    pass
            ok = True
        if not ok:
            missing.append(it)
    return missing


# ----------------------------------------------------------------------
# الإحالات: كل 2 مدعوين (دخلوا + اشتركوا + اشتروا بحثاً وتم قبول طلبهم) = بحث مجاني
# ----------------------------------------------------------------------
PER = db.REFERRALS_PER_CREDIT


async def referral_joined(bot, user_id: int):
    """المدعو اجتاز الاشتراك الإجباري: ننبّه صاحب الرابط (لم تُحتسب النقطة بعد)."""
    rid = db.mark_joined(user_id)
    if not rid:
        return
    u = db.get_user(user_id) or {"user_id": user_id}
    try:
        await bot.send_message(
            rid,
            f"👋 انضم <b>{e(uname(u))}</b> عن طريق رابطك واشترك في القنوات.\n"
            f"ستُحتسب لك نقطة عندما يشتري بحثاً ويتم قبول طلبه ({PER} نقاط = بحث مجاني).",
            parse_mode=H,
        )
    except TelegramError:
        pass


async def referral_purchase(bot, order: dict):
    """طلب مدفوع اتقبل: لو صاحبه جاي عن طريق رابط إحالة نحتسب له النقطة."""
    if order.get("free"):
        return
    res = db.validate_referral(order["user_id"], order.get("phone", ""))
    if not res:
        return
    status, rid = res
    u = db.get_user(order["user_id"]) or {"user_id": order["user_id"]}
    if status == "duplicate":
        if ADMIN_ID:
            try:
                await bot.send_message(
                    ADMIN_ID,
                    f"⚠️ إحالة لم تُحتسب: المستخدم {uname(u)} (ID {u['user_id']}) دفع من رقم "
                    f"{order.get('phone')} المستخدم عند صاحب الرابط (ID {rid}) أو في إحالة أخرى له.",
                )
            except TelegramError:
                pass
        return
    st = db.referral_stats(rid)
    msg = (f"🎉 صديقك <b>{e(uname(u))}</b> اشترى بحثاً وتم قبول طلبه!\n"
           f"📊 نقاطك للفرصة القادمة: {st['valid'] % PER}/{PER}")
    if st["valid"] % PER == 0:
        msg += "\n🎁 <b>حصلت على فرصة بحث مجاني!</b> ستجدها زراً في صفحة الدفع عند عمل بحث جديد."
    try:
        await bot.send_message(rid, msg, parse_mode=H)
    except TelegramError:
        pass


def ref_link(context, user_id: int) -> str:
    return f"https://t.me/{context.bot.username}?start=ref_{user_id}"


async def ref_show(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    st = db.referral_stats(user.id)
    link = ref_link(context, user.id)
    text = (
        "🎁 <b>برنامج الإحالة: بحث مجاني</b>\n\n"
        f"كل <b>{PER}</b> من أصحابك يدخلوا البوت من رابطك ويشتركوا في القنوات ويشتروا بحثاً "
        "ويتم قبول طلبهم = <b>بحث مجاني</b> لك في أي مادة.\n\n"
        f"🔗 رابطك:\n<code>{e(link)}</code>\n\n"
        f"✅ إحالات محتسبة: <b>{st['valid']}</b> | نقاطك للفرصة القادمة: <b>{st['valid'] % PER}/{PER}</b>\n"
        f"🛒 دخلوا واشتركوا ولم يشتروا بعد: {st['joined']}\n"
        f"⏳ دخلوا ولم يشتركوا بعد: {st['pending']}\n"
        f"🎟️ فرص مجانية متاحة: <b>{st['credits']}</b>\n\n"
        "ملاحظة: تُحتسب الإحالة فقط لمن يدخل البوت لأول مرة، ويشترك في القنوات، "
        "ويشتري بحثاً بنفسه من رقم تحويل مختلف عن رقمك."
    )
    share = ("https://t.me/share/url?url=" + quote(link, safe="") + "&text="
             + quote("🎓 احصل على بحثك الرسمي جاهز (Word + PDF) من هذا البوت", safe=""))
    kb = Markup([[Btn("📤 مشاركة رابطك", url=share)]])
    await say(update, context, text, kb)


async def ref_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not await gate(update, context):
        return
    await ref_show(update, context)


async def ref_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await gate(update, context):
        return
    await ref_show(update, context)


async def use_free_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """استخدام فرصة مجانية بدل الدفع."""
    q = update.callback_query
    await q.answer()
    await strip_kb(q)
    ud = context.user_data
    if "students" not in ud or "assignments" not in ud:
        await say(update, context, "انتهت الجلسة. أرسل /start للبدء من جديد.")
        return ConversationHandler.END
    user = update.effective_user
    if not db.use_credit(user.id):
        await say(update, context, "⚠️ لا يوجد لديك رصيد مجاني الآن.")
        return PHONE
    try:
        code = db.create_order(dict(
            user_id=user.id, chat_id=update.effective_chat.id, username=user.username,
            subject=ud["subject"], topic_idx=ud["topic_idx"], governorate=ud["gov"],
            area=ud["area"], school=ud["school"], teacher=ud["teacher"],
            students=ud["students"], team_name=ud["team_name"], assignments=ud["assignments"],
        extra=ud.get("extra"),
        pages=ud.get("pages", 25),
            phone="", receipt_file_id=None, receipt_unique_id=None, price=0, free=1,
        ))
    except Exception:  # noqa: BLE001
        log.exception("فشل إنشاء الطلب المجاني")
        db.refund_credit(user.id)
        await say(update, context, "⚠️ حدث خطأ، لم يُخصم رصيدك. حاول مرة أخرى.")
        return PHONE
    ud.clear()
    o = db.get_order(code)
    if REFERRAL_AUTO_APPROVE and db.claim_generation(code):
        await say(update, context,
                  f"🎁 تم استخدام فرصتك المجانية! طلبك <code>{code}</code> قيد التجهيز، "
                  "وسيصلك البحث هنا تلقائياً.\n💡 احتفظ بكود الطلب لاسترجاعه لاحقاً.")
        try:
            await context.bot.send_message(
                ADMIN_ID, f"🎁 طلب مجاني (رصيد إحالة) {code} من {uname(db.get_user(user.id) or {'user_id': user.id})} "
                          f"(ID {user.id}) — بدأ التوليد تلقائياً.")
        except TelegramError:
            pass
        context.application.create_task(process_order(context.application, code))
    else:
        await say(update, context,
                  f"🎁 تم استخدام فرصتك المجانية! طلبك <code>{code}</code> بانتظار موافقة الأدمن، "
                  "وسيصلك البحث هنا فور التفعيل.\n💡 احتفظ بكود الطلب لاسترجاعه لاحقاً.")
        await send_admin_card(context.bot, o)
    return ConversationHandler.END


async def gate(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """True = يقدر يكمل. False = أرسلنا له رسالة الاشتراك."""
    user = update.effective_user
    if not FORCE_SUB or user.id == ADMIN_ID:
        await referral_joined(context.bot, user.id)
        return True
    missing = await missing_subs(context.bot, user.id)
    if not missing:
        await referral_joined(context.bot, user.id)
        return True
    names = "\n".join(f"• {e(m['name'])}" for m in missing)
    rows = [[Btn(f"📢 {m['name']}", url=m["link"])] for m in missing if m["link"]]
    rows.append([Btn("✅ تحقق", callback_data="fs:check")])
    await say(
        update, context,
        "🔒 <b>للاستخدام لازم تشترك الأول في:</b>\n\n" + names +
        "\n\nاشترك ثم اضغط <b>✅ تحقق</b>.",
        Markup(rows),
    )
    return False


async def fs_check_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    missing = []
    if FORCE_SUB and q.from_user.id != ADMIN_ID:
        missing = await missing_subs(context.bot, q.from_user.id)
    if missing:
        await q.answer("⚠️ لسه مشتركتش في كل القنوات المطلوبة", show_alert=True)
        return
    await q.answer("✅ تم التحقق")
    await strip_kb(q)
    await start(update, context)


def clean_text(update: Update, minlen=2, maxlen=80):
    t = " ".join((update.message.text or "").split())
    return t if minlen <= len(t) <= maxlen else None


def school_name(t: str) -> str:
    """الغلاف يضيف كلمة «مدرسة» بنفسه."""
    return re.sub(r"^(?:ال)?مدرس[ةه]\s+", "", t) or t


def pick_topic(subject: str, idx: int, extra: dict) -> dict:
    """الموضوع الفعلي: رسمي أو من المعلم، ومقصور على سؤال واحد في وضع السؤال الفردي."""
    t = extra["custom"] if idx < 0 else SUBJECTS[subject]["topics"][idx]
    k = extra.get("only")
    if k is None:
        return t
    notes = t.get("notes")
    ar = t.get("axes_ar")
    return {**t, "question": t["axes"][k], "axes": [t["axes"][k]], "axes_ar": [ar[k]] if ar else None,
            "notes": [notes[k]] if notes else None}


def topic_of(o: dict) -> dict:
    return pick_topic(o["subject"], o["topic_idx"], o.get("extra") or {})


def ud_topic(ud: dict) -> dict:
    return pick_topic(ud["subject"], ud["topic_idx"], ud.get("extra") or {})


def build_info(o: dict) -> dict:
    s = SUBJECTS[o["subject"]]
    t = topic_of(o)
    return dict(
        code=o["code"], lang=s["lang"], subject_name=s["name"],
        topic_title=t["title"], question=t["question"], axes=t["axes"],
        governorate=o["governorate"], area=o["area"], school=o["school"],
        teacher=o["teacher"], students=o["students"], team_name=o["team_name"],
        assignments=o["assignments"], pages=o.get("pages") or 25,
        axis_notes=t.get("notes"), variables=t.get("variables"),
        **(get_curriculum(o["subject"], o["topic_idx"]) if o["topic_idx"] >= 0
           else {"curriculum": "", "outcomes": ""}),
    )


# ----------------------------------------------------------------------
# القائمة الرئيسية
# ----------------------------------------------------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    if not await gate(update, context):
        return ConversationHandler.END
    text = (
        "🎓 <b>أهلاً بك في بوت الأبحاث المدرسية</b>\n"
        "بحثك الرسمي كاملاً بصيغتي Word و PDF جاهزاً للطباعة.\n\n"
        "1️⃣ اختر المادة والموضوع وأدخل بيانات مدرستك وفريقك.\n"
        f"2️⃣ شاهد معاينة الغلاف وجدول المهام مجاناً، ثم حوّل {PRICE} جنيهاً بفودافون كاش وأرسل الإيصال.\n"
        "3️⃣ بعد مراجعة التحويل يصلك البحث كاملاً هنا في المحادثة تلقائياً."
    )
    kb = Markup([
        [Btn("📝 إنشاء بحث جديد", callback_data="menu:new")],
        [Btn("📂 استرجاع أبحاثي السابقة", callback_data="menu:recover")],
        [Btn("🎁 رابط الإحالة (بحث مجاني)", callback_data="menu:ref")],
    ])
    await say(update, context, text, kb)
    return MENU


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await say(update, context, "تم الإلغاء. أرسل /start للبدء من جديد.")
    return ConversationHandler.END


# ----------------------------------------------------------------------
# إنشاء بحث جديد
# ----------------------------------------------------------------------
def subject_kb(editing: bool = False):
    rows = [
        [Btn("📖 اللغة العربية", callback_data="sub:ar")],
        [Btn("🔤 اللغة الإنجليزية", callback_data="sub:en")],
        [Btn("🏛️ التاريخ الوطني", callback_data="sub:hi")],
        [Btn("💻 البرمجة والذكاء الاصطناعي", callback_data="sub:ai")],
        [Btn("🔢 الرياضيات", callback_data="sub:math")],
        [Btn("⚛️ الفيزياء", callback_data="sub:phys")],
        [Btn("🧪 الكيمياء", callback_data="sub:chem")],
        [Btn("📒 المحاسبة", callback_data="sub:acc"), Btn("💼 إدارة الأعمال", callback_data="sub:bus")],
        [Btn("🇫🇷 الفرنسية", callback_data="sub:fr"), Btn("🇩🇪 الألمانية", callback_data="sub:de")],
    ]
    if editing:
        rows.append([Btn("🔙 رجوع للمراجعة", callback_data="rv:back")])
    return Markup(rows)


async def new_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not await gate(update, context):
        return ConversationHandler.END
    editing = bool(context.user_data.get("editing_topic"))
    if not editing:
        context.user_data.clear()
    try:
        await q.edit_message_text("📚 <b>اختر المادة:</b>", parse_mode=H,
                                  reply_markup=subject_kb(editing))
    except TelegramError:
        await say(update, context, "📚 <b>اختر المادة:</b>", subject_kb(editing))
    return SUBJECT


async def on_subject(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    key = q.data.split(":")[1]
    editing = bool(context.user_data.get("editing_topic"))
    context.user_data["pending_subject" if editing else "subject"] = key
    subj = SUBJECTS[key]
    lines = [f"{i + 1}. {e(t['title'])}" + (f"\n     ({e(t['title_ar'])})" if t.get("title_ar") else "")
             for i, t in enumerate(subj["topics"])]
    text = f"📌 <b>{e(subj['name'])}</b>\nاختر رقم الموضوع:\n\n" + "\n".join(lines)
    nums = [Btn(str(i + 1), callback_data=f"top:{i}") for i in range(len(subj["topics"]))]
    rows = [nums[i:i + 5] for i in range(0, len(nums), 5)] + [[Btn("✍️ بحث اختاره المعلم", callback_data="top:custom")],
            [Btn("🔙 رجوع", callback_data="back:sub")]]
    if editing:
        rows.append([Btn("↩️ إلغاء التعديل والرجوع للمراجعة", callback_data="rv:back")])
    await q.edit_message_text(text, parse_mode=H, reply_markup=Markup(rows))
    return TOPIC


async def on_topic(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    ud = context.user_data
    pick = q.data.split(":")[1]
    if pick == "custom":
        await strip_kb(q)
        await say(update, context, "✍️ اكتب <b>عنوان البحث</b> الذي اختاره المعلم:")
        return CUSTOM_TITLE
    if "pending_subject" in ud:
        ud["subject"] = ud.pop("pending_subject")
    ud["topic_idx"] = int(pick)
    ud["extra"] = {}
    await strip_kb(q)
    return await ask_mode(update, context)


async def got_ctitle(update, context):
    t = clean_text(update, 3, 100)
    if not t:
        await say(update, context, "العنوان يكون من 3 إلى 100 حرف.")
        return CUSTOM_TITLE
    context.user_data["draft"] = {"title": t}
    await say(update, context, "❓ اكتب <b>السؤال الرئيسي</b>:")
    return CUSTOM_Q


async def got_cq(update, context):
    t = clean_text(update, 8, 350)
    if not t:
        await say(update, context, "السؤال يكون من 8 إلى 350 حرفاً.")
        return CUSTOM_Q
    context.user_data["draft"]["question"] = t
    await say(update, context,
              "📌 ابعت <b>الأسئلة الفرعية</b> في رسالة واحدة، كل سؤال في سطر (من 1 إلى 5 أسئلة):")
    return CUSTOM_AXES


async def got_caxes(update, context):
    lines = [re.sub(r"^\s*(?:[0-9٠-٩]+\s*[.\-)\u0640:]|[-•▪*])\s*", "", x).strip()
             for x in (update.message.text or "").splitlines()]
    lines = [x for x in lines if x]
    if not 1 <= len(lines) <= 5 or any(not 8 <= len(x) <= 250 for x in lines):
        await say(update, context, "⚠️ من 1 إلى 5 أسئلة، كل سؤال في سطر (8 إلى 250 حرفاً). ابعتها تاني.")
        return CUSTOM_AXES
    ud = context.user_data
    if "pending_subject" in ud:
        ud["subject"] = ud.pop("pending_subject")
    ud["topic_idx"] = -1
    ud["extra"] = {"custom": {**ud.pop("draft"), "axes": lines}}
    return await ask_mode(update, context)


async def ask_mode(update, context):
    t = ud_topic(context.user_data)
    ar = t.get("axes_ar")
    axes = "\n".join(f"{i + 1}. {e(a)}" + (f"\n     ({e(ar[i])})" if ar else "")
                     for i, a in enumerate(t["axes"]))
    rows = [[Btn("👤 بحث كامل لوحدي", callback_data="mode:solo")],
            [Btn("🎯 سؤالي الفردي فقط", callback_data="mode:single")]]
    if len(t["axes"]) >= 2:
        rows.insert(0, [Btn("👥 بحث لفريق", callback_data="mode:team")])
    await say(update, context,
              f"✅ <b>الموضوع:</b> {e(t['title'])}\n\n❓ {e(t['question'])}\n\n"
              f"📌 <b>المحاور:</b>\n{axes}\n\nتحب البحث يكون إزاي؟", Markup(rows))
    return MODE


async def mode_cb(update, context):
    q = update.callback_query
    await q.answer()
    await strip_kb(q)
    ud = context.user_data
    kind, val = q.data.split(":")
    axes = ud_topic({**ud, "extra": {k: v for k, v in ud["extra"].items() if k != "only"}})["axes"]
    if val == "single":
        full = ud_topic({**ud, "extra": {k: v for k, v in ud["extra"].items() if k != "only"}})
        rows = [[Btn(f"{i + 1}. {a[:45]}", callback_data=f"one:{i}")]
                for i, a in enumerate(full.get("axes_ar") or axes)]
        await say(update, context, "🎯 اختر سؤالك:", Markup(rows))
        return MODE
    old = ud.get("mode")
    if kind == "one":
        ud["extra"]["only"] = int(val)
        ud["mode"], ud["pages"] = "single", 8
    else:
        ud["mode"] = val
        if ud.get("pages") == 8:
            ud["pages"] = 25
    if not ud.pop("editing_topic", None):
        await say(update, context, "🏫 اكتب اسم <b>المحافظة</b>:")
        return GOV
    n_axes = len(ud_topic(ud)["axes"])
    if ud["mode"] != "team":
        ud.update(n=1, students=ud["students"][:1], team_name="", assignments=[0] * n_axes)
        return await show_review(update, context)
    n = len(ud["students"])
    if old == "team" and n <= n_axes:
        ud["assignments"] = [i % n for i in range(n_axes)]
        return await show_review(update, context)
    ud.pop("team_name", None)
    ud.pop("assignments", None)
    await say(update, context, "👥 كم عدد أفراد الفريق؟", count_kb(ud))
    return TEAM_COUNT


def count_kb(ud):
    most = len(ud_topic(ud)["axes"])
    low = 3 if most >= 3 else 2
    return Markup([[Btn(f"{n} طلاب", callback_data=f"cnt:{n}") for n in range(low, min(5, most) + 1)]])


async def got_gov(update, context):
    t = clean_text(update)
    if not t:
        await say(update, context, "من فضلك اكتب اسم المحافظة بشكل صحيح.")
        return GOV
    context.user_data["gov"] = t
    await say(update, context, "🏛️ اكتب اسم <b>الإدارة التعليمية</b>:")
    return AREA


async def got_area(update, context):
    t = clean_text(update)
    if not t:
        await say(update, context, "من فضلك اكتب اسم الإدارة التعليمية بشكل صحيح.")
        return AREA
    context.user_data["area"] = t
    await say(update, context, "🏫 اكتب اسم <b>المدرسة</b>:")
    return SCHOOL


async def got_school(update, context):
    t = clean_text(update)
    if not t:
        await say(update, context, "من فضلك اكتب اسم المدرسة بشكل صحيح.")
        return SCHOOL
    context.user_data["school"] = school_name(t)
    await say(update, context, "👨‍🏫 اكتب اسم <b>معلم المادة المشرف</b>:")
    return TEACHER


async def got_teacher(update, context):
    t = clean_text(update)
    if not t:
        await say(update, context, "من فضلك اكتب اسم المعلم بشكل صحيح.")
        return TEACHER
    ud = context.user_data
    ud["teacher"] = t
    if ud.get("mode") in ("solo", "single"):
        ud.update(n=1, students=[], team_name="")
        await say(update, context, "✍️ اكتب <b>اسمك</b> كما سيظهر على الغلاف:")
        return NAMES
    await say(update, context, "👥 كم عدد أفراد الفريق؟", count_kb(ud))
    return TEAM_COUNT


async def got_count(update, context):
    q = update.callback_query
    await q.answer()
    await strip_kb(q)
    n = int(q.data.split(":")[1])
    context.user_data["n"] = n
    context.user_data["students"] = []
    context.user_data.pop("assignments", None)
    context.user_data.pop("asg", None)
    await say(update, context, f"✍️ اكتب اسم الطالب <b>{ORD[0]}</b> (رقم 1 من {n}):")
    return NAMES


async def got_name(update, context):
    t = clean_text(update, 2, 60)
    if not t:
        await say(update, context, "من فضلك اكتب الاسم بشكل صحيح.")
        return NAMES
    ud = context.user_data
    ud["students"].append(t)
    i, n = len(ud["students"]), ud["n"]
    if i < n:
        await say(update, context, f"✍️ اكتب اسم الطالب <b>{ORD[i]}</b> (رقم {i + 1} من {n}):")
        return NAMES
    if ud.get("mode") in ("solo", "single"):
        ud["assignments"] = [0] * len(ud_topic(ud)["axes"])
        return await show_review(update, context)
    if "team_name" in ud:  # وضع التعديل: اسم الفريق موجود بالفعل
        return await ask_dist(update, context)
    kb = Markup([[Btn("تخطي (اقتراح اسم تلقائي)", callback_data="team:skip")]])
    await say(update, context, "🏷️ اكتب <b>اسم الفريق</b> أو اضغط تخطي ليقترح البوت اسماً:", kb)
    return TEAM_NAME


async def ask_dist(update, context):
    rows = [
        [Btn("🎲 توزيع تلقائي عادل", callback_data="dist:auto")],
        [Btn("✍️ توزيع يدوي", callback_data="dist:manual")],
    ]
    if "assignments" in context.user_data:  # وضع التعديل
        rows.append([Btn("↩️ إلغاء والرجوع للمراجعة", callback_data="rv:back")])
    kb = Markup(rows)
    await say(update, context, "📋 كيف تريد توزيع <b>المحاور</b> على أفراد الفريق؟", kb)
    return DIST


async def got_team_name(update, context):
    t = clean_text(update, 2, 60)
    if not t:
        await say(update, context, "من فضلك اكتب اسم الفريق بشكل صحيح أو اضغط تخطي.")
        return TEAM_NAME
    context.user_data["team_name"] = t
    return await ask_dist(update, context)


async def skip_team_name(update, context):
    q = update.callback_query
    await q.answer()
    await strip_kb(q)
    name = random.choice(TEAM_NAMES[context.user_data["subject"]])
    context.user_data["team_name"] = name
    await say(update, context, f"🏷️ اسم الفريق: <b>{e(name)}</b>")
    return await ask_dist(update, context)


async def dist_cb(update, context):
    q = update.callback_query
    await q.answer()
    await strip_kb(q)
    ud = context.user_data
    if q.data == "dist:auto":
        n = ud["n"]
        ud["assignments"] = [i % n for i in range(len(ud_topic(ud)["axes"]))]
        return await show_review(update, context)
    ud["asg"] = []
    return await ask_axis(update, context)


async def ask_axis(update, context):
    ud = context.user_data
    i = len(ud["asg"])
    axes = ud_topic(ud)["axes"]
    axis = axes[i]
    rows = [[Btn(name, callback_data=f"asg:{j}")] for j, name in enumerate(ud["students"])]
    await say(update, context,
              f"✍️ <b>المحور {i + 1} من {len(axes)}</b>\n{e(axis)}\n\nمن الطالب المسؤول عنه؟", Markup(rows))
    return MANUAL


async def manual_cb(update, context):
    q = update.callback_query
    await q.answer()
    await strip_kb(q)
    ud = context.user_data
    ud["asg"].append(int(q.data.split(":")[1]))
    if len(ud["asg"]) < len(ud_topic(ud)["axes"]):
        return await ask_axis(update, context)
    if set(ud["asg"]) != set(range(ud["n"])):
        ud["asg"] = []
        await say(update, context, "⚠️ يجب أن يكون لكل طالب محور واحد على الأقل. لنعد التوزيع من البداية.")
        return await ask_axis(update, context)
    ud["assignments"] = ud["asg"]
    return await show_review(update, context)


def review_kb(mode=None):
    rows = [
        [Btn("✅ تأكيد ومتابعة للدفع", callback_data="rv:ok")],
        [Btn("🎯 المادة/الموضوع", callback_data="rv:topic"),
         Btn("📍 المحافظة", callback_data="rv:gov")],
        [Btn("🏛️ الإدارة", callback_data="rv:area"),
         Btn("🏫 المدرسة", callback_data="rv:school")],
        [Btn("👨‍🏫 المعلم", callback_data="rv:teacher"),
         Btn("🏷️ اسم الفريق", callback_data="rv:team")],
        [Btn("👥 أسماء الطلاب", callback_data="rv:names"),
         Btn("📋 توزيع المحاور", callback_data="rv:dist")],
        [Btn("🔢 عدد الأفراد", callback_data="rv:count"),
         Btn("📄 عدد الصفحات", callback_data="rv:pages")],
    ]
    if mode in ("solo", "single"):  # لا فريق ولا توزيع
        hidden = {"rv:team", "rv:dist", "rv:count"} | ({"rv:pages"} if mode == "single" else set())
        rows = [[b for b in r if b.callback_data not in hidden] for r in rows]
    return Markup([r for r in rows if r])


async def show_review(update, context):
    """شاشة المراجعة: معاينة الغلاف + أزرار لتعديل أي بيان قبل الدفع."""
    ud = context.user_data
    s = SUBJECTS[ud["subject"]]
    t = ud_topic(ud)
    solo = ud.get("mode") in ("solo", "single")
    students = "\n".join(f"{i + 1}. {e(n)}" for i, n in enumerate(ud["students"]))
    tasks = "\n".join(
        f"{i + 1}. {e(a)}\n   ↳ 👤 <b>{e(ud['students'][ud['assignments'][i]])}</b>"
        for i, a in enumerate(t["axes"])
    )
    preview = (
        "📝 <b>راجع بياناتك</b> (معاينة الغلاف مجانية)\n"
        "لو في أي غلطة اضغط الزر الخاص بها وعدّلها، ثم اضغط <b>تأكيد</b>.\n"
        "━━━━━━━━━━━━━━\n"
        f"🏫 <b>مدرسة {e(ud['school'])}</b>\n"
        f"📍 محافظة {e(ud['gov'])} — إدارة {e(ud['area'])} التعليمية\n"
        f"📚 المادة: {e(s['name'])}\n"
        f"🎯 الموضوع: <b>{e(t['title'])}</b>\n"
        + ("" if solo else f"🏷️ الفريق: {e(ud['team_name'])}\n") +
        f"👨‍🏫 المعلم المشرف: {e(ud['teacher'])}\n"
        f"📄 عدد صفحات البحث: <b>{ud.get('pages', 25)}</b>\n\n"
        f"👥 <b>{'الطالب' if solo else 'أعضاء الفريق'}</b>\n{students}\n\n"
        "📋 <b>جدول توزيع المهام</b>\n"
        f"{tasks}"
    )
    await say(update, context, preview, review_kb(ud.get("mode")))
    return REVIEW


async def go_pay(update, context):
    st = db.referral_stats(update.effective_user.id)
    rows = []
    if st["credits"] > 0:
        rows.append([Btn(f"🎁 استخدم فرصة مجانية (متاح {st['credits']})", callback_data="ref:use")])
    rows.append([Btn("✏️ تعديل بيانات البحث", callback_data="rv:edit")])
    kb = Markup(rows)
    await say(
        update, context,
        f"💳 للحصول على البحث كاملاً بصيغتي Word و PDF جاهزاً للطباعة، يرجى تحويل مبلغ "
        f"<b>{PRICE} جنيهاً</b> على رقم فودافون كاش: <code>{e(VODA)}</code>\n\n"
        "ثم أرسل الآن <b>رقم الهاتف (11 رقماً)</b> الذي قمت بالتحويل منه.",
        kb,
    )
    return PHONE


BACK_KB = Markup([[Btn("↩️ إلغاء والرجوع للمراجعة", callback_data="rv:back")]])


async def review_cb(update, context):
    q = update.callback_query
    await q.answer()
    await strip_kb(q)
    ud = context.user_data
    if "assignments" not in ud or "students" not in ud:
        await say(update, context, "انتهت الجلسة. أرسل /start للبدء من جديد.")
        return ConversationHandler.END
    action = q.data.split(":")[1]

    if action == "ok":
        return await go_pay(update, context)
    if action in EDIT_FIELDS:
        label = EDIT_FIELDS[action][0]
        ud["edit_field"] = action
        await say(update, context, f"✏️ اكتب <b>{label}</b> الجديد:", BACK_KB)
        return EDIT_FIELD
    if action == "names":
        rows = [[Btn(f"{i + 1}. {n}", callback_data=f"rn:{i}")] for i, n in enumerate(ud["students"])]
        rows.append([Btn("↩️ إلغاء والرجوع للمراجعة", callback_data="rv:back")])
        await say(update, context, "👥 اختر الطالب الذي تريد تعديل اسمه:", Markup(rows))
        return EDIT_NAME_PICK
    if action == "pages":
        ud["pages"] = 16 if ud.get("pages", 25) == 25 else 25
        return await show_review(update, context)
    if action == "dist":
        return await ask_dist(update, context)
    if action == "count":
        rows = list(count_kb(ud).inline_keyboard)
        rows.append([Btn("↩️ إلغاء والرجوع للمراجعة", callback_data="rv:back")])
        await say(update, context,
                  "🔢 اختر عدد الأفراد الجديد.\n⚠️ بعد الاختيار ستكتب أسماء الطلاب من جديد وتوزع المحاور من جديد.",
                  Markup(rows))
        return TEAM_COUNT
    if action == "topic":
        ud["editing_topic"] = True
        await say(update, context, "📚 اختر المادة:", subject_kb(True))
        return SUBJECT
    return REVIEW


async def review_back_cb(update, context):
    """رجوع لشاشة المراجعة (من أي خطوة تعديل أو من صفحة الدفع)."""
    q = update.callback_query
    await q.answer()
    await strip_kb(q)
    ud = context.user_data
    for k in ("editing_topic", "pending_subject", "edit_field", "edit_idx", "asg",
              "pending_extra", "draft"):
        ud.pop(k, None)
    if "assignments" not in ud or "students" not in ud:
        await say(update, context, "انتهت الجلسة. أرسل /start للبدء من جديد.")
        return ConversationHandler.END
    return await show_review(update, context)


async def got_field(update, context):
    ud = context.user_data
    field = ud.get("edit_field")
    t = clean_text(update)
    if field not in EDIT_FIELDS or not t:
        await say(update, context, "من فضلك اكتب قيمة صحيحة.", BACK_KB)
        return EDIT_FIELD
    ud[EDIT_FIELDS[field][1]] = school_name(t) if field == "school" else t
    ud.pop("edit_field", None)
    return await show_review(update, context)


async def pick_name_cb(update, context):
    q = update.callback_query
    await q.answer()
    await strip_kb(q)
    idx = int(q.data.split(":")[1])
    ud = context.user_data
    if idx >= len(ud.get("students", [])):
        return await review_back_cb(update, context)
    ud["edit_idx"] = idx
    await say(update, context, f"✏️ اكتب الاسم الجديد بدل <b>{e(ud['students'][idx])}</b>:", BACK_KB)
    return EDIT_NAME


async def got_new_name(update, context):
    ud = context.user_data
    idx = ud.get("edit_idx")
    t = clean_text(update, 2, 60)
    if idx is None or not t:
        await say(update, context, "من فضلك اكتب اسماً صحيحاً.", BACK_KB)
        return EDIT_NAME
    ud["students"][idx] = t
    ud.pop("edit_idx", None)
    return await show_review(update, context)


async def got_phone(update, context):
    phone = (update.message.text or "").translate(AR_DIGITS)
    phone = re.sub(r"[\s\-+]", "", phone)
    if not re.fullmatch(r"01\d{9}", phone):
        await say(update, context, "⚠️ الرقم غير صحيح. أرسل رقماً مكوناً من 11 رقماً يبدأ بـ 01.")
        return PHONE
    context.user_data["phone"] = phone
    kb = Markup([[Btn("✏️ تعديل رقم الهاتف", callback_data="edit:phone")]])
    await say(update, context,
              f"📱 الرقم المسجل: <code>{e(phone)}</code>\n\n"
              "📸 أرسل الآن <b>صورة (سكرين شوت) لإيصال التحويل</b>.", kb)
    return RECEIPT


async def edit_phone_cb(update, context):
    q = update.callback_query
    await q.answer()
    await strip_kb(q)
    await say(update, context, "✏️ أرسل رقم الهاتف الصحيح (11 رقماً) الذي حوّلت منه:")
    return PHONE


async def need_photo(update, context):
    await say(update, context, "📸 من فضلك أرسل صورة الإيصال (كصورة وليس كملف).")
    return RECEIPT


async def got_receipt(update, context):
    ud = context.user_data
    if "students" not in ud or "phone" not in ud:
        await say(update, context, "انتهت الجلسة. أرسل /start للبدء من جديد.")
        return ConversationHandler.END
    photo = update.message.photo[-1]
    if db.receipt_used(photo.file_unique_id):
        await say(update, context, "⚠️ هذا الإيصال تم استخدامه من قبل. أرسل إيصال التحويل الخاص بك.")
        return RECEIPT
    user = update.effective_user
    code = db.create_order(dict(
        user_id=user.id, chat_id=update.effective_chat.id, username=user.username,
        subject=ud["subject"], topic_idx=ud["topic_idx"], governorate=ud["gov"],
        area=ud["area"], school=ud["school"], teacher=ud["teacher"],
        students=ud["students"], team_name=ud["team_name"], assignments=ud["assignments"],
        extra=ud.get("extra"),
        pages=ud.get("pages", 25),
        phone=ud["phone"], receipt_file_id=photo.file_id,
        receipt_unique_id=photo.file_unique_id, price=PRICE,
    ))
    await say(
        update, context,
        f"✅ تم استلام طلبك بنجاح برقم <code>{code}</code>.\n"
        "جاري مراجعة التحويل، وسيصلك البحث بصيغتي Word و PDF مع دليل المناقشة الشفوية هنا تلقائياً فور التفعيل.\n\n"
        "💡 احتفظ بكود الطلب لاسترجاع بحثك لاحقاً.",
    )
    await send_admin_card(context.bot, db.get_order(code))
    ud.clear()
    return ConversationHandler.END


# ----------------------------------------------------------------------
# الأدمن
# ----------------------------------------------------------------------
def admin_kb(o: dict):
    code = o["code"]
    if o["status"] == "pending":
        return Markup([[Btn("✅ موافقة وتوليد البحث", callback_data=f"adm:ok:{code}"),
                        Btn("❌ رفض الطلب", callback_data=f"adm:no:{code}")]])
    if o["status"] == "failed":
        return Markup([[Btn("🔁 إعادة المحاولة", callback_data=f"adm:retry:{code}"),
                        Btn("❌ رفض", callback_data=f"adm:no:{code}")]])
    if o["status"] == "done":
        return Markup([[Btn("📤 إعادة إرسال الملفات للطالب", callback_data=f"adm:send:{code}")]])
    return None


def _admin_caption(o: dict) -> str:
    """نص كارت الأدمن (HTML) وأول سطر فيه صاحب الحساب. الطول الظاهر أقل من 900 حرف
    ليتّسع لسطر الحالة عند التعديل (حد تليجرام 1024)."""
    t = topic_of(o)
    s_ = SUBJECTS[o["subject"]]
    u = db.get_user(o["user_id"]) or {"user_id": o["user_id"], "username": o.get("username"),
                                      "first_name": "", "last_name": ""}
    name = uname(u)
    un = f" @{u['username']}" if u.get("username") else ""
    stats = db.user_order_stats(o["user_id"])
    total, done = sum(stats.values()), stats.get("done", 0)

    def build(topic_len, students_full, school_full):
        students = "، ".join(o["students"]) if students_full else f"{len(o['students'])} طلاب"
        school = (f"{o['school']} ({o['governorate']} - {o['area']})" if school_full else o["school"])
        topic = t["title"] if len(t["title"]) <= topic_len else t["title"][:topic_len] + "…"
        pay = "🎁 طلب مجاني (رصيد إحالة)" if o.get("free") else f"المحوّل منه: {o['phone']}"
        # (نص عادي، HTML) لكل سطر
        rows = [
            (f"🧾 طلب {o['code']} — {STATUS_AR.get(o['status'], o['status'])}",) * 2,
            (f"👤 الحساب: {name}{un}",
             f"👤 <b>الحساب:</b> <a href=\"tg://user?id={o['user_id']}\">{e(name)}</a>{e(un)}"),
            (f"🆔 ID: {o['user_id']}", f"🆔 <b>ID:</b> <code>{o['user_id']}</code>"),
            (f"📚 طلباته: {total} (مكتمل {done})",) * 2,
            (f"المادة: {s_['name']}",) * 2,
            (f"الموضوع: {topic}",) * 2,
            (f"المدرسة: {school}",) * 2,
            (f"المعلم: {o['teacher']}",) * 2,
            (f"الفريق: {o['team_name'] or 'بدون (طالب واحد)'}",) * 2,
            (f"الصفحات المطلوبة: {o.get('pages') or 25}",) * 2,
            (f"الطلاب: {students}",) * 2,
            (pay,) * 2,
            (f"المبلغ: {o['price']} جنيه",) * 2,
        ]
        plain = "\n".join(r[0] for r in rows)
        html_ = "\n".join(r[1] if len(r) > 1 and r[1] is not r[0] else e(r[0]) for r in rows)
        return plain, html_

    for args in ((90, True, True), (60, True, True), (60, False, True), (40, False, False)):
        plain, html_ = build(*args)
        if len(plain) <= 880:
            return html_
    return html_


async def send_admin_card(bot, o: dict):
    if not ADMIN_ID:
        log.error("ADMIN_CHAT_ID غير مضبوط")
        return
    caption = _admin_caption(o)
    try:
        if o.get("receipt_file_id"):
            await bot.send_photo(ADMIN_ID, o["receipt_file_id"], caption=caption, parse_mode=H,
                                 reply_markup=admin_kb(o))
        else:
            await bot.send_message(ADMIN_ID, caption, parse_mode=H, reply_markup=admin_kb(o),
                                   disable_web_page_preview=True)
    except TelegramError as exc:
        log.error("تعذر إرسال الطلب للأدمن (هل ضغط الأدمن Start على البوت؟): %s", exc)


async def edit_admin(q, status_line: str, kb=None):
    """يضيف سطر الحالة أسفل الكارت مع الحفاظ على رابط الحساب (HTML)."""
    base = (q.message.caption_html if q.message.photo else q.message.text_html) or ""
    text = f"{base}\n\n{e(status_line)}"
    try:
        if q.message.photo:
            await q.edit_message_caption(caption=text, parse_mode=H, reply_markup=kb)
        else:
            await q.edit_message_text(text, parse_mode=H, reply_markup=kb, disable_web_page_preview=True)
    except TelegramError as exc:
        log.warning("edit_admin: %s", exc)


async def admin_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if q.from_user.id != ADMIN_ID:
        await q.answer("غير مصرح", show_alert=True)
        return
    _, action, code = q.data.split(":", 2)
    o = db.get_order(code)
    if not o:
        await q.answer("الطلب غير موجود", show_alert=True)
        return

    if action in ("ok", "retry"):
        if not db.claim_generation(code):
            await q.answer("تمت معالجة هذا الطلب بالفعل", show_alert=True)
            return
        await q.answer("جاري التوليد…")
        await edit_admin(q, "⚙️ تم القبول وجاري التوليد...")
        context.application.create_task(process_order(context.application, code))
        await referral_purchase(context.bot, o)
    elif action == "no":
        if not db.reject_order(code):
            await q.answer("لا يمكن رفض هذا الطلب الآن", show_alert=True)
            return
        await q.answer("تم الرفض")
        await edit_admin(q, "❌ تم رفض الطلب")
        try:
            await context.bot.send_message(
                o["chat_id"],
                f"❌ تعذّر قبول طلبك <code>{code}</code> لأنه لم يتم التحقق من التحويل.\n"
                "يمكنك إنشاء طلب جديد بإيصال صحيح عبر /start.",
                parse_mode=H,
            )
        except TelegramError:
            pass
    elif action == "send":
        await q.answer("جاري الإرسال…")
        ok = await send_files(context.bot, o["chat_id"], code)
        await context.bot.send_message(ADMIN_ID, "📤 تم الإرسال للطالب." if ok else "⚠️ تعذر الإرسال.")


ORAL_FILENAME = "دليل_المناقشة_الشفوية.pdf"


async def ensure_files(code: str):
    """يرجع [docx البحث، pdf البحث، pdf دليل المناقشة] ويعيد بناءها لو اختفت."""
    o = db.get_order(code)
    paths = [o.get("docx_path"), o.get("pdf_path"), o.get("oral_path")]
    if all(paths) and all(os.path.exists(p) for p in paths):
        return paths
    if not o["content"]:
        return None
    # الملفات اختفت (نشر جديد على Railway مثلاً) أو طلب قديم بملفين، فنعيد البناء من المحتوى المحفوظ
    content = json.loads(o["content"])
    docx_path, pdf_path, oral_path = await asyncio.to_thread(
        doc_builder.build_documents, build_info(o), content, OUT_DIR
    )
    db.save_result(code, content, docx_path, pdf_path, oral_path)
    return [docx_path, pdf_path, oral_path]


async def send_files(bot, chat_id: int, code: str, caption: str = None) -> bool:
    try:
        paths = await ensure_files(code)
        if not paths:
            return False
        names = [f"Research_{code}.docx", f"Research_{code}.pdf", ORAL_FILENAME]
        for i, (p, name) in enumerate(zip(paths, names)):
            with open(p, "rb") as f:
                await bot.send_document(
                    chat_id, f, filename=name,
                    caption=caption if (caption and i == 0) else None,
                )
        return True
    except Exception as exc:  # noqa: BLE001
        log.exception("send_files(%s) failed: %s", code, exc)
        return False


GEN_CONCURRENCY = max(1, int(os.getenv("GEN_CONCURRENCY", "2") or 2))
AUTO_RETRIES = max(1, int(os.getenv("AUTO_RETRIES", "3") or 3))        # محاولات تلقائية عند ضغط جوجل
AUTO_RETRY_WAIT = max(30, int(os.getenv("AUTO_RETRY_WAIT", "180") or 180))  # ثواني بين المحاولات
_gen_sem = None


def _get_sem() -> asyncio.Semaphore:
    global _gen_sem
    if _gen_sem is None:
        _gen_sem = asyncio.Semaphore(GEN_CONCURRENCY)
    return _gen_sem


async def process_order(app: Application, code: str):
    """طابور: لا يشتغل أكثر من GEN_CONCURRENCY بحث في نفس الوقت، والباقي ينتظر دوره."""
    sem = _get_sem()
    if sem.locked():
        try:
            await app.bot.send_message(
                ADMIN_ID, f"⏳ الطلب {code} في الطابور وسيبدأ تلقائياً عند انتهاء طلب شغّال."
            )
        except TelegramError:
            pass
    async with sem:
        await _process_order_inner(app, code)


async def _process_order_inner(app: Application, code: str):
    o = db.get_order(code)
    info = build_info(o)
    try:
        content = None
        for attempt in range(1, AUTO_RETRIES + 1):
            try:
                content = await ai_generator.generate_research(info)
                break
            except Exception as exc:  # noqa: BLE001
                if attempt >= AUTO_RETRIES or not ai_generator.is_transient_error(exc):
                    raise
                log.warning("%s: ضغط على جوجل، إعادة تلقائية %d/%d", code, attempt, AUTO_RETRIES)
                try:
                    await app.bot.send_message(
                        ADMIN_ID,
                        f"⏳ {code}: جوجل مزدحمة. سأعيد المحاولة تلقائياً بعد "
                        f"{AUTO_RETRY_WAIT // 60} دقائق (المحاولة {attempt + 1}/{AUTO_RETRIES}). "
                        "الأجزاء المكتملة محفوظة ولن تضيع.",
                    )
                except TelegramError:
                    pass
                await asyncio.sleep(AUTO_RETRY_WAIT)
        docx_path, pdf_path, oral_path = await asyncio.to_thread(
            doc_builder.build_documents, info, content, OUT_DIR
        )
        db.save_result(code, content, docx_path, pdf_path, oral_path)
        sent = await send_files(
            app.bot, o["chat_id"], code,
            caption=(
                f"🎉 مبروك! بحثك رقم {code} جاهز.\n"
                "📎 ستصلك 3 ملفات: البحث Word، والبحث PDF للطباعة والتسليم، "
                "ودليل المناقشة الشفوية PDF للمذاكرة قبل التقييم. بالتوفيق!"
            ),
        )
        if not sent:
            raise RuntimeError("تعذر إرسال الملفات للطالب")
        db.set_status(code, "done")
        wc = content.get("word_count")
        lay = info.get("layout") or {}
        pg = ""
        if lay:
            pg = f" | PDF: {lay.get('pages')} صفحة"
            if lay.get("min_fill", 1) < 0.8:
                pg += f" ⚠️ فيه صفحة مملوءة {int(lay['min_fill'] * 100)}% فقط، راجعها"
            if lay.get("pages") != lay.get("target"):
                pg += f" (المطلوب {lay.get('target')})"
        if ai_generator.used_backup(code):
            pg += " | 🟡 بعض الأجزاء اتكتبت بالبديل Z.AI، راجع البحث"
        await app.bot.send_message(
            ADMIN_ID,
            f"✅ تم توليد وإرسال البحث {code} للطالب." + (f" (حوالي {wc} كلمة)" if wc else "") + pg,
        )
    except Exception as exc:  # noqa: BLE001
        log.exception("process_order(%s) failed", code)
        db.set_status(code, "failed")
        kb = Markup([[Btn("🔁 إعادة المحاولة", callback_data=f"adm:retry:{code}")]])
        try:
            await app.bot.send_message(ADMIN_ID, f"⚠️ فشل توليد الطلب {code}:\n{exc}", reply_markup=kb)
        except TelegramError:
            pass


async def admin_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    if not context.args:
        st = db.stats()
        text = (
            "📊 <b>إحصائيات سريعة</b>\n"
            f"💰 إجمالي المبالغ المقبولة: <b>{st['total_egp']}</b> جنيه\n"
            f"⏳ طلبات معلقة: <b>{st['pending']}</b>\n"
            f"✅ طلبات مكتملة: <b>{st['done']}</b>\n"
        )
        uc = db.user_counts()
        text += f"👥 المستخدمون: <b>{uc['users']}</b> (محظور: {uc['banned']})\n"
        if st["failed"]:
            text += f"⚠️ طلبات فشل توليدها: <b>{st['failed']}</b>\n"
        text += (
            "\n🔎 للبحث عن طلب: <code>/admin ORD-XXXXXX</code> أو <code>/admin 01xxxxxxxxx</code>\n"
            "👥 المستخدمون: <code>/users</code>\n"
            "👤 مستخدم: <code>/user ID</code> أو <code>/user @username</code>\n"
            "🚫 حظر: <code>/ban ID</code>  |  ✅ فك: <code>/unban ID</code>"
        )
        await say(update, context, text)
        return
    term = " ".join(context.args).translate(AR_DIGITS).strip()
    if term.upper().startswith("ORD-"):
        o = db.get_order(term.upper())
        orders = [o] if o else []
    else:
        orders = db.orders_by_phone(term)
    if not orders:
        await say(update, context, "لا توجد نتائج.")
        return
    for o in orders[:10]:
        await send_admin_card(context.bot, o)


# ----------------------------------------------------------------------
# تتبع المستخدمين والحظر وإدارتهم (للأدمن)
# ----------------------------------------------------------------------
def _tz():
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo("Africa/Cairo")
    except Exception:  # noqa: BLE001
        from datetime import timedelta, timezone
        return timezone(timedelta(hours=2))


def fmt_ts(ts) -> str:
    if not ts:
        return "—"
    from datetime import datetime
    return datetime.fromtimestamp(ts, _tz()).strftime("%Y-%m-%d %H:%M")


def uname(u: dict) -> str:
    n = " ".join(x for x in (u.get("first_name"), u.get("last_name")) if x).strip()
    if n:
        return n
    return ("@" + u["username"]) if u.get("username") else str(u["user_id"])


def user_link(u: dict) -> str:
    return f'<a href="tg://user?id={u["user_id"]}">{e(uname(u))}</a>'


async def track_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """يسجّل كل مستخدم، ويمنع المحظورين من أي تفاعل مع البوت."""
    user = update.effective_user
    if not user or user.is_bot:
        return
    is_new = db.upsert_user(user.id, user.username, user.first_name, user.last_name)
    if is_new and update.message and update.message.text:
        m = re.match(r"^/start(?:@\w+)?\s+ref_(\d+)", update.message.text.strip())
        if m:
            db.add_referral(int(m.group(1)), user.id)
    if user.id != ADMIN_ID and db.is_banned(user.id):
        try:
            if update.callback_query:
                await update.callback_query.answer("🚫 تم حظرك من استخدام هذا البوت.", show_alert=True)
            elif update.effective_message:
                await update.effective_message.reply_text("🚫 تم حظرك من استخدام هذا البوت.")
        except TelegramError:
            pass
        raise ApplicationHandlerStop


USERS_PAGE = 15


def users_page(page: int):
    c = db.user_counts()
    total = c["users"]
    pages = max(1, (total + USERS_PAGE - 1) // USERS_PAGE)
    page = max(0, min(page, pages - 1))
    rows = db.list_users(page * USERS_PAGE, USERS_PAGE)
    lines = []
    for i, u in enumerate(rows, page * USERS_PAGE + 1):
        un = f" @{e(u['username'])}" if u.get("username") else ""
        ban = " 🚫" if u["banned"] else ""
        lines.append(
            f"{i}. {user_link(u)}{un}{ban}\n"
            f"   🆔 <code>{u['user_id']}</code> | 🧾 {u['total']} (✅ {u['done'] or 0})"
        )
    text = (
        f"👥 <b>المستخدمون:</b> {total} (محظور: {c['banned']})\n"
        f"صفحة {page + 1}/{pages}\n\n"
        + ("\n".join(lines) if lines else "لا يوجد مستخدمون بعد.")
        + "\n\nلتفاصيل مستخدم: <code>/user ID</code>"
    )
    nav = []
    if page > 0:
        nav.append(Btn("◀️ السابق", callback_data=f"usr:p:{page - 1}"))
    if page < pages - 1:
        nav.append(Btn("التالي ▶️", callback_data=f"usr:p:{page + 1}"))
    return text, (Markup([nav]) if nav else None)


def user_card(u: dict):
    st = db.user_order_stats(u["user_id"])
    total = sum(st.values())
    pending = st.get("pending", 0) + st.get("approved", 0)
    un = f"@{e(u['username'])}" if u.get("username") else "—"
    state = "🚫 محظور" if u["banned"] else "✅ نشط"
    text = (
        f"👤 <b>{user_link(u)}</b>\n"
        f"🆔 <code>{u['user_id']}</code>\n"
        f"🔗 اليوزر: {un}\n"
        f"📅 أول دخول: {fmt_ts(u['first_seen'])}\n"
        f"⏱️ آخر نشاط: {fmt_ts(u['last_seen'])}\n"
        f"الحالة: {state}\n"
        f"🧾 <b>الأبحاث:</b> {total} طلب — ✅ مكتمل {st.get('done', 0)} | ⏳ معلق {pending} | "
        f"❌ مرفوض {st.get('rejected', 0)} | ⚠️ فشل {st.get('failed', 0)}"
    )
    rs = db.referral_stats(u["user_id"])
    text += (f"\n🎁 إحالات: محتسبة {rs['valid']} | بانتظار الشراء {rs['joined']} | "
             f"لم يشتركوا {rs['pending']} | غير محتسبة {rs['duplicate']} | رصيد مجاني {rs['credits']}")
    by = db.referrer_of(u["user_id"])
    if by:
        text += f"\n👥 جاء عن طريق: <code>{by['referrer_id']}</code> ({by['status']})"
    if u["banned"]:
        kb = Markup([[Btn("✅ فك الحظر", callback_data=f"usr:unban:{u['user_id']}")]])
    else:
        kb = Markup([[Btn("🚫 حظر", callback_data=f"usr:ban:{u['user_id']}")]])
    return text, kb


def resolve_user(term: str):
    term = term.strip().translate(AR_DIGITS)
    if re.fullmatch(r"\d{5,}", term):
        return db.get_user(int(term))
    return db.find_user(term)


async def users_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    page = 0
    if context.args and context.args[0].isdigit():
        page = max(0, int(context.args[0]) - 1)
    text, kb = users_page(page)
    await say(update, context, text, kb)


async def user_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    if not context.args:
        await say(update, context, "الاستخدام: <code>/user ID</code> أو <code>/user @username</code>")
        return
    u = resolve_user(" ".join(context.args))
    if not u:
        await say(update, context, "لا يوجد مستخدم بهذه البيانات (يظهر هنا فقط من دخل البوت).")
        return
    text, kb = user_card(u)
    await say(update, context, text, kb)


async def _ban_common(update, context, flag: bool):
    if update.effective_user.id != ADMIN_ID:
        return
    if not context.args:
        cmd = "ban" if flag else "unban"
        await say(update, context, f"الاستخدام: <code>/{cmd} ID</code> أو <code>/{cmd} @username</code>")
        return
    u = resolve_user(" ".join(context.args))
    if not u:
        await say(update, context, "لا يوجد مستخدم بهذه البيانات.")
        return
    if u["user_id"] == ADMIN_ID:
        await say(update, context, "لا يمكن حظر الأدمن.")
        return
    db.set_banned(u["user_id"], flag)
    text, kb = user_card(db.get_user(u["user_id"]))
    await say(update, context, ("🚫 تم الحظر.\n\n" if flag else "✅ تم فك الحظر.\n\n") + text, kb)


async def ban_cmd(update, context):
    await _ban_common(update, context, True)


async def unban_cmd(update, context):
    await _ban_common(update, context, False)


async def usr_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if q.from_user.id != ADMIN_ID:
        await q.answer("غير مصرح", show_alert=True)
        return
    parts = q.data.split(":")
    action = parts[1]
    try:
        if action == "p":
            text, kb = users_page(int(parts[2]))
            await q.answer()
            await q.edit_message_text(text, parse_mode=H, reply_markup=kb, disable_web_page_preview=True)
            return
        uid = int(parts[2])
        if uid == ADMIN_ID:
            await q.answer("لا يمكن حظر الأدمن", show_alert=True)
            return
        db.set_banned(uid, action == "ban")
        u = db.get_user(uid)
        if not u:
            await q.answer("المستخدم غير موجود", show_alert=True)
            return
        await q.answer("🚫 تم الحظر" if action == "ban" else "✅ تم فك الحظر")
        text, kb = user_card(u)
        await q.edit_message_text(text, parse_mode=H, reply_markup=kb, disable_web_page_preview=True)
    except TelegramError as exc:
        log.warning("usr_cb: %s", exc)


# ----------------------------------------------------------------------
# استرجاع الأبحاث السابقة
# ----------------------------------------------------------------------
async def recover_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not await gate(update, context):
        return ConversationHandler.END
    await strip_kb(q)
    await say(update, context,
              "📂 أرسل <b>رقم الهاتف</b> (11 رقماً) الذي حوّلت منه، أو <b>كود الطلب</b> مثل <code>ORD-AB12CD</code>:")
    return RECOVER


async def got_recover(update, context):
    term = (update.message.text or "").translate(AR_DIGITS)
    term = re.sub(r"\s", "", term)
    if re.fullmatch(r"01\d{9}", term):
        orders = db.orders_by_phone(term)
    elif term.upper().startswith("ORD-"):
        o = db.get_order(term.upper())
        orders = [o] if o else []
    else:
        await say(update, context, "⚠️ أرسل رقم هاتف من 11 رقماً أو كود طلب يبدأ بـ ORD-.")
        return RECOVER
    if not orders:
        await say(update, context, "لا توجد أبحاث مسجلة بهذه البيانات. أرسل /start للعودة.")
        return ConversationHandler.END
    lines = [
        f"• <code>{o['code']}</code> — {e(topic_of(o)['title'])}\n   {STATUS_AR.get(o['status'], o['status'])}"
        for o in orders
    ]
    await say(update, context, "📂 <b>أبحاثك المسجلة:</b>\n\n" + "\n\n".join(lines))
    done = [o for o in orders if o["status"] == "done"][:5]
    if done:
        await say(update, context, "⏳ جاري إرسال الملفات الجاهزة...")
        for o in done:
            ok = await send_files(context.bot, update.effective_chat.id, o["code"],
                                  caption=f"📎 بحث {o['code']}")
            if not ok:
                await say(update, context, f"⚠️ تعذر إرسال ملفات {o['code']} الآن، حاول لاحقاً.")
    return ConversationHandler.END


async def on_error(update, context: ContextTypes.DEFAULT_TYPE):
    log.error("Unhandled error", exc_info=context.error)


# ----------------------------------------------------------------------
def main():
    if not TOKEN:
        raise SystemExit("TELEGRAM_BOT_TOKEN غير مضبوط")
    db.init_db()
    os.makedirs(OUT_DIR, exist_ok=True)
    stuck = db.reset_stuck()

    async def post_init(application: Application):
        if stuck and ADMIN_ID:
            try:
                await application.bot.send_message(
                    ADMIN_ID,
                    "⚠️ تمت إعادة تشغيل البوت أثناء توليد هذه الطلبات: "
                    + "، ".join(stuck)
                    + "\nأرسل /admin ثم كود الطلب واضغط 🔁 إعادة المحاولة.",
                )
            except TelegramError:
                pass

    app = Application.builder().token(TOKEN).post_init(post_init).build()
    text_only = filters.TEXT & ~filters.COMMAND

    conv = ConversationHandler(
        entry_points=[
            CommandHandler("start", start),
            CallbackQueryHandler(new_cb, pattern=r"^menu:new$"),
            CallbackQueryHandler(recover_cb, pattern=r"^menu:recover$"),
        ],
        states={
            MENU: [CallbackQueryHandler(new_cb, pattern=r"^menu:new$"),
                   CallbackQueryHandler(recover_cb, pattern=r"^menu:recover$")],
            SUBJECT: [CallbackQueryHandler(on_subject, pattern=r"^sub:"),
                       CallbackQueryHandler(review_back_cb, pattern=r"^rv:(back|edit)$")],
            TOPIC: [CallbackQueryHandler(on_topic, pattern=r"^top:(\d+|custom)$"),
                    CallbackQueryHandler(new_cb, pattern=r"^back:sub$"),
                    CallbackQueryHandler(review_back_cb, pattern=r"^rv:(back|edit)$")],
            CUSTOM_TITLE: [MessageHandler(text_only, got_ctitle)],
            CUSTOM_Q: [MessageHandler(text_only, got_cq)],
            CUSTOM_AXES: [MessageHandler(text_only, got_caxes)],
            MODE: [CallbackQueryHandler(mode_cb, pattern=r"^(mode:(team|solo|single)|one:\d)$")],
            GOV: [MessageHandler(text_only, got_gov)],
            AREA: [MessageHandler(text_only, got_area)],
            SCHOOL: [MessageHandler(text_only, got_school)],
            TEACHER: [MessageHandler(text_only, got_teacher)],
            TEAM_COUNT: [CallbackQueryHandler(got_count, pattern=r"^cnt:[2345]$"),
                         CallbackQueryHandler(review_back_cb, pattern=r"^rv:(back|edit)$")],
            NAMES: [MessageHandler(text_only, got_name)],
            TEAM_NAME: [CallbackQueryHandler(skip_team_name, pattern=r"^team:skip$"),
                        MessageHandler(text_only, got_team_name)],
            DIST: [CallbackQueryHandler(dist_cb, pattern=r"^dist:(auto|manual)$"),
                  CallbackQueryHandler(review_back_cb, pattern=r"^rv:(back|edit)$")],
            MANUAL: [CallbackQueryHandler(manual_cb, pattern=r"^asg:\d$")],
            PHONE: [CallbackQueryHandler(use_free_cb, pattern=r"^ref:use$"),
                    MessageHandler(text_only, got_phone),
                    CallbackQueryHandler(review_back_cb, pattern=r"^rv:(back|edit)$")],
            RECEIPT: [CallbackQueryHandler(edit_phone_cb, pattern=r"^edit:phone$"),
                      CallbackQueryHandler(use_free_cb, pattern=r"^ref:use$"),
                      CallbackQueryHandler(review_back_cb, pattern=r"^rv:(back|edit)$"),
                      MessageHandler(filters.PHOTO, got_receipt),
                      MessageHandler(~filters.COMMAND, need_photo)],
            RECOVER: [MessageHandler(text_only, got_recover)],
            REVIEW: [CallbackQueryHandler(
                review_cb, pattern=r"^rv:(ok|gov|area|school|teacher|team|names|dist|count|topic|pages)$")],
            EDIT_FIELD: [MessageHandler(text_only, got_field), CallbackQueryHandler(review_back_cb, pattern=r"^rv:(back|edit)$")],
            EDIT_NAME_PICK: [CallbackQueryHandler(pick_name_cb, pattern=r"^rn:\d$"), CallbackQueryHandler(review_back_cb, pattern=r"^rv:(back|edit)$")],
            EDIT_NAME: [MessageHandler(text_only, got_new_name), CallbackQueryHandler(review_back_cb, pattern=r"^rv:(back|edit)$")],
        },
        fallbacks=[
            CommandHandler("start", start),
            CommandHandler("cancel", cancel),
            CallbackQueryHandler(new_cb, pattern=r"^menu:new$"),
            CallbackQueryHandler(recover_cb, pattern=r"^menu:recover$"),
        ],
        allow_reentry=True,
    )
    app.add_handler(TypeHandler(Update, track_user), group=-1)
    app.add_handler(conv)
    app.add_handler(CommandHandler("admin", admin_cmd))
    app.add_handler(CommandHandler("ref", ref_cmd))
    app.add_handler(CallbackQueryHandler(ref_cb, pattern=r"^menu:ref$"))
    app.add_handler(CommandHandler("users", users_cmd))
    app.add_handler(CommandHandler("user", user_cmd))
    app.add_handler(CommandHandler("ban", ban_cmd))
    app.add_handler(CommandHandler("unban", unban_cmd))
    app.add_handler(CallbackQueryHandler(usr_cb, pattern=r"^usr:"))
    app.add_handler(CallbackQueryHandler(admin_cb, pattern=r"^adm:"))
    app.add_handler(CallbackQueryHandler(fs_check_cb, pattern=r"^fs:check$"))
    app.add_error_handler(on_error)

    log.info("Bot is running…")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
