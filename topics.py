# -*- coding: utf-8 -*-
"""قاعدة بيانات الموضوعات الرسمية (30 موضوعاً).

كل موضوع: title (العنوان) - question (السؤال الرئيسي) - axes (المحاور/الأسئلة الخمسة).
"""

SUBJECTS = {
    # ------------------------------------------------------------------
    "ar": {
        "name": "اللغة العربية",
        "lang": "ar",
        "topics": [
            {
                "title": "التحول الرقمي والهوية",
                "question": "ما أثر تطبيق أساليب التحول الرقمي على تعزيز الهوية الثقافية واللغوية لدى طلاب المرحلة الثانوية في المدارس المصرية؟",
                "axes": [
                    "أثر المنصات والمحتوى الرقمي العربي في تشكيل الوعي اللغوي لدى الشباب.",
                    "مدى انعكاس استخدام وسائل التواصل الاجتماعي على تمسك الشباب بالتراث الثقافي.",
                    "دور أدوات التعلم الإلكترونية في تعزيز الشغف باللغة العربية والهوية الوطنية.",
                    "التحديات اللغوية والثقافية الناتجة عن الانغماس في الفضاء الرقمي العالمي.",
                    "آليات ومقترحات مبتكرة لاستثمار التقنية في ترسيخ الهوية واللغة الوطنية لدى النشء.",
                ],
            },
            {
                "title": "الذكاء الاصطناعي واللغة",
                "question": "كيف تؤثر أدوات وتطبيقات الذكاء الاصطناعي التوليدي على مهارات التعبير باللغة العربية الإبداعية والكتابية لدى شباب الوطن؟",
                "axes": [
                    "مدى دقة أدوات التدقيق الإملائي والنحوي بالذكاء الاصطناعي مقارنة بالقواعد الأصيلة.",
                    "أثر الاعتماد على تطبيقات الذكاء الاصطناعي في إضعاف أو تطوير الثروة اللغوية والأسلوبية لدى الطالب.",
                    "مقارنة النصوص التوليدية الآلية بالنص البشري الإبداعي من حيث الأسلوب.",
                    "الأخلاقيات البحثية والأكاديمية لاستخدام الذكاء الاصطناعي في كتابة البحوث والأدب.",
                    "الرؤى المستقبلية الممكنة لاستغلال الذكاء الاصطناعي في تطوير طرق تعليم اللغة العربية.",
                ],
            },
            {
                "title": "العامية والفصحى في الإعلانات",
                "question": "ما مدى تأثير استخدام اللغة الفصحى مقابل العامية في الإعلانات التجارية على سلوك المستهلك وزيادة القبول الاجتماعي لدى الشباب المصري؟",
                "axes": [
                    "أسباب انتشار واستخدام العامية في المحتوى الإعلاني المرئي والمكتوب.",
                    "أثر الاعتماد على الإعلانات العامية في زيادة الأخطاء اللغوية الشائعة.",
                    "دراسة أسلوبية تحليلية للإعلانات المبتكرة التي دمجت بين الفصحى والعامية ومدى استجابة الجمهور لها.",
                    "تفضيلات الجمهور المستهدف وانطباعاتهم تجاه الإعلانات الصادرة بلغة فصيحة ميسرة.",
                    "دور التشريعات والقوانين والمؤسسات الإعلامية في صون وحماية اللغة الفصحى في الإعلانات.",
                ],
            },
            {
                "title": "الأدب وصورة المجتمع المصري",
                "question": "كيف يعكس الأدب الروائي والقصصي صورة الطبقة المتوسطة والتغيرات المعيشية والاجتماعية والاقتصادية في المجتمع المصري لدى القراء في العصر الحديث؟",
                "axes": [
                    "صورة الطبقة المتوسطة والتغيرات المعيشية في الرواية والقصة المصرية المعاصرة.",
                    "التناقض والتفاعل بين حياة الريف وحياة المدينة في الأعمال الأدبية الحديثة.",
                    "معالجة قضايا المرأة والشباب ومشكلاتهم النفسية والاجتماعية في الأدب المصري.",
                    "دور السرد الأدبي والروائي في توثيق ذاكرة تاريخية واجتماعية تسجل واقع المجتمع المصري.",
                    "مدى تأثر القيم والنماذج الأخلاقية المجتمعية بالأنماط الشخصية المعروضة في الأدب.",
                ],
            },
            {
                "title": "القراءة الناقدة",
                "question": "ما دور استراتيجيات القراءة الناقدة في تنمية التفكير التحليلي وتمييز الأخبار الزائفة لدى طلاب المرحلة الثانوية؟",
                "axes": [
                    "المعايير والمؤشرات المستعملة للتمييز بين الحقائق العلمية في النصوص القرائية والآراء الشخصية.",
                    "كيفية كشف المغالطات المنطقية والانحيازات الفكرية في المقالات الصحفية.",
                    "أثر التفكير والأيديولوجيا في انتشار الشائعات والأخبار الزائفة عبر الإنترنت.",
                    "الوقوف على المعلومات المغلوطة في الخطاب والنصوص الأدبية والإعلامية.",
                    "الأساليب والأنشطة المقترحة لتطوير مهارة القراءة الناقدة ضمن المناهج والكتب الدراسية.",
                ],
            },
            {
                "title": "الخطأ اللغوي والفكر العلمي",
                "question": "كيف يؤثر شيوع الأخطاء اللغوية والنحوية والإملائية على سلامة الصياغة والدقة المفاهيمية بالفكر العلمي لدى الشباب؟",
                "axes": [
                    "تصنيف الأخطاء اللغوية والنحوية والإملائية الأكثر شيوعاً في الكتابة العلمية.",
                    "أثر الدقة اللغوية والتعبيرية في صياغة التعريفات والمفاهيم بوضوح دون غموض.",
                    "العلاقة بين الضوابط والقواعد النحوية والسلامة المنطقية في الصياغة العلمية.",
                    "دور التدقيق والمراجعة اللغوية في رفع جودة الكتابة.",
                    "البرامج والمقترحات العلاجية لتجاوز الضعف اللغوي لدى الكاتب.",
                ],
            },
            {
                "title": "البلاغة والخطاب الإعلامي التفاعلي",
                "question": "كيف يؤثر استثمار الأساليب البلاغية في الخطاب الإعلامي الرقمي على توجيه الرأي العام وبناء الوعي النقدي لدى طلاب المرحلة الثانوية؟",
                "axes": [
                    "أثر الاستعارة والرمزية في صناعة المحتوى الإعلامي ومخاطبة الجمهور.",
                    "دور الأساليب الإنشائية (كالاستفهام والنداء) في إثارة تفاعل المتابعين عبر منصات التواصل.",
                    "أثر الإيجاز والإطناب في صياغة العناوين الإخبارية والتغريدات.",
                    "التحديات البلاغية للجمهور المستهدف في كشف أساليب التضليل اللغوي والخداع.",
                    "مقترحات لتطوير مهارات «البلاغة الرقمية» التفاعلية لدى الشباب.",
                ],
            },
            {
                "title": "الحوار والتناظر والتسامح",
                "question": "كيف تسهم ممارسة المناظرات والحوار المنهجي في ترسيخ قيم التسامح وتقبل الآخر لدى طلاب المرحلة الثانوية؟",
                "axes": [
                    "الأصول وآداب الممارسات الحوارية والمناظرات في التراث العربي والحديث.",
                    "دور قدرة الطالب على تفنيد الحجج والآراء المخالفة في الحد من التعصب والتحيز الفكري.",
                    "مهارات الإنصات الفعال والإقناع الهادئ القائم على الدليل أثناء جلسات المناظرة.",
                    "أثر الحوار المستمر في بناء شخصية متسامحة ومنفتحة ثقافياً وتقبلاً للآخرين.",
                    "الآليات والأنشطة المقترحة لغرس ثقافة المناظرة والحوار داخل المؤسسات التعليمية.",
                ],
            },
            {
                "title": "صورة الوطن في الشعر والنثر",
                "question": "كيف أثرت التغيرات التاريخية والسياسية على تنوع وتطور صورة الوطن في الشعر والنثر لدى الأدباء المصريين؟",
                "axes": [
                    "تنوع دلالات ورموز وإسقاطات كلمة «الوطن» بين الأدباء.",
                    "تجليات مفهوم الغربة والحنين للوطن في أدب الشعر والنثر المصري المعاصر.",
                    "أثر الأزمات والحروب والأحداث الوطنية المفصلية في إثراء التجربة الشعورية.",
                    "رسم المعالم الجغرافية والإنسانية للوطن بين التعبير المباشر والرمزية والأسطورة.",
                    "دور النصوص الأدبية الوطنية المدرسية في تعزيز الوعي القومي والانتماء لدى الأجيال الجديدة.",
                ],
            },
            {
                "title": "رحلة البطل في الرواية",
                "question": "كيف تؤثر البنية الأسلوبية لنمط «رحلة البطل» على تشكيل الوعي والنضج الذاتي لشخصيات الروايات العربية المعاصرة الموجهة للشباب العربي؟",
                "axes": [
                    "مراحل نموذج «رحلة البطل» وتطبيقها في السرد العربي (الدعوة، العتبة، التحديات، العودة).",
                    "التحول والتطور الفكري والنفسي لشخصية البطل من بدايتها حتى نهايتها.",
                    "دور الشخصيات المساعدة (المرشد) والشخصيات المضادة (الخصم) في إعاقة أو دعم رحلة البطل.",
                    "دلالات المعاناة والرموز والصعاب التي يواجهها البطل في الرواية المصرية والعربية الحديثة.",
                    "مدى انعكاس نموذج رحلة البطل الأدبي على واقع الشباب وتحدياتهم الحياتية.",
                ],
            },
        ],
    },
    # ------------------------------------------------------------------
    "en": {
        "name": "اللغة الإنجليزية",
        "lang": "en",
        "topics": [
            {
                "title": "History Told Through School Life",
                "question": "What would a school museum need to show to explain changes in Egyptian students' lives since their grandparents' generation?",
                "axes": [
                    "How have learning materials used by Egyptian students changed across generations?",
                    "How have teaching methods developed since their grandparents' school days?",
                    "How has access to schooling changed for different groups of students?",
                    "How have school activities changed?",
                    "How have examinations and methods of assessing learning changed over time?",
                ],
            },
            {
                "title": "Food as a Historical Archive",
                "question": "What can the history of one familiar Egyptian dish change family life?",
                "axes": [
                    "How have the dish's main ingredients changed over time?",
                    "What evidence connects the dish's ingredients or preparation to trade and migration?",
                    "How and why has the recipe changed across generations?",
                    "How does sharing the dish reflect changing family practices?",
                    "How reliable are the different stories about the dish's origin?",
                ],
            },
            {
                "title": "A School Day That Supports Sleep",
                "question": "Which two realistic changes to a teenager's school-day routine could best protect time for sleep?",
                "axes": [
                    "What does reliable research suggest about teenagers' sleep needs?",
                    "How does travel time to and from school affect opportunities for sleep?",
                    "How does homework demand influence students' evening routines?",
                    "How do family responsibilities and other evening commitments affect bedtime?",
                    "Which two routine changes are most feasible for students, and why?",
                ],
            },
            {
                "title": "A Calmer Examination Week",
                "question": "What changes to an examination-week plan would reduce pressure while preserving effective preparation?",
                "axes": [
                    "Which revision methods support effective learning during examination week?",
                    "How do the amount and timing of revision affect students' workload?",
                    "How can short breaks be included without reducing useful study time?",
                    "What kinds of support can students access when preparing for examinations?",
                    "How could a revision plan respond to unexpected disruptions?",
                ],
            },
            {
                "title": "Movement Within a Crowded School",
                "question": "What practical design would allow students to include short movement breaks without disrupting lessons?",
                "axes": [
                    "What evidence supports the use of short movement breaks during the school day?",
                    "How does classroom layout affect the types of movement breaks students can do safely?",
                    "When could short activity breaks fit into the timetable without interrupting learning?",
                    "How could movement activities be adapted for students with different physical abilities?",
                    "How could students move into and out of activity breaks quickly and calmly?",
                ],
            },
            {
                "title": "The Reading Escape Room",
                "question": "Which puzzle sequence could encourage teenagers to read closely rather than guess answers?",
                "axes": [
                    "How can clues about characters test careful understanding of a text?",
                    "How can events and sequence clues encourage students to follow a text closely?",
                    "How can vocabulary clues require readers to use context?",
                    "How can inference puzzles encourage students to support answers with evidence?",
                    "How can testing the puzzles reveal whether they reward close reading rather than guessing?",
                ],
            },
            {
                "title": "The Mini Arts Festival",
                "question": "How could a small school festival give equal visibility to five different creative interests?",
                "axes": [
                    "How could visual art be displayed so that visitors engage with it?",
                    "How could spoken-word performances be included in the festival?",
                    "How could short drama performances be organized fairly?",
                    "How could music or rhythm activities be presented within available school resources?",
                    "How could crafts be showcased alongside the other creative interests?",
                ],
            },
            {
                "title": "Choosing What to Share",
                "question": "What checking process should a student use before forwarding a claim that could affect another person's reputation?",
                "axes": [
                    "How can a student check whether the original source of a claim is credible?",
                    "How can missing context change the meaning of a statement, image or message?",
                    "When should a student seek consent before sharing information about another person?",
                    "What consequences could sharing an inaccurate or private claim have?",
                    "What should a student do to correct a claim already shared in error?",
                ],
            },
            {
                "title": "Where a School's Electricity Goes",
                "question": "Which three school electricity uses offer the most realistic opportunities for reducing avoidable consumption?",
                "axes": [
                    "How much electricity is used for lighting, and when might use be unnecessary?",
                    "How do cooling systems contribute to electricity consumption during the school day?",
                    "When are computers and other digital devices using electricity unnecessarily?",
                    "How much avoidable use may come from devices left on standby?",
                    "How could changes to schedules reduce electricity use without affecting learning?",
                ],
            },
            {
                "title": "Trees or Shade Structures",
                "question": "When would trees, shade structures or a combination offer the best response to a hot school courtyard?",
                "axes": [
                    "How do sunlight and existing shade patterns change across the school courtyard?",
                    "What growing conditions, water and maintenance would suitable trees require?",
                    "Which shade-structure designs could fit the courtyard safely and effectively?",
                    "How do the costs and upkeep of trees and shade structures compare?",
                    "How would each option affect students' ability to access and use shaded spaces?",
                ],
            },
        ],
    },
    # ------------------------------------------------------------------
    "hi": {
        "name": "التاريخ الوطني",
        "lang": "ar",
        "topics": [
            {
                "title": "دور مصر في مساندة حركات التحرر (ليبيا - تونس - الجزائر - المغرب - اليمن)",
                "question": "إلى أي مدى كان دور مصر أقوى في مساندة الدول التالية (ليبيا - تونس - الجزائر - المغرب - اليمن)؟",
                "axes": [
                    "دور مصر في تحرر (ليبيا) عسكرياً وسياسياً وإعلامياً ودبلوماسياً.",
                    "دور مصر في تحرر (تونس) عسكرياً وسياسياً وإعلامياً ودبلوماسياً.",
                    "دور مصر في تحرر (الجزائر) عسكرياً وسياسياً وإعلامياً ودبلوماسياً.",
                    "دور مصر في تحرر (المغرب) عسكرياً وسياسياً وإعلامياً ودبلوماسياً.",
                    "دور مصر في (اليمن) عسكرياً وسياسياً وإعلامياً ودبلوماسياً، مع مقارنة أي الدول كان دور مصر أقوى في مساندتها.",
                ],
            },
            {
                "title": "العامل الأقوى في خروج العدوان الثلاثي من مصر",
                "question": "أي مما يلي كان العامل الأقوى في خروج العدوان الثلاثي من مصر: المقاومة الشعبية أم التوازنات الدولية؟",
                "axes": [
                    "المقاومة الشعبية الميدانية والمسلحة (مدينة بورسعيد).",
                    "المقاومة في الإسماعيلية والسويس.",
                    "أثر التوازنات الدولية في انسحاب العدوان الثلاثي.",
                    "سلاح الإعلام والثقافة والمقاومة المعنوية.",
                    "التلاحم بين الشعب والجيش المصري في مقاومة العدوان الثلاثي.",
                ],
            },
            {
                "title": "موقف بريطانيا وفرنسا من إعادة قناة السويس 1968م",
                "question": "إلى أي مدى كانت بريطانيا وفرنسا ستقوم بإعادة قناة السويس إلى مصر بعد انتهاء فترة امتياز قناة السويس 1968م بناءً على مواقفهم في البلاد التالية: الهند وغانا وكينيا والجزائر وفيتنام؟",
                "axes": [
                    "حالة (الهند).",
                    "حالة (غانا).",
                    "حالة (كينيا).",
                    "حالة (الجزائر).",
                    "حالة (فيتنام).",
                ],
            },
            {
                "title": "دور أحمس الأول في طرد الهكسوس من مصر",
                "question": "إلى أي مدى كان أحمس الأول هو صاحب الدور الرئيسي في طرد الهكسوس من مصر؟",
                "axes": [
                    "دخول الهكسوس مصر: التمهيد واختيار العاصمة أواريس.",
                    "البدايات: دور الأجداد والآباء (سقنن رع).",
                    "دور (كامس).",
                    "دور المرأة (إياح حتب وأحمس نفرتاري).",
                    "معارك أحمس الحاسمة وتأمين الجبهة الجنوبية.",
                ],
            },
            {
                "title": "دور مصر الرئيسي في مواجهة المغول",
                "question": "إلى أي مدى كان لمصر دور رئيسي في مواجهة المغول؟",
                "axes": [
                    "تداعيات سقوط بغداد والاستعداد المصري للمواجهة.",
                    "معركة عين جالوت (1260م): العبقرية العسكرية والتكتيك الحربي.",
                    "التعبئة الاقتصادية والشعبية ودعم الجبهة الداخلية.",
                    "كيف أثرت الانقسامات داخل الإمبراطورية المغولية في قدرتها على مواصلة التوسع؟",
                    "تأمين حدود الشام وتصفية الخطر المغولي (عهد بيبرس وما بعده).",
                ],
            },
            {
                "title": "أثر ثورة 1919م على النواحي الاجتماعية في مصر",
                "question": "إلى أي مدى أثرت ثورة 1919م على النواحي الاجتماعية في المجتمع المصري؟",
                "axes": [
                    "أوضاع المجتمع المصري قبل ثورة 1919م.",
                    "المرأة المصرية والتغير في مكانتها مجتمعياً.",
                    "مشاركة مختلف فئات المجتمع المصري في الثورة في تعزيز روح الوحدة الوطنية.",
                    "الثورة الثقافية والفنية ودورها في تغير السلوك والمفاهيم.",
                    "أثر الثورة في الوحدة الوطنية والمواطنة والهوية المصرية.",
                ],
            },
            {
                "title": "أثر ثورة 1952م على النواحي الاجتماعية في مصر",
                "question": "إلى أي مدى أثرت ثورة 1952م على النواحي الاجتماعية في المجتمع المصري؟",
                "axes": [
                    "دراسة الأوضاع الاجتماعية في الريف المصري قبل 1952م.",
                    "مجانية التعليم وتكافؤ الفرص.",
                    "الطبقة العاملة والحقوق العمالية.",
                    "تمكين المرأة والخدمات والرعاية الصحية الاجتماعية.",
                    "قوانين الإصلاح الزراعي وأثرها على تغيير الأوضاع الاجتماعية للفلاحين.",
                ],
            },
            {
                "title": "دور الإرادة الشعبية في مواجهة الاحتلال البريطاني",
                "question": "إلى أي مدى كان للإرادة الشعبية دور في مواجهة الاحتلال البريطاني؟",
                "axes": [
                    "أحوال مصر قبيل الاحتلال البريطاني.",
                    "المقاومة الشعبية المبكرة والوعي القومي (1882م - 1914م).",
                    "الوحدة الوطنية وثورة 1919م.",
                    "المقاومة الاقتصادية.",
                    "الكفاح المسلح وكتائب الفدائيين في القناة (1945م - 1956م).",
                ],
            },
            {
                "title": "أثر الحرب العالمية الأولى على مصر",
                "question": "إلى أي مدى أثرت الحرب العالمية الأولى على مصر؟",
                "axes": [
                    "أحوال المجتمع المصري الاجتماعية قبيل الحرب العالمية الأولى.",
                    "التحولات السياسية وإعلان الحماية البريطانية (1914م).",
                    "التأثيرات على الحياة الاقتصادية في مصر.",
                    "التأثيرات العسكرية.",
                    "إلى أي مدى ساهمت أشكال المقاومة الشعبية ضد الإنجليز في تغيير السياسة البريطانية تجاه مصر بعد الحرب العالمية الأولى؟",
                ],
            },
            {
                "title": "تلاحم الشعب والجيش لاسترداد الأراضي المصرية (1967 - 1989م)",
                "question": "إلى أي مدى تلاحم الشعب والجيش لاسترداد الأراضي المصرية من عام 1967م وحتى 1989م؟",
                "axes": [
                    "إعادة البناء وصمود الجبهة الداخلية وحرب الاستنزاف (1967 - 1970م).",
                    "المقاومة الشعبية في حرب أكتوبر (1973م).",
                    "دور وسائل الإعلام في التعبئة المعنوية للشعب (1967 - 1973م).",
                    "الدور الدبلوماسي: مفاوضات السلام وعودة طابا لمصر (1989م).",
                    "الدروس المستفادة من تجربة الـ 22 عاماً (1967 - 1989م) في تأمين الأمن القومي للوطن.",
                ],
            },
        ],
    },
}


def get_topic(subject: str, idx: int) -> dict:
    return SUBJECTS[subject]["topics"][idx]
