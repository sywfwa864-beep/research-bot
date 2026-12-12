# -*- coding: utf-8 -*-
"""بوت تليجرام لتوليد الأبحاث المدرسية (Word + PDF) مع الدفع بفودافون كاش ولوحة أدمن."""
import asyncio
import html
import json
import logging
import os
import random
import re

from telegram import InlineKeyboardButton as Btn, InlineKeyboardMarkup as Markup, Update
from telegram.constants import ParseMode
from telegram.error import TelegramError
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

import ai_generator
import database as db
import doc_builder
from topics import SUBJECTS

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s", level=logging.INFO
)
logging.getLogger("httpx").setLevel(logging.WARNING)  # حتى لا يظهر توكن البوت في اللوج
log = logging.getLogger("bot")

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
ADMIN_ID = int(os.getenv("ADMIN_CHAT_ID", "0") or 0)
VODA = os.getenv("VODAFONE_CASH_NUMBER", "01039242343")
PRICE = int(os.getenv("PRICE_EGP", "30"))
OUT_DIR = os.path.join(db.DATA_DIR, "outputs")

(MENU, SUBJECT, TOPIC, GOV, AREA, SCHOOL, TEACHER, TEAM_COUNT, NAMES,
 TEAM_NAME, DIST, MANUAL, PHONE, RECEIPT, RECOVER) = range(15)

H = ParseMode.HTML
ORD = ["الأول", "الثاني", "الثالث", "الرابع", "الخامس"]
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

