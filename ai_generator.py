# -*- coding: utf-8 -*-
"""توليد البحث عبر Gemini على أجزاء، بمحتوى منظم (عناوين فرعية، جداول، قوائم، ملخصات)
ومصادر مرقمة يُسند إليها داخل النص، وبطول 3000-5000 كلمة.

الخطوات:
  0) خطة المصادر: مصدران ثابتان (الكتاب المدرسي + بنك المعرفة) + مصادر مؤسسية يقترحها الموديل.
  1) كل محور من الخمسة في طلب مستقل (كتل منظمة 550-650 كلمة) مع إسناد [n].
  2) المقدمة والجانب التطبيقي والخاتمة والتوصيات + دليل المناقشة بالتوازي.
  3) فحص الطول الكلي وإعادة كتابة أقصر/أطول محور عند الحاجة.
"""
import asyncio
import datetime
import html as _html
import json
import logging
import os
import re

import httpx

from google import genai
from google.genai import types

from sources_catalog import CATALOG, SUBJECT_KEYS

log = logging.getLogger("ai_generator")

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "")
GEN_TIMEOUT = 180
MAX_CALL_ATTEMPTS = 8
PARALLEL = max(1, int(os.getenv("GEMINI_PARALLEL", "3") or 3))

# طول متن البحث (مقدمة + محاور + تطبيقي + خاتمة + توصيات) المطلوب 3000-5000 مع هامش أمان
MAX_TOTAL = 7000
SOURCES_GROUNDING = os.getenv("SOURCES_GROUNDING", "1") != "0"   # البحث الحي عن المصادر


def _targets(info: dict) -> dict:
    n = len(info["axes"])
    if n == 1:  # سؤال فردي
        return dict(lo=1100, hi=1300, minimum=900, min_total=2000)
    t = _base_targets(info)
    k = 5 / n
    return {key: (v if key == "min_total" else min(1600, int(v * k))) for key, v in t.items()}


def _base_targets(info: dict) -> dict:
    if int(info.get("pages") or 25) <= 16:
        return dict(lo=500, hi=600, minimum=450, min_total=3300)
    return dict(lo=850, hi=1000, minimum=780, min_total=5200)

DATA_DIR = os.getenv("DATA_DIR", "./data")
_client = None
_api_sem = None


# ----------------------------------------------------------------------
# كاش الأجزاء المكتملة
# ----------------------------------------------------------------------
def _cache_path(code: str) -> str:
    return os.path.join(DATA_DIR, "partial", f"{code}.json")


def _load_cache(code: str) -> dict:
    try:
        with open(_cache_path(code), encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return {}


def _save_cache(code: str, cache: dict):
    try:
        path = _cache_path(code)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception as exc:  # noqa: BLE001
        log.warning("تعذر حفظ كاش %s: %s", code, exc)


def _clear_cache(code: str):
    try:
        os.remove(_cache_path(code))
    except OSError:
        pass


def _get_client():
    global _client
    if _client is None:
        _client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return _client


def _sem() -> asyncio.Semaphore:
    global _api_sem
    if _api_sem is None:
        _api_sem = asyncio.Semaphore(PARALLEL)
    return _api_sem


# ----------------------------------------------------------------------
# أدوات
# ----------------------------------------------------------------------
def _parse(text: str):
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end == -1:
            raise
        return json.loads(text[start:end + 1])


def _s(v) -> str:
    return re.sub(r"\*\*|__", "", str(v or "")).strip()


def _paras(value) -> list:
    if value is None:
        return []
    if isinstance(value, str):
        value = re.split(r"\n\s*\n", value)
    return [_s(p) for p in value if _s(p)]


def _norm_blocks(raw) -> list:
    """يوحّد شكل الكتل ويحذف غير الصالح. يقبل أيضاً الشكل القديم (قائمة نصوص)."""
    if isinstance(raw, dict):
        raw = raw.get("blocks") or raw.get("paragraphs") or []
    if isinstance(raw, str):
        raw = _paras(raw)
    out = []
    for b in raw or []:
        if isinstance(b, str):
            if _s(b):
                out.append({"type": "p", "text": _s(b)})
            continue
        if not isinstance(b, dict):
            continue
        t = b.get("type")
        if t in ("h", "p") and _s(b.get("text")):
            out.append({"type": t, "text": _s(b["text"])})
        elif t == "ul":
            items = [_s(i) for i in (b.get("items") or []) if _s(i)]
            if items:
                out.append({"type": "ul", "items": items})
        elif t == "table":
            headers = [_s(h) for h in (b.get("headers") or []) if _s(h)][:4]
            rows = []
            for r in b.get("rows") or []:
                if isinstance(r, (list, tuple)):
                    cells = [_s(c) for c in r][:len(headers)]
                    cells += [""] * (len(headers) - len(cells))
                    if any(cells):
                        rows.append(cells)
            if len(headers) >= 2 and rows:
                out.append({"type": "table", "title": _s(b.get("title")),
                            "headers": headers, "rows": rows[:7]})
        elif t == "eq" and _s(b.get("text")):
            out.append({"type": "eq", "text": _s(b["text"])})
        elif t == "callout" and _s(b.get("text")):
            out.append({"type": "callout", "title": _s(b.get("title")), "text": _s(b["text"])})
        elif t == "flow":
            steps = [_s(x) for x in (b.get("steps") or []) if _s(x)][:6]
            if len(steps) >= 2:
                out.append({"type": "flow", "title": _s(b.get("title")), "steps": steps})
    return out


def _wc_text(t) -> int:
    return len(str(t or "").split())


def _wc(blocks) -> int:
    n = 0
    for b in blocks or []:
        if isinstance(b, str):
            n += _wc_text(b)
            continue
        n += _wc_text(b.get("text")) + _wc_text(b.get("title"))
        n += sum(_wc_text(i) for i in b.get("items", []))
        n += sum(_wc_text(i) for i in b.get("steps", []))
        n += sum(_wc_text(h) for h in b.get("headers", []))
        n += sum(_wc_text(c) for r in b.get("rows", []) for c in r)
    return n


def _is_transient(exc: Exception) -> bool:
    msg = str(exc)
    return isinstance(exc, asyncio.TimeoutError) or any(
        k in msg for k in ("503", "429", "UNAVAILABLE", "RESOURCE_EXHAUSTED", "overloaded", "500", "INTERNAL")
    )


def is_transient_error(exc: Exception) -> bool:
    return _is_transient(exc)


# ----------------------------------------------------------------------
# البديل الأخير: Z.AI (موديل مجاني) عند تعثر Gemini
# ----------------------------------------------------------------------
ZAI_URL = "https://api.z.ai/api/paas/v4/chat/completions"
# موديلات مجانية فقط: لا يُنادى أي موديل مدفوع حتى لو كُتب في المتغير
ZAI_FREE = ("glm-4.7-flash", "glm-4.5-flash")
_zai_lock = None
_backup_tags = set()


def used_backup(code: str) -> bool:
    """هل استُخدم البديل في هذا الطلب؟ (ويمسح العلامة)"""
    mine = {t for t in _backup_tags if t.startswith(code)}
    _backup_tags.difference_update(mine)
    return bool(mine)


async def _call_zai(prompt: str, tag: str, max_tokens: int):
    global _zai_lock
    if _zai_lock is None:
        _zai_lock = asyncio.Lock()      # الطبقة المجانية: طلب واحد في المرة
    key = os.environ["ZAI_API_KEY"].strip()
    model = os.getenv("ZAI_MODEL", ZAI_FREE[0])
    if model not in ZAI_FREE:
        model = ZAI_FREE[0]
    body = {"model": model, "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.7, "max_tokens": max_tokens,
            "thinking": {"type": "disabled"}, "response_format": {"type": "json_object"}}
    last = None
    async with _zai_lock:
        for attempt in range(1, 5):
            try:
                async with httpx.AsyncClient(timeout=GEN_TIMEOUT) as client:
                    r = await client.post(ZAI_URL, json=body, headers={"Authorization": f"Bearer {key}"})
                r.raise_for_status()
                data = _parse(r.json()["choices"][0]["message"]["content"])
                _backup_tags.add(tag)
                log.info("%s: تم التوليد بالبديل %s", tag, model)
                return data
            except Exception as exc:  # noqa: BLE001
                last = exc
                log.warning("%s Z.AI attempt %d failed: %s", tag, attempt, exc)
                if attempt < 4:
                    await asyncio.sleep(5 * attempt)
    raise RuntimeError(f"Z.AI: {last}")


async def _call_json(prompt: str, tag: str, max_tokens: int = 8000):
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        temperature=0.7,
        max_output_tokens=max_tokens,
    )
    transient_fails = 0
    last = None
    for attempt in range(1, MAX_CALL_ATTEMPTS + 1):
        model = FALLBACK_MODEL if (FALLBACK_MODEL and transient_fails >= 2) else MODEL
        try:
            async with _sem():
                resp = await asyncio.wait_for(
                    _get_client().aio.models.generate_content(
                        model=model, contents=prompt, config=config
                    ),
                    timeout=GEN_TIMEOUT,
                )
            return _parse(resp.text)
        except Exception as exc:  # noqa: BLE001
            last = exc
            transient = _is_transient(exc)
            if transient:
                transient_fails += 1
            log.warning("%s attempt %d failed: %s", tag, attempt, exc)
            # بعد فشلين من Gemini جرّب البديل (مرة واحدة لكل طلب توليد)
            if attempt == 2 and os.getenv("ZAI_API_KEY", "").strip():
                try:
                    return await _call_zai(prompt, tag, max_tokens)
                except Exception as zexc:  # noqa: BLE001
                    log.warning("%s: البديل فشل: %s", tag, zexc)
            await asyncio.sleep(min(15 * attempt, 90) if transient else 3 * attempt)
    raise RuntimeError(f"فشل طلب التوليد ({tag}): {last}")


