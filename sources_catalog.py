# -*- coding: utf-8 -*-
"""مصادر احتياطية حقيقية (بوابات رسمية ومؤسسات معروفة) لكل مادة.
تُستخدم لو تعذّر البحث الحي على الويب. كل رابط يُفحص وقت التشغيل ويُستبعد لو لم يفتح."""

CATALOG = {
    "ar": [
        {"name": "الموقع الرسمي لمجمع اللغة العربية بالقاهرة", "org": "مجمع اللغة العربية بالقاهرة",
         "url": "https://www.arabicacademy.org.eg",
         "use": "الرجوع إلى القرارات والمعاجم والمصطلحات اللغوية المعتمدة."},
        {"name": "معجم الدوحة التاريخي للغة العربية", "org": "المركز العربي للأبحاث ودراسة السياسات",
         "url": "https://www.dohadictionary.org",
         "use": "التحقق من دلالات الألفاظ وتطورها التاريخي."},
        {"name": "الهيئة العامة للاستعلامات", "org": "الهيئة العامة للاستعلامات (مصر)",
         "url": "https://www.sis.gov.eg",
         "use": "معلومات رسمية عن الثقافة والمجتمع والإعلام في مصر."},
        {"name": "منظمة اليونسكو", "org": "UNESCO",
         "url": "https://www.unesco.org/ar",
         "use": "تقارير ودراسات دولية عن التعليم واللغة والثقافة."},
        {"name": "مكتبة الإسكندرية", "org": "مكتبة الإسكندرية",
         "url": "https://www.bibalex.org",
         "use": "مصادر ثقافية وأدبية وأرشيف رقمي موثوق."},
    ],
    "en": [
        {"name": "LearnEnglish", "org": "British Council", "url": "https://learnenglish.britishcouncil.org",
         "use": "Reliable explanations of English language skills and usage."},
        {"name": "Cambridge Dictionary", "org": "Cambridge University Press & Assessment",
         "url": "https://dictionary.cambridge.org", "use": "Checking meanings, usage and examples."},
        {"name": "UNESCO", "org": "UNESCO", "url": "https://www.unesco.org",
         "use": "International reports and guidance on education."},
        {"name": "World Health Organization", "org": "WHO", "url": "https://www.who.int",
         "use": "Health-related evidence (sleep, physical activity, wellbeing)."},
        {"name": "OECD Education", "org": "OECD", "url": "https://www.oecd.org/education",
         "use": "International data and studies about schools and learning."},
    ],
    "hi": [
        {"name": "بوابة الآثار المصرية", "org": "وزارة السياحة والآثار", "url": "https://egymonuments.gov.eg",
         "use": "معلومات رسمية عن الآثار والمواقع التاريخية المصرية."},
        {"name": "Encyclopaedia Britannica", "org": "Britannica", "url": "https://www.britannica.com",
         "use": "مقالات مرجعية عن الشخصيات والعصور التاريخية."},
        {"name": "The Metropolitan Museum of Art — Timeline of Art History", "org": "The Met",
         "url": "https://www.metmuseum.org/toah", "use": "خلفية تاريخية وأثرية عن عصور مصر القديمة."},
        {"name": "الهيئة العامة للاستعلامات", "org": "الهيئة العامة للاستعلامات (مصر)",
         "url": "https://www.sis.gov.eg", "use": "معلومات رسمية عن تاريخ مصر وأحداثها الوطنية."},
        {"name": "ذاكرة مصر المعاصرة", "org": "مكتبة الإسكندرية",
         "url": "https://modernegypt.bibalex.org", "use": "وثائق وصور ومواد أرشيفية عن تاريخ مصر الحديث."},
        {"name": "الموقع الرسمي لهيئة قناة السويس", "org": "هيئة قناة السويس",
         "url": "https://www.suezcanal.gov.eg", "use": "تاريخ القناة وبياناتها الرسمية."},
        {"name": "وزارة الخارجية المصرية", "org": "وزارة الخارجية المصرية",
         "url": "https://www.mfa.gov.eg", "use": "مواقف مصر الدبلوماسية ودورها الإقليمي والدولي."},
        {"name": "مكتبة الإسكندرية", "org": "مكتبة الإسكندرية", "url": "https://www.bibalex.org",
         "use": "مراجع تاريخية وأرشيف رقمي."},
    ],
    "ai": [
        {"name": "NIST AI Risk Management Framework", "org": "المعهد الوطني الأمريكي للمعايير والتكنولوجيا (NIST)",
         "url": "https://www.nist.gov/itl/ai-risk-management-framework",
         "use": "إطار دولي لمخاطر الذكاء الاصطناعي والمساءلة والموثوقية."},
        {"name": "UNESCO — الذكاء الاصطناعي", "org": "UNESCO", "url": "https://www.unesco.org/en/artificial-intelligence",
         "use": "الضوابط الأخلاقية الدولية لاستخدام الذكاء الاصطناعي في التعليم."},
        {"name": "OWASP Foundation", "org": "OWASP", "url": "https://owasp.org",
         "use": "مبادئ وتهديدات أمان تطبيقات الويب (مثل حقن SQL)."},
        {"name": "MDN Web Docs", "org": "Mozilla", "url": "https://developer.mozilla.org",
         "use": "شرح تقني موثوق لـ HTML وCSS وJavaScript وبروتوكول HTTP."},
        {"name": "CISA — Cybersecurity & Infrastructure Security Agency", "org": "CISA", "url": "https://www.cisa.gov",
         "use": "إرشادات الاستجابة للحوادث وأمن الشبكات."},
        {"name": "W3C", "org": "World Wide Web Consortium", "url": "https://www.w3.org",
         "use": "المعايير الدولية لتقنيات الويب."},
    ],
}