TEAM_NAMES = {
    "ar": ["فريق رواد المعرفة", "فريق نبراس العلم", "فريق مشكاة", "فريق بُناة المستقبل",
           "فريق الباحثون الواعدون", "فريق أولو الألباب"],
    "en": ["The Inquirers", "Pioneers of Knowledge", "The Insight Team",
           "Bright Minds Research Team", "The Curious Collective"],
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


def clean_text(update: Update, minlen=2, maxlen=80):
    t = " ".join((update.message.text or "").split())
    return t if minlen <= len(t) <= maxlen else None


def topic_of(o: dict) -> dict:
    return SUBJECTS[o["subject"]]["topics"][o["topic_idx"]]


def build_info(o: dict) -> dict:
    s = SUBJECTS[o["subject"]]
    t = s["topics"][o["topic_idx"]]
    return dict(
        code=o["code"], lang=s["lang"], subject_name=s["name"],
        topic_title=t["title"], question=t["question"], axes=t["axes"],
        governorate=o["governorate"], area=o["area"], school=o["school"],
        teacher=o["teacher"], students=o["students"], team_name=o["team_name"],
        assignments=o["assignments"],
    )


# ----------------------------------------------------------------------
# القائمة الرئيسية
# ----------------------------------------------------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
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
def subject_kb():
    return Markup([
        [Btn("📖 اللغة العربية", callback_data="sub:ar")],
        [Btn("🔤 اللغة الإنجليزية", callback_data="sub:en")],
        [Btn("🏛️ التاريخ الوطني", callback_data="sub:hi")],
    ])


async def new_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    context.user_data.clear()
    try:
        await q.edit_message_text("📚 <b>اختر المادة:</b>", parse_mode=H, reply_markup=subject_kb())
    except TelegramError:
        await say(update, context, "📚 <b>اختر المادة:</b>", subject_kb())
    return SUBJECT


async def on_subject(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    key = q.data.split(":")[1]
    context.user_data["subject"] = key
    subj = SUBJECTS[key]
    lines = [f"{i + 1}. {e(t['title'])}" for i, t in enumerate(subj["topics"])]
    text = f"📌 <b>{e(subj['name'])}</b>\nاختر رقم الموضوع:\n\n" + "\n".join(lines)
    nums = [Btn(str(i + 1), callback_data=f"top:{i}") for i in range(len(subj["topics"]))]
    rows = [nums[:5], nums[5:], [Btn("🔙 رجوع", callback_data="back:sub")]]
    await q.edit_message_text(text, parse_mode=H, reply_markup=Markup(rows))
    return TOPIC


async def on_topic(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    idx = int(q.data.split(":")[1])
    ud = context.user_data
    ud["topic_idx"] = idx
    t = SUBJECTS[ud["subject"]]["topics"][idx]
    axes = "\n".join(f"{i + 1}. {e(a)}" for i, a in enumerate(t["axes"]))
    await q.edit_message_text(
        f"✅ <b>الموضوع:</b> {e(t['title'])}\n\n❓ {e(t['question'])}\n\n📌 <b>المحاور:</b>\n{axes}",
        parse_mode=H,
    )
    await say(update, context, "🏫 اكتب اسم <b>المحافظة</b>:")
    return GOV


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
    context.user_data["school"] = t
    await say(update, context, "👨‍🏫 اكتب اسم <b>معلم المادة المشرف</b>:")
    return TEACHER


async def got_teacher(update, context):
    t = clean_text(update)
    if not t:
        await say(update, context, "من فضلك اكتب اسم المعلم بشكل صحيح.")
        return TEACHER
    context.user_data["teacher"] = t
    kb = Markup([[Btn("3 طلاب", callback_data="cnt:3"),
                  Btn("4 طلاب", callback_data="cnt:4"),
                  Btn("5 طلاب", callback_data="cnt:5")]])
    await say(update, context, "👥 كم عدد أفراد الفريق؟", kb)
    return TEAM_COUNT


async def got_count(update, context):
    q = update.callback_query
    await q.answer()
    await strip_kb(q)
    n = int(q.data.split(":")[1])
    context.user_data["n"] = n
    context.user_data["students"] = []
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
    kb = Markup([[Btn("تخطي (اقتراح اسم تلقائي)", callback_data="team:skip")]])
    await say(update, context, "🏷️ اكتب <b>اسم الفريق</b> أو اضغط تخطي ليقترح البوت اسماً:", kb)
    return TEAM_NAME


async def ask_dist(update, context):
    kb = Markup([
        [Btn("🎲 توزيع تلقائي عادل", callback_data="dist:auto")],
        [Btn("✍️ توزيع يدوي", callback_data="dist:manual")],
    ])
    await say(update, context, "📋 كيف تريد توزيع <b>المحاور الخمسة</b> على أفراد الفريق؟", kb)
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
        ud["assignments"] = [i % n for i in range(5)]
        return await preview_and_pay(update, context)
    ud["asg"] = []
    return await ask_axis(update, context)


async def ask_axis(update, context):
    ud = context.user_data
    i = len(ud["asg"])
    axis = SUBJECTS[ud["subject"]]["topics"][ud["topic_idx"]]["axes"][i]
    rows = [[Btn(name, callback_data=f"asg:{j}")] for j, name in enumerate(ud["students"])]
    await say(update, context,
              f"✍️ <b>المحور {i + 1} من 5</b>\n{e(axis)}\n\nمن الطالب المسؤول عنه؟", Markup(rows))
    return MANUAL


async def manual_cb(update, context):
    q = update.callback_query
    await q.answer()
    await strip_kb(q)
    ud = context.user_data
    ud["asg"].append(int(q.data.split(":")[1]))
    if len(ud["asg"]) < 5:
        return await ask_axis(update, context)
    if set(ud["asg"]) != set(range(ud["n"])):
        ud["asg"] = []
        await say(update, context, "⚠️ يجب أن يكون لكل طالب محور واحد على الأقل. لنعد التوزيع من البداية.")
        return await ask_axis(update, context)
    ud["assignments"] = ud["asg"]
    return await preview_and_pay(update, context)


async def preview_and_pay(update, context):
    ud = context.user_data
    s = SUBJECTS[ud["subject"]]
    t = s["topics"][ud["topic_idx"]]
    students = "\n".join(f"{i + 1}. {e(n)}" for i, n in enumerate(ud["students"]))
    tasks = "\n".join(
        f"{i + 1}. {e(a)}\n   ↳ 👤 <b>{e(ud['students'][ud['assignments'][i]])}</b>"
        for i, a in enumerate(t["axes"])
    )
    preview = (
        "📄 <b>معاينة صفحة الغلاف (مجانية)</b>\n"
        "━━━━━━━━━━━━━━\n"
        f"🏫 <b>مدرسة {e(ud['school'])}</b>\n"
        f"📍 محافظة {e(ud['gov'])} — إدارة {e(ud['area'])} التعليمية\n"
        f"📚 المادة: {e(s['name'])}\n"
        f"🎯 الموضوع: <b>{e(t['title'])}</b>\n"
        f"🏷️ الفريق: {e(ud['team_name'])}\n"
        f"👨‍🏫 المعلم المشرف: {e(ud['teacher'])}\n\n"
        f"👥 <b>أعضاء الفريق</b>\n{students}\n\n"
        "📋 <b>جدول توزيع المهام</b>\n"
        f"{tasks}"
    )
    await say(update, context, preview)
    await say(
        update, context,
        f"💳 للحصول على البحث كاملاً بصيغتي Word و PDF جاهزاً للطباعة، يرجى تحويل مبلغ "
        f"<b>{PRICE} جنيهاً</b> على رقم فودافون كاش: <code>{e(VODA)}</code>\n\n"
        "ثم أرسل الآن <b>رقم الهاتف (11 رقماً)</b> الذي قمت بالتحويل منه.",
    )
    return PHONE


async def got_phone(update, context):
    phone = (update.message.text or "").translate(AR_DIGITS)
    phone = re.sub(r"[\s\-+]", "", phone)
    if not re.fullmatch(r"01\d{9}", phone):
        await say(update, context, "⚠️ الرقم غير صحيح. أرسل رقماً مكوناً من 11 رقماً يبدأ بـ 01.")
        return PHONE
    context.user_data["phone"] = phone
    await say(update, context, "📸 أرسل الآن <b>صورة (سكرين شوت) لإيصال التحويل</b>.")
    return RECEIPT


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


async def send_admin_card(bot, o: dict):
    if not ADMIN_ID:
        log.error("ADMIN_CHAT_ID غير مضبوط")
        return
    t = topic_of(o)
    s = SUBJECTS[o["subject"]]
    caption = (
        f"🧾 طلب {o['code']} — {STATUS_AR.get(o['status'], o['status'])}\n"
        f"المادة: {s['name']}\n"
        f"الموضوع: {t['title']}\n"
        f"المدرسة: {o['school']} ({o['governorate']} - {o['area']})\n"
        f"المعلم: {o['teacher']}\n"
        f"الفريق: {o['team_name']}\n"
        f"الطلاب: {'، '.join(o['students'])}\n"
        f"المحوّل منه: {o['phone']}\n"
        f"المبلغ: {o['price']} جنيه"
    )[:1000]
    try:
        await bot.send_photo(ADMIN_ID, o["receipt_file_id"], caption=caption,
                             reply_markup=admin_kb(o))
    except TelegramError as exc:
        log.error("تعذر إرسال الطلب للأدمن (هل ضغط الأدمن Start على البوت؟): %s", exc)


async def edit_admin(q, status_line: str, kb=None):
    base = (q.message.caption or q.message.text or "")[:900]
    text = f"{base}\n\n{status_line}"
    try:
        if q.message.photo:
            await q.edit_message_caption(caption=text, reply_markup=kb)
        else:
            await q.edit_message_text(text, reply_markup=kb)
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


async def process_order(app: Application, code: str):
    o = db.get_order(code)
    info = build_info(o)
    try:
        content = await ai_generator.generate_research(info)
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
        await app.bot.send_message(ADMIN_ID, f"✅ تم توليد وإرسال البحث {code} للطالب.")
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
        if st["failed"]:
            text += f"⚠️ طلبات فشل توليدها: <b>{st['failed']}</b>\n"
        text += "\n🔎 للبحث: <code>/admin ORD-XXXXXX</code> أو <code>/admin 01xxxxxxxxx</code>"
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
# استرجاع الأبحاث السابقة
# ----------------------------------------------------------------------
async def recover_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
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
            SUBJECT: [CallbackQueryHandler(on_subject, pattern=r"^sub:")],
            TOPIC: [CallbackQueryHandler(on_topic, pattern=r"^top:\d+$"),
                    CallbackQueryHandler(new_cb, pattern=r"^back:sub$")],
            GOV: [MessageHandler(text_only, got_gov)],
            AREA: [MessageHandler(text_only, got_area)],
            SCHOOL: [MessageHandler(text_only, got_school)],
            TEACHER: [MessageHandler(text_only, got_teacher)],
            TEAM_COUNT: [CallbackQueryHandler(got_count, pattern=r"^cnt:[345]$")],
            NAMES: [MessageHandler(text_only, got_name)],
            TEAM_NAME: [CallbackQueryHandler(skip_team_name, pattern=r"^team:skip$"),
                        MessageHandler(text_only, got_team_name)],
            DIST: [CallbackQueryHandler(dist_cb, pattern=r"^dist:(auto|manual)$")],
            MANUAL: [CallbackQueryHandler(manual_cb, pattern=r"^asg:\d$")],
            PHONE: [MessageHandler(text_only, got_phone)],
            RECEIPT: [MessageHandler(filters.PHOTO, got_receipt),
                      MessageHandler(~filters.COMMAND, need_photo)],
            RECOVER: [MessageHandler(text_only, got_recover)],
        },
        fallbacks=[
            CommandHandler("start", start),
            CommandHandler("cancel", cancel),
            CallbackQueryHandler(new_cb, pattern=r"^menu:new$"),
            CallbackQueryHandler(recover_cb, pattern=r"^menu:recover$"),
        ],
        allow_reentry=True,
    )
    app.add_handler(conv)
    app.add_handler(CommandHandler("admin", admin_cmd))
    app.add_handler(CallbackQueryHandler(admin_cb, pattern=r"^adm:"))
    app.add_error_handler(on_error)

    log.info("Bot is running…")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