# ----------------------------------------------------------------------
# المصادر
# ----------------------------------------------------------------------
_LANG_NAMES = {"fr": "French", "de": "German"}


_MATH_RULES = (
    "\n\nقواعد علمية وشكلية مُقدَّمة على أي تعليمة سابقة:\n"
    "- الجذور المركبة (المميز السالب) تعني فقط عدم وجود جذور حقيقية. ممنوع ربطها بخطر أو عطل أو تلف "
    "أو عدم استقرار. الأعداد المركبة في التيار المتردد تعبّر عن المقدار وفرق الطور.\n"
    "- التيار = الجهد ÷ المعاوقة (I = V / Z). لا تدّعِ أن تيار دائرة تحكمه معادلة تربيعية. لو طلب المشروع "
    "معادلة تربيعية فقدّمها صراحةً كتمرين رياضي افتراضي مستقل لا يصف دائرة حقيقية.\n"
    "- لا تخترع حدود أمان أو قيم جهد أو تيار «خطرة» لأي جهاز.\n"
    "- اكتب الرموز بشكلها الرياضي: ² و √ و Δ. ممنوع sqrt أو ^ أو أسماء متغيرات بشرطة سفلية مثل z_V "
    "أو كلمات إنجليزية مثل Numerator وDenominator وDelta (اكتب: البسط، المقام، المميز).\n")

_TIDY = ((r"\bsqrt\s*\(", "√("), (r"\^2(?!\d)", "²"), (r"\^3(?!\d)", "³"),
         (r"\bDelta\b", "Δ"), (r"\bNumerator\b", "البسط"), (r"\bDenominator\b", "المقام"))