CATALOG["math"] = [
    {"name": "Khan Academy — Math", "org": "Khan Academy", "url": "https://www.khanacademy.org/math",
     "use": "شروحات وأمثلة محلولة للمفاهيم الرياضية."},
    {"name": "Wolfram MathWorld", "org": "Wolfram Research", "url": "https://mathworld.wolfram.com",
     "use": "تعريفات وقوانين رياضية دقيقة."},
    {"name": "MIT OpenCourseWare — Mathematics", "org": "Massachusetts Institute of Technology",
     "url": "https://ocw.mit.edu/search/?d=Mathematics", "use": "مواد جامعية مفتوحة في الرياضيات."},
    {"name": "Desmos Graphing Calculator", "org": "Desmos Studio", "url": "https://www.desmos.com/calculator",
     "use": "رسم الدوال والتحقق من النماذج الرياضية بيانياً."},
    {"name": "بنك المعرفة المصري — الرياضيات", "org": "بنك المعرفة المصري", "url": "https://www.ekb.eg",
     "use": "مراجع علمية وتعليمية محكّمة."},
]
CATALOG["phys"] = [
    {"name": "PhET Interactive Simulations", "org": "University of Colorado Boulder",
     "url": "https://phet.colorado.edu", "use": "محاكاة فيزيائية تفاعلية للتجارب والمفاهيم."},
    {"name": "HyperPhysics", "org": "Georgia State University", "url": "http://hyperphysics.phy-astr.gsu.edu",
     "use": "شرح مبسط للقوانين الفيزيائية وروابطها."},
    {"name": "NIST Physical Measurement Laboratory", "org": "NIST", "url": "https://www.nist.gov/pml",
     "use": "ثوابت وقياسات فيزيائية معتمدة."},
    {"name": "LibreTexts Physics", "org": "LibreTexts", "url": "https://phys.libretexts.org",
     "use": "كتب جامعية مفتوحة في الفيزياء."},
    {"name": "CERN", "org": "CERN", "url": "https://home.cern", "use": "مصدر رسمي للفيزياء الحديثة."},
]

def _src(name, org, url, use):
    return {"name": name, "org": org, "url": url, "use": use}


CATALOG["chem"] = [
    _src("LibreTexts Chemistry", "LibreTexts", "https://chem.libretexts.org", "شرح المفاهيم والقوانين الكيميائية."),
    _src("PubChem", "NIH", "https://pubchem.ncbi.nlm.nih.gov", "خواص المواد وبيانات السلامة."),
    _src("NIST Chemistry WebBook", "NIST", "https://webbook.nist.gov", "قيم ثرموديناميكية مرجعية."),
    _src("PhET Interactive Simulations", "University of Colorado", "https://phet.colorado.edu", "محاكاة التجارب."),
]
CATALOG["acc"] = [
    _src("IFRS Foundation", "IFRS", "https://www.ifrs.org", "المعايير المحاسبية الدولية."),
    _src("OpenStax Principles of Accounting", "OpenStax", "https://openstax.org/subjects/business", "مفاهيم وأمثلة محاسبية."),
    _src("Investopedia", "Investopedia", "https://www.investopedia.com", "تعريف المصطلحات المالية."),
]
CATALOG["bus"] = [
    _src("OpenStax Business", "OpenStax", "https://openstax.org/subjects/business", "مفاهيم الإدارة والأعمال."),
    _src("جهاز تنمية المشروعات", "MSMEDA", "https://www.msmeda.org.eg", "المشروعات الصغيرة في مصر."),
    _src("OECD", "OECD", "https://www.oecd.org", "تقارير عن المشروعات والحوكمة."),
]
CATALOG["fr"] = [
    _src("TV5MONDE — Apprendre le français", "TV5MONDE", "https://apprendre.tv5monde.com", "Vocabulaire et exercices."),
    _src("RFI — Français facile", "RFI", "https://francaisfacile.rfi.fr", "Textes en français simple."),
    _src("Le Robert", "Le Robert", "https://dictionnaire.lerobert.com", "Vérification des mots."),
]
CATALOG["de"] = [
    _src("Goethe-Institut", "Goethe-Institut", "https://www.goethe.de", "Sprache und Kultur."),
    _src("DW Deutsch lernen", "Deutsche Welle", "https://learngerman.dw.com", "Einfache Texte und Übungen."),
    _src("Duden", "Duden", "https://www.duden.de", "Rechtschreibung und Bedeutung."),
]

SUBJECT_KEYS = {
    "الكيمياء": "chem", "المحاسبة": "acc", "إدارة الأعمال": "bus",
    "اللغة الفرنسية": "fr", "اللغة الألمانية": "de",
    "الرياضيات": "math",
    "الفيزياء": "phys",
    "اللغة العربية": "ar",
    "اللغة الإنجليزية": "en",
    "التاريخ الوطني": "hi",
    "البرمجة والذكاء الاصطناعي": "ai",
}
