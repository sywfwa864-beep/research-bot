# -*- coding: utf-8 -*-
"""توليد البحث الأكاديمي عبر Gemini API وإرجاعه كبنية JSON منظمة."""
import asyncio
import json
import logging
import os
import re

from google import genai
from google.genai import types

log = logging.getLogger("ai_generator")

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
MIN_AXIS_WORDS = 280      # الحد المقبول لكل محور (المطلوب 300+)
MAX_ATTEMPTS = 3
GEN_TIMEOUT = 180         # ثواني لكل محاولة توليد

_client = None


def _get_client():
    global _client
    if _client is None:
        _client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return _client


# ----------------------------------------------------------------------
# البرومبتات
# ----------------------------------------------------------------------
_SCHEMA_AR = """
أخرج JSON صالحاً فقط (بدون أي نص خارجه وبدون علامات ```) بالشكل التالي بالضبط:
{
  "intro": ["فقرة", "فقرة"],
  "axes": [ {"paragraphs": ["فقرة", "فقرة", "فقرة"]}, ... خمسة عناصر بنفس ترتيب المحاور ... ],
  "applied": {"title": "عنوان الجانب التطبيقي", "paragraphs": ["فقرة", "..."]},
  "conclusion": ["فقرة", "فقرة"],
  "recommendations": ["توصية", "..."],
  "references": ["مرجع", "..."],
  "oral": [ {"role_summary": "ملخص دور الطالب وما أنجزه", "qa": [ {"question": "سؤال", "answer": "إجابة"}, ... أربعة أسئلة ... ]}, ... عنصر لكل طالب بنفس ترتيب أسمائهم ... ]
}
"""

_SCHEMA_EN = """
Return valid JSON only (no text outside it, no ``` fences) in exactly this shape:
{
  "intro": ["paragraph", "paragraph"],
  "axes": [ {"paragraphs": ["paragraph", "paragraph", "paragraph"]}, ... five items in the same order as the research questions ... ],
  "applied": {"title": "Applied component title", "paragraphs": ["paragraph", "..."]},
  "conclusion": ["paragraph", "paragraph"],
  "recommendations": ["recommendation", "..."],
  "references": ["reference", "..."],
  "oral": [ {"role_summary": "what this student did in the research", "qa": [ {"question": "question", "answer": "answer"}, ... four items ... ]}, ... one item per student in the same order as their names ... ]
}
"""


def _prompt_ar(info: dict) -> str:
    n = len(info["students"])
    names = "، ".join(info["students"])
    assign = "\n".join(
        f"{i + 1}) {a}\n   الطالب المسؤول: {info['students'][info['assignments'][i]]}"
        for i, a in enumerate(info["axes"])
    )
    extra = ""
    if info["subject_name"] == "التاريخ الوطني":
        extra = "التزم بالدقة التاريخية الكاملة، واذكر الأحداث والشخصيات والتواريخ المؤكدة فقط، مع التحليل والمقارنة والاستنتاج للإجابة عن عبارة «إلى أي مدى».\n"
    return f"""أنت معلم وباحث أكاديمي مصري خبير في مادة «{info['subject_name']}» للصف الثاني الثانوي (نظام البكالوريا المصرية). اكتب بحثاً مدرسياً رسمياً متكاملاً بلغة عربية فصيحة سليمة وأسلوب أكاديمي مناسب لطالب في المرحلة الثانوية.

بيانات البحث:
- الموضوع: {info['topic_title']}
- السؤال الرئيسي: {info['question']}
- أعضاء الفريق ({n}): {names}
- المحاور الخمسة وتوزيعها على الطلاب:
{assign}

قواعد صارمة:
1. المقدمة: لا تقل عن 150 كلمة، توضح أهمية البحث وتطرح السؤال الرئيسي.
2. كل محور من الخمسة: لا يقل عن 320 كلمة موزعة على 3 إلى 4 فقرات، ويجيب مباشرة عن نص المحور كما ورد، ويرتبط بالسؤال الرئيسي، ويحتوي على شرح وتحليل وأمثلة.
3. الجانب التطبيقي والتحليلي: فقرات تطبيقية مرتبطة بالمادة (استبيان مبسط بأسئلته وطريقة تحليله، أو تحليل نص، أو دراسة حالة) بحسب ما يناسب الموضوع. وإن ذكرت أرقاماً توضيحية فاذكر صراحةً أنها أمثلة استرشادية وليست نتائج حقيقية وأن على الفريق استبدالها بنتائجه الفعلية.
4. الخاتمة: فقرتان على الأقل تلخصان النتائج وتجيبان عن السؤال الرئيسي، ثم 5 توصيات عملية.
5. المراجع: من 6 إلى 8 مصادر، منها الكتاب المدرسي للمادة للصف الثاني الثانوي وبنك المعرفة المصري EKB ومصادر عامة موثوقة. لا تختلق عناوين كتب أو مؤلفين أو روابط أو أرقام صفحات؛ إن لم تكن متأكداً فاذكر الجهة أو الموقع العام فقط.
6. لا تختلق تواريخ أو أسماء أو إحصاءات أو اقتباسات. التزم بالمعلومات المؤكدة.
{extra}7. دليل المناقشة الشفوية: {n} عناصر بنفس ترتيب أسماء الطلاب. لكل طالب: role_summary من جملتين إلى ثلاث بصيغة المخاطب (تولّيت كذا وتناولت كذا وخلصت إلى كذا) توضح بدقة ما أنجزه داخل البحث بحسب محاوره هو فقط، ثم qa تضم 4 أسئلة فردية متوقعة من المعلم المشرف مبنية على محاور هذا الطالب تحديداً (تتدرج من سؤال مباشر إلى سؤال تحليلي)، ولكل سؤال إجابة نموذجية مختصرة وواضحة من 35 إلى 60 كلمة ومتسقة مع ما كُتب في محاوره.
8. نص عادي بلا Markdown (بلا نجوم ** ولا علامات #)، وكل فقرة عنصر مستقل في المصفوفة.
{_SCHEMA_AR}"""