def _tidy_math(obj):
    """تنظيف الرموز البرمجية من نصوص الرياضيات والفيزياء (دون المساس بالروابط)."""
    if isinstance(obj, str):
        if "://" not in obj:
            for pat, rep in _TIDY:
                obj = re.sub(pat, rep, obj)
        return obj
    if isinstance(obj, list):
        return [_tidy_math(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _tidy_math(v) for k, v in obj.items()}
    return obj


def _in_language(info: dict, prompt: str) -> str:
    if info.get("subject_name") in ("الرياضيات", "الفيزياء"):
        prompt += _MATH_RULES
    name = _LANG_NAMES.get(info["lang"])
    if not name:
        return prompt
    return (prompt.replace("English teacher", f"{name} teacher")
            + f"\n\nIMPORTANT: this is a {name} second-foreign-language project. Write EVERY text value (headings, "
              f"titles, paragraphs, table cells, questions and answers) in correct, simple {name} (about CEFR A2) "
              "suited to Egyptian secondary students. No English or Arabic. Keep the JSON keys unchanged.")


def _base_sources(info: dict) -> list:
    if info["lang"] in ("fr", "de"):
        fr = info["lang"] == "fr"
        return [{"n": 1, "name": "Manuel scolaire de français, 2e année secondaire" if fr
                 else "Deutsch-Schulbuch, 2. Sekundarstufe (Ägypten)",
                 "org": "Ministère égyptien de l'Éducation" if fr else "Ägyptisches Bildungsministerium",
                 "url": "", "use": "Référence principale." if fr else "Hauptquelle."},
                {"n": 2, "name": "Egyptian Knowledge Bank (EKB)", "org": "EKB", "url": "https://www.ekb.eg",
                 "use": "Vérification des informations." if fr else "Überprüfung der Informationen."}]
    if info["lang"] != "ar":
        return [
            {"n": 1, "name": f"{info['subject_name']} school textbook, Second Year Secondary (Egyptian Baccalaureate)",
             "org": "Ministry of Education and Technical Education", "url": "",
             "use": "Core reference for the subject's concepts and terminology."},
            {"n": 2, "name": "Egyptian Knowledge Bank (EKB)", "org": "Egyptian Knowledge Bank",
             "url": "https://www.ekb.eg",
             "use": "Cross-checking information against reliable scholarly sources."},
        ]
    return [
        {"n": 1, "name": f"كتاب {info['subject_name']} للصف الثاني الثانوي (نظام البكالوريا المصرية)",
         "org": "وزارة التربية والتعليم والتعليم الفني", "url": "",
         "use": "المرجع الأساسي لمفاهيم المادة ومصطلحاتها."},
        {"n": 2, "name": "بنك المعرفة المصري (EKB)", "org": "بنك المعرفة المصري",
         "url": "https://www.ekb.eg",
         "use": "التحقق من المعلومات ومطابقتها بمصادر علمية موثوقة."},
    ]


def _sources_text(sources: list) -> str:
    return "\n".join(
        f"[{s['n']}] {s['name']}" + (f" — {s['org']}" if s.get("org") else "")
        + (f" ({s['url']})" if s.get("url") else "")
        for s in sources
    )


def _curr_text(info: dict) -> str:
    cur, out = info.get("curriculum", ""), info.get("outcomes", "")
    if not cur and not out:
        return ""
    if info["lang"] != "ar":
        return f"\nRelated curriculum topics: {cur}\nLearning outcomes: {out}\nUse the textbook's terminology.\n"
    return (f"\nموضوعات المنهج المرتبطة في الكتاب المدرسي: {cur}"
            f"\nنواتج التعلم المستهدفة: {out}\nاستخدم مصطلحات الكتاب المدرسي.\n")


def _sources_prompt(info, *args, **kw):
    return _in_language(info, _sources_prompt_base(info, *args, **kw))


def _sources_prompt_base(info: dict) -> str:
    base = _sources_text(_base_sources(info))
    if info["lang"] != "ar":
        return f"""You are an expert Egyptian teacher helping a school research team choose reliable sources.

Topic: {info['topic_title']}
Driving question: {info['question']}
Sources already fixed:
{base}

Suggest 5 additional REAL and reliable sources for this topic: official bodies, international organisations, well-known standards or reports, reputable institutions (e.g. UNESCO, ministries, national authorities, recognised universities).
Rules:
- Never invent book titles, authors, report titles, article titles or page numbers. If you are not 100% sure a specific document exists, cite the institution and its section instead (e.g. "official website of X — history section").
- Give only the institution's main official website domain, and only if you are sure; otherwise leave url empty.
- "use" is one short sentence on how the team benefits from the source.
Return valid JSON only: {{"sources": [{{"name": "...", "org": "...", "url": "", "use": "..."}}]}}"""
    return f"""أنت معلم مصري خبير تساعد فريقاً بحثياً مدرسياً على اختيار مصادر موثوقة.

الموضوع: {info['topic_title']}
السؤال الرئيسي: {info['question']}
مصادر ثابتة بالفعل:
{base}

اقترح 5 مصادر إضافية حقيقية وموثوقة لهذا الموضوع: هيئات رسمية، منظمات دولية، معايير أو تقارير مشهورة، مؤسسات علمية معروفة (مثل اليونسكو والوزارات والهيئات الوطنية والجامعات المعروفة).
القواعد:
- لا تختلق عناوين كتب أو مؤلفين أو عناوين تقارير أو مقالات أو أرقام صفحات. إن لم تكن متأكداً 100% من وجود وثيقة محددة فاذكر المؤسسة والقسم المناسب في موقعها (مثل: «الموقع الرسمي لهيئة كذا — قسم التاريخ»).
- اذكر الرابط الرئيسي للموقع الرسمي للجهة فقط (domain)، وإن لم تكن متأكداً فاتركه فارغاً.
- حقل "use" جملة قصيرة عن فائدة المصدر للفريق.
أخرج JSON صالحاً فقط: {{"sources": [{{"name": "...", "org": "...", "url": "", "use": "..."}}]}}"""


def _norm_sources(raw, info: dict) -> list:
    sources = _base_sources(info)
    n = len(sources)
    for it in (raw.get("sources") if isinstance(raw, dict) else raw) or []:
        if isinstance(it, dict) and _s(it.get("name")):
            n += 1
            url = _s(it.get("url"))
            if url and not url.startswith("http"):
                url = ""
            sources.append({"n": n, "name": _s(it["name"]), "org": _s(it.get("org")),
                            "url": url, "use": _s(it.get("use"))})
        if n >= 8:
            break
    return sources


# ----------------------------------------------------------------------
# البرومبتات
# ----------------------------------------------------------------------
_BLOCKS_SPEC_AR = """أخرج JSON صالحاً فقط بالشكل: {"blocks": [ ... ]} وكل عنصر في blocks من الأنواع التالية:
- {"type":"h","text":"1. عنوان فرعي"}  عنوان فرعي مرقّم
- {"type":"p","text":"فقرة"}
- {"type":"ul","items":["نقطة","نقطة"]}  قائمة نقطية
- {"type":"table","title":"عنوان الجدول","headers":["عمود","عمود"],"rows":[["خلية","خلية"]]}
- {"type":"callout","title":"خلاصة المحور","text":"..."}  مربع ملخص
- {"type":"flow","title":"عنوان المخطط","steps":["خطوة","خطوة","خطوة"]}  مخطط تسلسلي
- {"type":"eq","text":"E = m c²"}  معادلة أو قانون في سطر مستقل بالرموز العادية (للمعادلات فقط)"""

_BLOCKS_SPEC_EN = """Return valid JSON only: {"blocks": [ ... ]} where each item is one of:
- {"type":"h","text":"1. Sub-heading"}  numbered sub-heading
- {"type":"p","text":"paragraph"}
- {"type":"ul","items":["point","point"]}  bullet list
- {"type":"table","title":"table title","headers":["col","col"],"rows":[["cell","cell"]]}
- {"type":"callout","title":"Key takeaway","text":"..."}  summary box
- {"type":"flow","title":"diagram title","steps":["step","step","step"]}  sequential diagram
- {"type":"eq","text":"E = m c²"}  a standalone equation or law written in plain symbols (equations only)"""


def _extra_ctx(info: dict, i) -> str:
    """تفاصيل المشروع التي يجب الالتزام بها (متغيرات الرياضيات، وطريقة تجارب الفيزياء)."""
    out = ""
    if len(info["axes"]) != 5:
        out += (f"\nعدد محاور هذا البحث {len(info['axes'])} فقط، لا خمسة؛ لا تضف محاور أخرى.\n"
                if info["lang"] == "ar" else
                f"\nThis research has {len(info['axes'])} research question(s), not five; add no others.\n")
    if len(info.get("students") or []) == 1:
        out += ("\nالباحث طالب واحد وليس فريقاً: استخدم «الباحث» ولا تذكر «الفريق».\n"
                if info["lang"] == "ar" else "\nThe researcher is one student: never mention a team.\n")
    notes = info.get("axis_notes")
    if i is not None and notes and i < len(notes) and notes[i]:
        out += (f"\nتفاصيل هذا المحور من وثيقة المشروع (التزم بها في الشرح): {notes[i]}\n"
                if info["lang"] == "ar" else f"\nProject details for this section (follow them): {notes[i]}\n")
    if info.get("variables"):
        out += (f"\nمتغيرات المشروع (التزم بها): {info['variables']}\n"
                if info["lang"] == "ar" else f"\nProject variables (follow them): {info['variables']}\n")
    return out


def _applied_kinds(info: dict) -> str:
    name = info["subject_name"]
    if name == "الكيمياء":
        return ("تصميم تجربة آمنة أو حسابات كيميائية محلولة خطوة بخطوة، مع جدول بقيم افتراضية موضحة")
    if name == "المحاسبة":
        return ("مثال عملي لمنشأة افتراضية بقيود وجداول وحسابات متوازنة وصحيحة")
    if name == "إدارة الأعمال":
        return ("دراسة حالة لمشروع محلي مع أداة جمع بيانات (استبيان أو مقابلة) وجدول تحليل")
    if name == "الرياضيات":
        return ("نموذج رياضي كامل بخطواته الحسابية وبيانات افتراضية موضحة في جدول، مع بيان كيف يستبدلها الفريق "
                "ببياناته الفعلية")
    if name == "الفيزياء":
        return ("خطة تجربة كاملة بأدواتها وخطواتها وضبط المتغيرات، مع جدول قياسات فارغ أو بقيم افتراضية موضحة، "
                "وتحليل متوقع للنتائج ومقارنتها بالقانون")
    return "استبيان مبسط بأسئلته وطريقة تحليله، أو تحليل نص، أو دراسة حالة"


def _axes_list(info: dict) -> str:
    return "\n".join(f"{i + 1}) {a}" for i, a in enumerate(info["axes"]))


def _axis_prompt(info, *args, **kw):
    return _in_language(info, _axis_prompt_base(info, *args, **kw))


def _axis_prompt_base(info: dict, i: int, sources: list, lo: int, hi: int, minimum: int, extra: str) -> str:
    axes = _axes_list(info)
    src = _sources_text(sources)
    curr = _curr_text(info) + _extra_ctx(info, i)
    if info["lang"] != "ar":
        return f"""You are an expert Egyptian English teacher and academic writer. Write ONE section of a formal school research project in clear, correct academic English for a second-year secondary student (Egyptian Baccalaureate).

Topic: {info['topic_title']}
Driving question: {info['question']}
All research questions (for context; avoid repeating what the others cover):
{axes}
{curr}
Write now the section for research question {i + 1}: {info['axes'][i]}

Available sources (cite them inline as [n] right after information that fits that type of source; never use a number not listed; never attribute a claim to a source you are not sure would contain it):
{src}

Structure rules:
1. Total length {lo} to {hi} words counting everything (paragraphs, list items, tables, boxes) — strict minimum {minimum}.
2. Use 2 or 3 numbered sub-headings (h), 4 to 6 paragraphs (p) with explanation, analysis and concrete examples, linked to the driving question.
3. Add at most one bullet list (ul). Add ONE table only if the question is a comparison/classification/criteria (3-5 rows, 2-4 columns, short cells). Add a flow diagram (3-5 steps) only if the question describes a process.
4. End with ONE callout titled "Key takeaway" of 25-40 words.
5. Do not invent dates, names, statistics or quotations. Plain text only (no Markdown symbols).
{extra}
{_BLOCKS_SPEC_EN}"""
    history = ""
    if info["subject_name"] == "التاريخ الوطني":
        history = "6. التزم بالدقة التاريخية الكاملة: الأحداث والشخصيات والتواريخ المؤكدة فقط، مع التحليل والمقارنة والاستنتاج للإجابة عن عبارة «إلى أي مدى».\n"
    if info["subject_name"] == "الرياضيات":
        history = "6. التزم بالصياغة الرياضية: اكتب القوانين والمعادلات في كتلة eq مستقلة بالرموز العادية (مثل: a_n = a_1 + (n − 1)d وx² + 2x + 1)، واشرح خطوات الحل بمثال عددي واحد على الأقل بحسب المحور، وعرّف المتغيرين المستقل والتابع كما وردا في المشروع، ولا تخترع بيانات واقعية: يُبنى النموذج على بيانات افتراضية موضحة بوضوح أو على بيانات يجمعها الفريق.\n"
    if info["subject_name"] == "الفيزياء":
        history = "6. اذكر القانون الفيزيائي ومعادلته في كتلة eq بالرموز العادية، وعرّف المتغير المستقل والتابع والمتغيرات التي تُضبط ثابتة، وصف أدوات التجربة وخطواتها واقترح جدول قياسات فارغاً أو بقيم افتراضية موضحة بوضوح دون اختلاق قياسات حقيقية. وإن اعتمد المحور على محاكاة (مثل PhET) فاذكر صراحةً أن نتيجة المحاكاة تطابق المعادلة المبرمجة فيها وناقش افتراضات النموذج وحدوده.\n"
    if info["subject_name"] == "البرمجة والذكاء الاصطناعي":
        history = "6. هذا بحث في مادة تقنية: اكتب المصطلحات الإنجليزية الفنية بين قوسين عند أول ذكر لها، واستخدم أمثلة حقيقية موثقة، ولا تذكر أرقاماً أو إحصاءات دقيقة إلا إن كنت متأكداً منها (وإلا فاذكر الاتجاه العام دون رقم). وإن طلب المحور تجربة أو استبياناً فاشرح تصميمها وطريقة تحليلها وقدّم أمثلة استرشادية موضحاً أنها ليست نتائج حقيقية.\n"
    return f"""أنت معلم وباحث أكاديمي مصري خبير في مادة «{info['subject_name']}» للصف الثاني الثانوي (نظام البكالوريا المصرية). اكتب جزءاً واحداً من بحث مدرسي رسمي بلغة عربية فصيحة سليمة وأسلوب أكاديمي مناسب لطالب في المرحلة الثانوية.

الموضوع: {info['topic_title']}
السؤال الرئيسي: {info['question']}
محاور البحث (للسياق فقط، تجنب تكرار ما ستغطيه المحاور الأخرى):
{axes}
{curr}
المطلوب كتابته الآن هو المحور رقم {i + 1}: {info['axes'][i]}

المصادر المتاحة للإسناد (استخدم أرقامها بين أقواس مربعة مثل [2] بعد المعلومة، ولا تُسند لمصدر إلا إذا كان عنوانه يدل بوضوح على أنه يغطي هذه المعلومة؛ ولا تستخدم رقماً غير موجود):
{src}

قواعد البنية:
1. الطول الكلي من {lo} إلى {hi} كلمة تشمل كل شيء (الفقرات وعناصر القوائم والجداول والمربعات) — حد أدنى صارم {minimum} كلمة. احسب بعناية ولا تكتب أقل.
2. استخدم 2 أو 3 عناوين فرعية مرقمة (h) و4 إلى 6 فقرات (p) فيها شرح وتحليل وأمثلة ملموسة وربط بالسؤال الرئيسي.
3. أضف قائمة نقطية واحدة على الأكثر (ul). أضف جدولاً واحداً فقط إن كان المحور مقارنة أو تصنيفاً أو معايير (3 إلى 5 صفوف و2 إلى 4 أعمدة وخلايا قصيرة). أضف مخططاً تسلسلياً (flow من 3 إلى 5 خطوات) فقط إن كان المحور يصف عملية متسلسلة.
4. اختم بمربع ملخص واحد (callout) عنوانه «خلاصة المحور» من 25 إلى 40 كلمة.
5. لا تختلق تواريخ أو أسماء أو إحصاءات أو اقتباسات. نص عادي بلا رموز Markdown.
{history}{extra}
{_BLOCKS_SPEC_AR}"""


def _axes_text(info: dict, axes: list) -> str:
    def flat(blocks):
        parts = []
        for b in blocks:
            parts.append(b.get("text", "") or " ".join(b.get("items", [])) or b.get("title", ""))
        return "\n".join(p for p in parts if p)

    return "\n\n".join(f"[{i + 1}] {info['axes'][i]}\n{flat(axes[i])}" for i in range(len(info["axes"])))


def _frame_prompt(info, *args, **kw):
    prompt = _frame_prompt_base(info, *args, **kw)
    if len(info.get("students") or []) == 1:
        prompt += ("\n\nمهم جداً ويُقدَّم على أي تعليمة سابقة: الباحث طالب واحد. اكتب «الباحث» "
                   "ولا تستخدم كلمة «الفريق» إطلاقاً."
                   if info["lang"] == "ar" else
                   "\n\nIMPORTANT, overrides anything above: there is one student researcher. "
                   "Write \"the researcher\" and never mention a team.")
    if "التاريخ" in info.get("subject_name", ""):
        prompt += ("\n\nقاعدة مُقدَّمة على ما سبق: لا تضع أي نسب مئوية أو درجات لإسهام الشخصيات، "
                   "ولا تدّعِ إجراء دراسة أو استبيان. قارن الأدوار وصفياً.")
    return _in_language(info, prompt)


def _frame_prompt_base(info: dict, axes: list, sources: list) -> str:
    body = _axes_text(info, axes)
    src = _sources_text(sources)
    curr = _curr_text(info) + _extra_ctx(info, None)
    applied_kinds = _applied_kinds(info)
    if info["lang"] != "ar":
        return f"""You are an expert Egyptian English teacher and academic writer. The main sections of a school research project are written (below). Write the remaining parts, consistent with them.

Topic: {info['topic_title']}
Driving question: {info['question']}
{curr}
Available sources (cite as [n] only where it genuinely fits; never use an unlisted number):
{src}

Written sections:
{body}

Write (each part as a blocks list; allowed block types: h, p, ul, table, callout):
1. "intro": 250-320 words. Sub-headings "1. Importance of the research" and "2. Research methodology" (descriptive-analytical method + how the team used sources), 2-3 paragraphs total, then a callout titled "The driving question".
2. "applied": {{"title": "...", "blocks": [...]}} 400-500 words of applied work suited to the topic (short survey with its questions, text analysis, or case study) including ONE table (e.g. the survey/analysis design or illustrative results) and ONE callout titled "Important note" stating that any example numbers are illustrative, not real results, and the team must replace them with its own findings.
3. "conclusion": 250-320 words, 2-3 paragraphs plus a callout titled "Answer to the driving question".
4. "recommendations": exactly 5 practical recommendations, one or two sentences each (plain strings).
5. "objectives": 4 research objectives, one sentence each starting with a verb (plain strings).
6. "limitations": 3 limitations of the study, one or two sentences each (scope, availability of sources, nature of the applied work).
Do not invent dates, names, statistics or quotations. Plain text only.

Return valid JSON only: {{"intro": {{"blocks": [...]}}, "applied": {{"title": "...", "blocks": [...]}}, "conclusion": {{"blocks": [...]}}, "recommendations": ["..."], "objectives": ["..."], "limitations": ["..."]}}"""
    return f"""أنت معلم وباحث أكاديمي مصري خبير في مادة «{info['subject_name']}» للصف الثاني الثانوي. محاور بحث مدرسي رسمي مكتوبة بالفعل (أدناه). اكتب بقية أجزاء البحث بما ينسجم معها.

الموضوع: {info['topic_title']}
السؤال الرئيسي: {info['question']}
{curr}
المصادر المتاحة (أسند بـ [n] فقط حيث يناسب فعلاً، ولا تستخدم رقماً غير موجود):
{src}

المحاور المكتوبة:
{body}

اكتب (كل جزء قائمة كتل blocks من الأنواع: h وp وul وtable وcallout):
1. "intro": مقدمة من 250 إلى 320 كلمة، بعنوانين فرعيين «1. أهمية البحث» و«2. منهجية البحث» (المنهج الوصفي التحليلي وكيف استفاد الفريق من المصادر) في فقرتين أو ثلاث، ثم مربع callout عنوانه «السؤال البحثي الرئيسي».
2. "applied": {{"title": "...", "blocks": [...]}}: الجانب التطبيقي والتحليلي من 400 إلى 500 كلمة مرتبط بالمادة ({applied_kinds}) ويتضمن جدولاً واحداً (مثل تصميم الاستبيان/التحليل أو نتائج استرشادية) ومربع callout واحداً عنوانه «تنبيه مهم» يوضح أن أي أرقام مذكورة أمثلة استرشادية وليست نتائج حقيقية وأن على الفريق استبدالها بنتائجه الفعلية.
3. "conclusion": خاتمة من 250 إلى 320 كلمة في فقرتين أو ثلاث ثم مربع callout عنوانه «الإجابة عن السؤال البحثي الرئيسي».
4. "recommendations": 5 توصيات عملية بالضبط، كل توصية جملة أو جملتان (نصوص عادية).
5. "objectives": 4 أهداف للبحث، كل هدف جملة واحدة تبدأ بفعل (نصوص عادية).
6. "limitations": 3 حدود للدراسة، كل حد جملة أو جملتان (مثل: نطاق الموضوع، توفر المصادر، طبيعة التطبيق العملي).
لا تختلق تواريخ أو أسماء أو إحصاءات أو اقتباسات. نص عادي بلا Markdown.

أخرج JSON صالحاً فقط: {{"intro": {{"blocks": [...]}}, "applied": {{"title": "...", "blocks": [...]}}, "conclusion": {{"blocks": [...]}}, "recommendations": ["..."], "objectives": ["..."], "limitations": ["..."]}}"""


def _oral_prompt(info, *args, **kw):
    return _in_language(info, _oral_prompt_base(info, *args, **kw))


def _oral_prompt_base(info: dict, axes: list) -> str:
    n = len(info["students"])
    body = _axes_text(info, axes)
    assign = "\n".join(
        f"{k + 1}) {name}: " + "، ".join(
            f"المحور {j + 1}" for j, s in enumerate(info["assignments"]) if s == k
        )
        for k, name in enumerate(info["students"])
    )
    if info["lang"] != "ar":
        assign = "\n".join(
            f"{k + 1}) {name}: " + ", ".join(
                f"question {j + 1}" for j, s in enumerate(info["assignments"]) if s == k
            )
            for k, name in enumerate(info["students"])
        )
        return f"""You are an expert Egyptian English teacher. Using the written research sections below, prepare an oral discussion guide.

Topic: {info['topic_title']}
Students and the research questions each handled:
{assign}

Written sections:
{body}

For each of the {n} students, in the same order, write: a "role_summary" of 2 to 3 sentences addressed to the student ("You handled... you explained... you concluded...") stating precisely what they did based only on their own questions, and a "qa" list of 4 individual questions the supervising teacher is likely to ask that student about their own questions (from a direct question to an analytical one), each with a short clear model answer of 35 to 60 words consistent with the written text. Plain text only.

Return valid JSON only: {{"oral": [{{"role_summary": "...", "qa": [{{"question": "...", "answer": "..."}}]}}]}}"""
    return f"""أنت معلم مصري خبير. اعتماداً على أجزاء البحث المكتوبة أدناه، أعدّ دليل المناقشة الشفوية.

الموضوع: {info['topic_title']}
الطلاب والمحاور التي تولاها كل منهم:
{assign}

أجزاء البحث المكتوبة:
{body}

لكل طالب من الطلاب ({n}) وبنفس الترتيب اكتب: "role_summary" من جملتين إلى ثلاث بصيغة المخاطب (تولّيت كذا وتناولت كذا وخلصت إلى كذا) توضح بدقة ما أنجزه بحسب محاوره هو فقط، و"qa" تضم 4 أسئلة فردية متوقعة من المعلم المشرف مبنية على محاور هذا الطالب تحديداً (تتدرج من سؤال مباشر إلى سؤال تحليلي)، ولكل سؤال إجابة نموذجية مختصرة وواضحة من 35 إلى 60 كلمة متسقة مع النص المكتوب. نص عادي بلا Markdown.

أخرج JSON صالحاً فقط: {{"oral": [{{"role_summary": "...", "qa": [{{"question": "...", "answer": "..."}}]}}]}}"""


# ----------------------------------------------------------------------
# بناء الأجزاء
# ----------------------------------------------------------------------
async def _gen_axis(info: dict, i: int, sources: list, lo=550, hi=650, minimum=520, extra="") -> list:
    tag = f"{info['code']}-axis{i + 1}"
    best, best_words = None, -1
    note = extra
    for _ in range(2):
        data = await _call_json(_axis_prompt(info, i, sources, lo, hi, minimum, note), tag)
        blocks = _norm_blocks(data)
        words = _wc(blocks)
        log.info("%s: %d words, %d blocks", tag, words, len(blocks))
        if blocks and words > best_words:
            best, best_words = blocks, words
        if words >= minimum:
            break
        if info["lang"] != "ar":
            note = (extra + f"\nNote: the previous attempt had only {words} words, which is too short; "
                    f"write a longer, deeper text of {lo} to {hi} words.\n")
        else:
            note = (extra + f"\nملاحظة: المحاولة السابقة كانت {words} كلمة فقط وهذا قصير؛ "
                    f"اكتب نصاً أطول وأعمق بين {lo} و{hi} كلمة.\n")
    if not best:
        raise RuntimeError(f"محور فارغ ({tag})")
    return best


def _as_frame(raw) -> dict:
    """الموديل قد يرد بقائمة بدل كائن: نحولها إلى كائن."""
    if isinstance(raw, list):
        merged = {}
        for x in raw:
            if isinstance(x, dict):
                merged.update(x)
        return merged
    return raw if isinstance(raw, dict) else {}


def _unwrap_frame(raw: dict) -> dict:
    """أحياناً يضع الموديل الأجزاء داخل مفتاح واحد مثل {"research": {...}}."""
    if not ({"intro", "conclusion", "applied"} & set(raw)):
        for v in raw.values():
            if isinstance(v, dict) and {"intro", "conclusion"} & set(v):
                return v
    return raw


def _normalize_oral(raw, info: dict) -> list:
    if isinstance(raw, list):
        if len(raw) == 1 and isinstance(raw[0], dict) and "oral" in raw[0]:
            raw = raw[0]
        else:
            raw = {"oral": raw}
    items = (raw.get("oral") if isinstance(raw, dict) else None) or []
    if not isinstance(items, list):
        items = [items]
    oral = []
    for i, name in enumerate(info["students"]):
        item = items[i] if i < len(items) and isinstance(items[i], dict) else {}
        qa = []
        for x in item.get("qa") or []:
            if isinstance(x, dict) and _s(x.get("question")):
                qa.append({"question": _s(x["question"]), "answer": _s(x.get("answer"))})
        oral.append({"student": name, "role_summary": _s(item.get("role_summary")), "qa": qa})
    return oral


def _body_words(r: dict) -> int:
    return (_wc(r["intro"]) + sum(_wc(a) for a in r["axes"]) + _wc(r["applied"]["blocks"])
            + _wc(r["conclusion"]) + sum(_wc_text(x) for x in r["recommendations"])
            + sum(_wc_text(x) for x in r.get("objectives", []))
            + sum(_wc_text(x) for x in r.get("limitations", [])))


async def _rebalance(info: dict, r: dict, sources: list):
    tg = _targets(info)
    for _ in range(2):
        total = _body_words(r)
        if tg["min_total"] <= total <= MAX_TOTAL:
            return
        if total < tg["min_total"]:
            i = min(range(len(info["axes"])), key=lambda k: _wc(r["axes"][k]))
            new = await _gen_axis(info, i, sources, lo=tg["lo"] + 170, hi=tg["hi"] + 170,
                                  minimum=tg["minimum"] + 160,
                                  extra="هذا المحور يجب أن يكون أطول وأكثر تفصيلاً من المعتاد.\n"
                                  if info["lang"] == "ar" else
                                  "This section must be longer and more detailed than usual.\n")
            if _wc(new) > _wc(r["axes"][i]):
                r["axes"][i] = new
        else:
            i = max(range(len(info["axes"])), key=lambda k: _wc(r["axes"][k]))
            new = await _gen_axis(info, i, sources, lo=tg["lo"] - 130, hi=tg["hi"] - 150,
                                  minimum=tg["minimum"] - 140)
            if _wc(new) < _wc(r["axes"][i]):
                r["axes"][i] = new


# ----------------------------------------------------------------------
# مصادر حقيقية: بحث حي في جوجل + فحص الروابط + كتالوج احتياطي
# ----------------------------------------------------------------------
_BAD_HOSTS = ("facebook.com", "instagram.com", "tiktok.com", "twitter.com", "x.com", "youtube.com",
              "youtu.be", "pinterest.", "quora.com", "reddit.com", "t.me", "telegram.", "scribd.com",
              "slideshare.", "studylib", "blogspot.", "wordpress.com", "linkedin.com")
_UA = {"User-Agent": "Mozilla/5.0 (compatible; ResearchBot/1.0)"}


def _host_score(host: str) -> int:
    h = (host or "").lower()
    sc = 0
    if re.search(r"\.(gov|edu|int|ac)(\.|$)", h):
        sc += 3
    if h.endswith(".org") or ".org." in h:
        sc += 2
    if "wikipedia.org" in h:
        sc -= 1
    return sc


async def _check_url(client, url: str):
    """يفتح الرابط فعلاً؛ يرجع بيانات الصفحة أو None لو لا يعمل أو غير مناسب."""
    try:
        r = await client.get(url, headers=_UA, follow_redirects=True)
    except Exception:  # noqa: BLE001
        return None
    if r.status_code >= 400:
        return None
    host = r.url.host or ""
    if any(b in host for b in _BAD_HOSTS):
        return None
    text = r.content[:60000].decode("utf-8", "ignore")
    m = re.search(r"<title[^>]*>(.*?)</title>", text, re.I | re.S)
    title = _html.unescape(re.sub(r"\s+", " ", m.group(1))).strip() if m else ""
    return {"url": str(r.url), "host": host, "title": title}


def _grounded_prompt(info: dict) -> str:
    subs = "\n".join(f"- {a}" for a in info["axes"])
    if info["lang"] != "ar":
        return (f"Search the web for reliable sources (official bodies, international organisations, universities, "
                f"well-known institutions) that help research this topic: {info['topic_title']}.\n"
                f"Driving question: {info['question']}\nSub-questions:\n{subs}\n"
                "Search for each sub-question separately, then write a short summary (about 120 words) of what you found.")
    return (f"ابحث على الإنترنت عن مصادر موثوقة (جهات رسمية، منظمات دولية، جامعات، مؤسسات معروفة) تفيد في بحث عن: "
            f"{info['topic_title']}.\nالسؤال الرئيسي: {info['question']}\nالأسئلة الفرعية:\n{subs}\n"
            "ابحث عن كل سؤال فرعي على حدة، ثم اكتب ملخصاً قصيراً (حوالي 120 كلمة) بما وجدته.")


async def _grounded_chunks(info: dict) -> list:
    config = types.GenerateContentConfig(
        tools=[types.Tool(google_search=types.GoogleSearch())],
        temperature=1.0, max_output_tokens=3000,
    )
    async with _sem():
        resp = await asyncio.wait_for(
            _get_client().aio.models.generate_content(
                model=MODEL, contents=_grounded_prompt(info), config=config),
            timeout=GEN_TIMEOUT,
        )
    seen, chunks = set(), []
    for cand in (getattr(resp, "candidates", None) or []):
        gm = getattr(cand, "grounding_metadata", None)
        for ch in (getattr(gm, "grounding_chunks", None) or []):
            web = getattr(ch, "web", None)
            uri = getattr(web, "uri", None) if web else None
            if uri and uri not in seen:
                seen.add(uri)
                chunks.append({"uri": uri, "title": getattr(web, "title", "") or ""})
    return chunks


async def _real_sources(info: dict) -> list:
    chunks = await _grounded_chunks(info)
    if not chunks:
        return []
    async with httpx.AsyncClient(timeout=8) as client:
        checked = await asyncio.gather(*[_check_url(client, c["uri"]) for c in chunks[:24]])
    good, per_host = [], {}
    for ch, r in zip(chunks, checked):
        if not r or per_host.get(r["host"], 0) >= 2:
            continue
        per_host[r["host"]] = per_host.get(r["host"], 0) + 1
        good.append({"url": r["url"], "host": r["host"], "score": _host_score(r["host"]),
                     "title": (r["title"] or ch["title"] or r["host"])[:150]})
    good.sort(key=lambda g: -g["score"])
    return good[:8]


async def _describe_sources(info: dict, good: list) -> list:
    listing = "\n".join(f"{i + 1}) {g['title']} — {g['url']}" for i, g in enumerate(good))
    if info["lang"] != "ar":
        prompt = (f"These are real web pages found for the topic \"{info['topic_title']}\":\n{listing}\n\n"
                  "For each page, in the same order, give the publishing organisation as it appears from the domain or "
                  "title (do not guess; if unsure write the domain name) and one short sentence on how the page helps the "
                  "research, based only on its title.\n"
                  'Return valid JSON only: {"items": [{"org": "...", "use": "..."}]}')
    else:
        prompt = (f"هذه صفحات ويب حقيقية وجدها البحث لموضوع «{info['topic_title']}»:\n{listing}\n\n"
                  "لكل صفحة وبنفس الترتيب اكتب: اسم الجهة الناشرة كما يظهر من النطاق أو العنوان (لا تخمّن، وإن لم تكن "
                  "متأكداً فاكتب اسم النطاق)، وجملة قصيرة عن فائدة الصفحة للبحث بناءً على عنوانها فقط ودون إضافة معلومات.\n"
                  'أخرج JSON صالحاً فقط: {"items": [{"org": "...", "use": "..."}]}')
    data = await _call_json(prompt, f"{info['code']}-srcdesc", max_tokens=2000)
    items = data.get("items") if isinstance(data, dict) else []
    out = []
    for i, g in enumerate(good):
        it = items[i] if i < len(items) and isinstance(items[i], dict) else {}
        out.append({"name": g["title"], "org": _s(it.get("org")) or g["host"], "url": g["url"],
                    "use": _s(it.get("use"))})
    return out


async def _catalog_sources(info: dict) -> list:
    entries = CATALOG.get(SUBJECT_KEYS.get(info["subject_name"], ""), [])
    if not entries:
        return []
    async with httpx.AsyncClient(timeout=8) as client:
        checked = await asyncio.gather(*[_check_url(client, e["url"]) for e in entries])
    ok = [dict(e, url=(r["url"] if r else e["url"])) for e, r in zip(entries, checked) if r]
    # لو الشبكة غير متاحة لا نترك القائمة فارغة: روابط رسمية معروفة (لم يُتحقق منها)
    return ok or [dict(e) for e in entries]


async def _build_sources(info: dict, cache: dict, code: str) -> list:
    base = _base_sources(info)
    today = datetime.date.today().isoformat()
    if "sources_real" in cache:
        extra = cache["sources_real"]
    else:
        extra = []
        if SOURCES_GROUNDING:
            try:
                good = await _real_sources(info)
                if len(good) >= 3:
                    extra = await _describe_sources(info, good)
            except Exception as exc:  # noqa: BLE001
                log.warning("%s: تعذر البحث الحي عن المصادر، نستخدم الكتالوج: %s", code, exc)
        if len(extra) < 6:   # نكمل من الكتالوج الرسمي دون تكرار
            have = {e.get("url", "").split("//")[-1].split("/")[0].replace("www.", "") for e in extra}
            for e in await _catalog_sources(info):
                host = e.get("url", "").split("//")[-1].split("/")[0].replace("www.", "")
                if host not in have and len(extra) < 8:
                    extra.append(e)
                    have.add(host)
        cache["sources_real"] = extra
        _save_cache(code, cache)
    out = [dict(b, accessed=today if b.get("url") else "") for b in base]
    n = len(out)
    for it in extra:
        n += 1
        out.append({"n": n, "name": it["name"], "org": it.get("org", ""), "url": it.get("url", ""),
                    "use": it.get("use", ""), "accessed": today})
    return out


def _axis_range(info: dict) -> dict:
    tg = _targets(info)
    return dict(lo=tg["lo"], hi=tg["hi"], minimum=tg["minimum"])


async def generate_research(info: dict) -> dict:
    code = info["code"]
    cache = _load_cache(code)   # أجزاء اكتملت في محاولة سابقة فلا نعيد كتابتها
    if cache:
        log.info("%s: استئناف من الكاش (%s)", code, ", ".join(sorted(cache)))

    async def cached(key: str, prompt: str, max_tokens: int):
        if key not in cache:
            cache[key] = await _call_json(prompt, f"{code}-{key}", max_tokens=max_tokens)
            _save_cache(code, cache)
        return cache[key]

    # 0) المصادر الحقيقية (بحث حي + فحص الروابط، وإلا كتالوج رسمي احتياطي)
    sources = await _build_sources(info, cache, code)

    # 1) المحاور الخمسة بالتوازي
    async def axis_task(i: int) -> list:
        key = f"axisb{i}"
        if key not in cache:
            cache[key] = await _gen_axis(info, i, sources, **_axis_range(info))
            _save_cache(code, cache)
        return cache[key]

    axes = list(await asyncio.gather(*[axis_task(i) for i in range(len(info["axes"]))]))

    # لو جاء جزء ناقص نعيد توليده تلقائياً بدل إفشال الطلب
    for attempt in range(1, 4):
        # 2) باقي الأجزاء + دليل المناقشة بالتوازي
        frame_raw, oral_raw = await asyncio.gather(
            cached("frameb", _frame_prompt(info, axes, sources), 9000),
            cached("oral", _oral_prompt(info, axes), 8000),
        )
        frame_raw = _unwrap_frame(_as_frame(frame_raw))
        applied = frame_raw.get("applied") or {}
        if isinstance(applied, list):  # قائمة كتل مباشرة، أو كائن داخل قائمة
            if len(applied) == 1 and isinstance(applied[0], dict) and "blocks" in applied[0]:
                applied = applied[0]
            else:
                applied = {"blocks": applied}
        elif not isinstance(applied, dict):
            applied = {"blocks": applied}
        result = {
            "intro": _norm_blocks(frame_raw.get("intro")),
            "axes": axes,
            "applied": {"title": _s(applied.get("title")), "blocks": _norm_blocks(applied)},
            "conclusion": _norm_blocks(frame_raw.get("conclusion")),
            "recommendations": _paras(frame_raw.get("recommendations")),
            "objectives": _paras(frame_raw.get("objectives")),
            "limitations": _paras(frame_raw.get("limitations")),
            "sources": sources,
            "oral": _normalize_oral(oral_raw, info),
        }
        bad = []
        if not result["intro"] or not result["conclusion"] or not result["applied"]["blocks"]:
            bad.append("frameb")
        if not any(o["qa"] for o in result["oral"]):
            bad.append("oral")
        if not bad:
            break
        log.warning("%s: أجزاء ناقصة (محاولة %d): %s، مفاتيح الرد: %s",
                    code, attempt, bad, list(frame_raw)[:10])
        for k in bad:
            cache.pop(k, None)  # لا نحتفظ برد تالف في الكاش
        _save_cache(code, cache)
    else:
        raise RuntimeError("أجزاء ناقصة في الرد (مقدمة/خاتمة/تطبيقي/دليل المناقشة)")

    # 3) ضبط الطول الكلي 3000-5000 كلمة (لو فشل الضبط لا نفقد البحث)
    try:
        await _rebalance(info, result, sources)
    except Exception as exc:  # noqa: BLE001
        log.warning("%s: تعذر ضبط الطول: %s", code, exc)
    if info.get("subject_name") in ("الرياضيات", "الفيزياء"):
        result = _tidy_math(result)
    result["word_count"] = _body_words(result)
    log.info("%s: total body words = %d", code, result["word_count"])
    _clear_cache(code)
    return result