def _prompt_en(info: dict) -> str:
    n = len(info["students"])
    names = ", ".join(info["students"])
    assign = "\n".join(
        f"{i + 1}) {a}\n   Responsible student: {info['students'][info['assignments'][i]]}"
        for i, a in enumerate(info["axes"])
    )
    return f"""You are an expert Egyptian English teacher and academic writer. Write a complete, formal school research project in clear, correct academic English suitable for a second-year secondary student (Egyptian Baccalaureate system).

Project details:
- Topic: {info['topic_title']}
- Driving question: {info['question']}
- Team members ({n}): {names}
- The five research questions and who is responsible for each:
{assign}

Strict rules:
1. Introduction: at least 150 words; explain why the topic matters and state the driving question.
2. Each of the five research questions: at least 320 words in 3 to 4 paragraphs, answering the question directly with explanation, analysis and examples, and linking back to the driving question.
3. Applied component: practical paragraphs suited to the topic (a short survey with its questions and a method of analysis, a text analysis, or a case study). If you give example numbers, state clearly that they are illustrative examples, not real results, and that the team must replace them with its own findings.
4. Conclusion: at least two paragraphs summarising findings and answering the driving question, then 5 practical recommendations.
5. References: 6 to 8 sources, including the school textbook, the Egyptian Knowledge Bank (EKB) and reliable general sources. Never invent book titles, authors, URLs or page numbers; if unsure, cite only the institution or general site.
6. Do not invent dates, names, statistics or quotations. Use only well-established information.
7. Oral discussion guide: {n} items in the same order as the student names. For each student: a role_summary of 2 to 3 sentences addressed to the student ("You handled... you explained... you concluded...") stating precisely what they did in the research based only on their own axes, then a qa list of 4 individual questions the supervising teacher is likely to ask that student about their own axes (from a direct question to an analytical one), each with a short, clear model answer of 35 to 60 words consistent with what was written in their axes.
8. Plain text only (no Markdown such as ** or #); each paragraph is a separate array item.
{_SCHEMA_EN}"""


# ----------------------------------------------------------------------
# المعالجة
# ----------------------------------------------------------------------
def _parse(text: str) -> dict:
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end == -1:
            raise
        return json.loads(text[start:end + 1])


def _paras(value) -> list:
    if value is None:
        return []
    if isinstance(value, str):
        value = re.split(r"\n\s*\n", value)
    return [str(p).strip() for p in value if str(p).strip()]


def _normalize(data: dict, info: dict) -> dict:
    axes_raw = data.get("axes") or []
    if len(axes_raw) < 5:
        raise ValueError("المحاور أقل من خمسة")
    axes = []
    for item in axes_raw[:5]:
        paras = _paras(item.get("paragraphs") if isinstance(item, dict) else item)
        if not paras:
            raise ValueError("محور فارغ")
        axes.append(paras)

    applied = data.get("applied") or {}
    n = len(info["students"])
    oral_raw = data.get("oral") or []
    oral = []
    for i in range(n):
        item = oral_raw[i] if i < len(oral_raw) and isinstance(oral_raw[i], dict) else {}
        qa = []
        for qa_item in (item.get("qa") or []):
            if isinstance(qa_item, dict) and str(qa_item.get("question", "")).strip():
                qa.append({
                    "question": str(qa_item.get("question", "")).strip(),
                    "answer": str(qa_item.get("answer", "")).strip(),
                })
        if not qa and str(item.get("question", "")).strip():
            qa.append({"question": str(item["question"]).strip(),
                       "answer": str(item.get("answer", "")).strip()})
        oral.append({
            "student": info["students"][i],
            "role_summary": str(item.get("role_summary", "")).strip(),
            "qa": qa,
        })

    result = {
        "intro": _paras(data.get("intro")),
        "axes": axes,
        "applied": {
            "title": str(applied.get("title", "")).strip(),
            "paragraphs": _paras(applied.get("paragraphs")),
        },
        "conclusion": _paras(data.get("conclusion")),
        "recommendations": _paras(data.get("recommendations")),
        "references": _paras(data.get("references")),
        "oral": oral,
    }
    if not result["intro"] or not result["conclusion"]:
        raise ValueError("المقدمة أو الخاتمة ناقصة")
    return result


def _min_axis_words(result: dict) -> int:
    return min(sum(len(p.split()) for p in ax) for ax in result["axes"])


async def generate_research(info: dict) -> dict:
    prompt = _prompt_en(info) if info["lang"] == "en" else _prompt_ar(info)
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        temperature=0.7,
        max_output_tokens=32000,
    )
    best, best_score = None, -1
    last_error = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            resp = await asyncio.wait_for(
                _get_client().aio.models.generate_content(
                    model=MODEL, contents=prompt, config=config
                ),
                timeout=GEN_TIMEOUT,
            )
            result = _normalize(_parse(resp.text), info)
            score = _min_axis_words(result)
            log.info("%s attempt %d: shortest axis = %d words", info["code"], attempt, score)
            if score > best_score:
                best, best_score = result, score
            if score >= MIN_AXIS_WORDS:
                return result
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            log.warning("%s attempt %d failed: %s", info["code"], attempt, exc)
            await asyncio.sleep(3 * attempt)
    if best is not None:
        return best
    raise RuntimeError(f"فشل توليد البحث: {last_error}")
