import os
import json
import time
from google import genai
from google.genai import types

CATEGORY_WORD_TARGETS = {
    "latest": {
        "total": "800 to 1,500 words",
        "part_a_total": "450 to 800 words",
        "intro_words": "180-250 words",
        "eligibility_words": "270-550 words",
        "part_b_total": "350 to 700 words",
        "prep_docs_words": "150-300 words",
        "steps_words": "120-200 words",
        "faq_count": 7,
    },
    "admit": {
        "total": "500 to 900 words",
        "part_a_total": "250 to 450 words",
        "intro_words": "110-160 words",
        "eligibility_words": "140-290 words",
        "part_b_total": "250 to 450 words",
        "prep_docs_words": "100-180 words",
        "steps_words": "90-140 words",
        "faq_count": 5,
    },
    "result": {
        "total": "400 to 800 words",
        "part_a_total": "200 to 400 words",
        "intro_words": "90-140 words",
        "eligibility_words": "110-260 words",
        "part_b_total": "200 to 400 words",
        "prep_docs_words": "80-150 words",
        "steps_words": "80-130 words",
        "faq_count": 5,
    },
    "answer": {
        "total": "500 to 900 words",
        "part_a_total": "250 to 450 words",
        "intro_words": "110-160 words",
        "eligibility_words": "140-290 words",
        "part_b_total": "250 to 450 words",
        "prep_docs_words": "100-180 words",
        "steps_words": "90-140 words",
        "faq_count": 5,
    },
    "syllabus": {
        "total": "800 to 1,500 words",
        "part_a_total": "450 to 800 words",
        "intro_words": "160-230 words",
        "eligibility_words": "290-570 words",
        "part_b_total": "350 to 700 words",
        "prep_docs_words": "150-300 words",
        "steps_words": "120-200 words",
        "faq_count": 7,
    },
    "admission": {
        "total": "800 to 1,300 words",
        "part_a_total": "420 to 680 words",
        "intro_words": "160-220 words",
        "eligibility_words": "260-460 words",
        "part_b_total": "380 to 620 words",
        "prep_docs_words": "150-260 words",
        "steps_words": "120-180 words",
        "faq_count": 6,
    },
}

def detect_true_category(raw_title, raw_text, fallback_cat):
    text_check = (raw_title + " " + raw_text[:600]).lower()
    if any(k in text_check for k in ["admit card", "hall ticket", "call letter", "exam city"]):
        return "admit"
    if any(k in text_check for k in ["result", "merit list", "score card", "scorecard", "cut off", "shortlist"]):
        return "result"
    if any(k in text_check for k in ["answer key", "response sheet", "objection"]):
        return "answer"
    if any(k in text_check for k in ["syllabus", "exam pattern"]):
        return "syllabus"
    if any(k in text_check for k in ["admission", "counselling", "scholarship", "entrance exam", "jee", "neet", "cuet"]):
        return "admission"
    return fallback_cat

def call_gemini_with_retry(client, contents, config=None):
    for attempt in range(3):
        try:
            return client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=contents,
                config=config,
            )
        except Exception as e:
            if attempt < 2:
                print(f"   [RETRY {attempt+1}/2] Network/Server issue ({str(e)[:60]}...), 6 sec ruk kar dubara try kar rahe hain...")
                time.sleep(6)
            else:
                raise e

def build_exact_alertwala_html(facts, part_a, part_b, true_cat):
    """
    Category-wise balanced word count + Zero-Guessing Google SEO-optimized article aapke exact AlertWala Tailwind theme mein banata hai.
    """
    accent_map = {
        "latest": ("bg-brand-900", "bg-brand-100 text-brand-800"),
        "admit": ("bg-amber-600", "bg-amber-100 text-amber-800"),
        "result": ("bg-emerald-700", "bg-emerald-100 text-emerald-800"),
        "answer": ("bg-purple-700", "bg-purple-100 text-purple-800"),
        "syllabus": ("bg-rose-700", "bg-rose-100 text-rose-800"),
        "admission": ("bg-indigo-700", "bg-indigo-100 text-indigo-800"),
    }
    header_bg, badge_bg = accent_map.get(true_cat, ("bg-brand-900", "bg-brand-100 text-brand-800"))

    # Important Dates
    dates_html = "\n".join(
        f'<div class="py-2.5 flex flex-col sm:flex-row justify-between gap-1"><span class="text-slate-600 font-medium">{d["label"]}:</span> <span class="font-bold text-slate-900">{d["value"]}</span></div>'
        for d in facts["important_dates"]
    )

    # Left & Right Boxes
    left_items = "\n".join(f"<li>• {item}</li>" for item in facts["left_box_items"])
    right_items = "\n".join(f"<li>• {item}</li>" for item in facts["right_box_items"])

    # Main Table
    table_rows_html = "\n".join(
        f'<tr><td class="p-3 font-medium text-slate-800">{r["col1"]}</td><td class="p-3">{r["col2"]}</td><td class="p-3">{r["col3"]}</td></tr>'
        for r in facts["table_rows"]
    )

    # Official Links (Strict Filter: No WhatsApp/Telegram/App spam)
    BAD_WORDS = ("whatsapp", "telegram", "t.me", "download app", "install app", "join group", "join channel", "play.google")
    btn_colors = ["bg-brand-600 hover:bg-brand-700", "bg-amber-600 hover:bg-amber-700", "bg-emerald-600 hover:bg-emerald-700", "bg-purple-600 hover:bg-purple-700"]
    links_html = ""
    valid_idx = 0
    for lk in facts["important_links"]:
        check_str = f"{lk['label']} {lk['button_text']} {lk['url']}".lower()
        if any(bad in check_str for bad in BAD_WORDS):
            continue
        btn_cls = btn_colors[valid_idx % len(btn_colors)]
        valid_idx += 1
        links_html += f'''
        <div class="flex flex-col sm:flex-row items-center justify-between p-3 bg-slate-50 rounded-xl border border-slate-200 gap-3">
            <span class="font-semibold text-sm text-slate-900 text-center sm:text-left">{lk["label"]}</span>
            <a href="{lk["url"]}" target="_blank" rel="noopener noreferrer" class="w-full sm:w-auto text-center {btn_cls} text-white text-xs font-bold px-5 py-2.5 rounded-xl shadow transition">{lk["button_text"]}</a>
        </div>'''

    # Detailed FAQs + Google FAQPage JSON-LD Rich Snippet Schema
    faqs_html = ""
    faq_schema_items = []
    for idx, fq in enumerate(part_b["faqs"]):
        faqs_html += f'<div class="pb-3 border-b border-slate-100 last:border-0"><p class="font-bold text-slate-900">Q{idx+1}: {fq["question"]}</p><p class="mt-1 text-slate-600"><strong>Ans:</strong> {fq["answer"]}</p></div>\n'
        q_clean = fq["question"].replace('"', '\\"')
        a_clean = fq["answer"].replace('"', '\\"')
        faq_schema_items.append(f'{{"@type":"Question","name":"{q_clean}","acceptedAnswer":{{"@type":"Answer","text":"{a_clean}"}}}}')

    faq_json_ld = f"""
    <script type="application/ld+json">
    {{
      "@context": "https://schema.org",
      "@type": "FAQPage",
      "mainEntity": [{",".join(faq_schema_items)}]
    }}
    </script>
    """

    return f"""
        {faq_json_ld}

        <!-- 1. Hero Header & Comprehensive Introduction -->
        <div id="overview" class="bg-white rounded-3xl shadow-md border border-slate-200 p-6 sm:p-8 space-y-4">
            <div class="flex flex-wrap gap-2 items-center">
                <span class="bg-red-100 text-red-700 font-bold text-xs px-3 py-1 rounded-full uppercase">🔥 {true_cat.upper()} UPDATE 2026</span>
                <span class="{badge_bg} font-bold text-xs px-3 py-1 rounded-full">{facts["highlight_badge"]}</span>
            </div>
            <h1 class="text-2xl sm:text-3xl font-extrabold text-slate-900">{facts["title"]}</h1>
            <div class="text-sm text-slate-600 leading-relaxed space-y-3">
                {part_a["detailed_intro_html"]}
            </div>

            <!-- SEO Quick Jump Table of Contents -->
            <div class="bg-slate-50 rounded-2xl border border-slate-200 p-4 mt-4">
                <p class="font-bold text-xs uppercase tracking-wider text-brand-900 mb-2">📌 Quick Navigation (Table of Contents)</p>
                <div class="flex flex-wrap gap-2 text-xs font-semibold text-brand-700">
                    <a href="#important-dates" class="bg-white px-3 py-1.5 rounded-lg border border-slate-200 hover:bg-brand-50">📅 Important Dates</a>
                    <a href="#details-table" class="bg-white px-3 py-1.5 rounded-lg border border-slate-200 hover:bg-brand-50">📊 Complete Details</a>
                    <a href="#eligibility-pattern" class="bg-white px-3 py-1.5 rounded-lg border border-slate-200 hover:bg-brand-50">🎯 Eligibility & Process</a>
                    <a href="#how-to-apply" class="bg-white px-3 py-1.5 rounded-lg border border-slate-200 hover:bg-brand-50">📝 Step-by-Step Guide</a>
                    <a href="#important-links" class="bg-white px-3 py-1.5 rounded-lg border border-slate-200 hover:bg-brand-50">🔗 Direct Links</a>
                    <a href="#faqs" class="bg-white px-3 py-1.5 rounded-lg border border-slate-200 hover:bg-brand-50">❓ FAQs</a>
                </div>
            </div>
        </div>

        <!-- 2. Important Dates -->
        <div id="important-dates" class="bg-white rounded-2xl shadow-md border border-slate-200 overflow-hidden">
            <div class="{header_bg} text-white px-6 py-4 font-bold text-base flex items-center gap-2">
                <i class="fa-solid fa-calendar-days text-accent-yellow"></i> 📅 Important Dates (महत्वपूर्ण तिथियां)
            </div>
            <div class="p-6 divide-y divide-slate-100 text-sm">
                {dates_html}
            </div>
        </div>

        <!-- 3. Two Column Info Grid -->
        <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div class="bg-white rounded-2xl shadow-md border border-slate-200 p-6 space-y-3">
                <h2 class="font-bold text-brand-900 text-base border-b pb-2 flex items-center gap-2">
                    <i class="fa-solid fa-circle-check text-emerald-600"></i> {facts["left_box_title"]}
                </h2>
                <ul class="text-xs sm:text-sm text-slate-600 space-y-2">
                    {left_items}
                </ul>
            </div>
            <div class="bg-white rounded-2xl shadow-md border border-slate-200 p-6 space-y-3">
                <h2 class="font-bold text-brand-900 text-base border-b pb-2 flex items-center gap-2">
                    <i class="fa-solid fa-user-shield text-brand-600"></i> {facts["right_box_title"]}
                </h2>
                <ul class="text-xs sm:text-sm text-slate-600 space-y-2">
                    {right_items}
                </ul>
            </div>
        </div>

        <!-- 4. Complete Breakdown Table -->
        <div id="details-table" class="bg-white rounded-2xl shadow-md border border-slate-200 overflow-hidden">
            <div class="bg-purple-700 text-white px-6 py-4 font-bold text-base flex items-center gap-2">
                <i class="fa-solid fa-book-open"></i> 📊 {facts["table_heading"]}
            </div>
            <div class="p-6 space-y-4 overflow-x-auto">
                <table class="w-full text-left text-xs sm:text-sm text-slate-600 min-w-[420px]">
                    <thead class="bg-slate-100 text-slate-900 font-bold">
                        <tr>
                            <th class="p-3">{facts["table_col1_header"]}</th>
                            <th class="p-3">{facts["table_col2_header"]}</th>
                            <th class="p-3">{facts["table_col3_header"]}</th>
                        </tr>
                    </thead>
                    <tbody class="divide-y divide-slate-100">
                        {table_rows_html}
                    </tbody>
                </table>
            </div>
        </div>

        <!-- 5. Deep-Dive Analysis: Eligibility, Official Details & Selection Stages -->
        <div id="eligibility-pattern" class="bg-white rounded-2xl shadow-md border border-slate-200 p-6 sm:p-8 space-y-4">
            <h2 class="font-bold text-brand-900 text-lg border-b pb-2 flex items-center gap-2">
                <i class="fa-solid fa-graduation-cap text-brand-600"></i> 📋 Complete Eligibility, Official Rules & Selection Stages
            </h2>
            <div class="text-xs sm:text-sm text-slate-600 space-y-4 leading-relaxed">
                {part_a["eligibility_and_selection_html"]}
            </div>
        </div>

        <!-- 6. Document Checklist, Preparation & Verification Guidelines -->
        <div class="bg-white rounded-2xl shadow-md border border-slate-200 p-6 sm:p-8 space-y-4">
            <h2 class="font-bold text-brand-900 text-lg border-b pb-2 flex items-center gap-2">
                <i class="fa-solid fa-book text-rose-600"></i> 📚 Document Checklist, Preparation & Official Guidelines
            </h2>
            <div class="text-xs sm:text-sm text-slate-600 space-y-4 leading-relaxed">
                {part_b["preparation_and_docs_html"]}
            </div>
        </div>

        <!-- 7. Step-by-Step Guide & Common Mistakes to Avoid -->
        <div id="how-to-apply" class="bg-white rounded-2xl shadow-md border border-slate-200 p-6 sm:p-8 space-y-4">
            <h2 class="font-bold text-brand-900 text-lg border-b pb-2 flex items-center gap-2">
                <i class="fa-solid fa-list-check text-emerald-600"></i> 📝 Step-by-Step Online Process & Important Instructions
            </h2>
            <div class="text-xs sm:text-sm text-slate-600 space-y-4 leading-relaxed">
                {part_b["step_by_step_html"]}
            </div>
        </div>

        <!-- 8. Important Links -->
        <div id="important-links" class="bg-white rounded-2xl shadow-md border-2 border-emerald-600 overflow-hidden">
            <div class="bg-emerald-700 text-white px-6 py-4 font-bold text-base flex items-center gap-2">
                <i class="fa-solid fa-link"></i> 🔗 Important Links (Direct Official Actions)
            </div>
            <div class="p-6 space-y-4">
                {links_html}
            </div>
        </div>

        <!-- 9. Related Updates Internal Linking Box (Google Crawl Boost) -->
        <!-- RELATED_POSTS_BOX -->

        <!-- 10. Comprehensive FAQ Section -->
        <div id="faqs" class="bg-white rounded-2xl shadow-md border border-slate-200 p-6 sm:p-8 space-y-4">
            <h2 class="font-bold text-brand-900 text-lg border-b pb-2">❓ Frequently Asked Questions (FAQ)</h2>
            <div class="space-y-4 text-xs sm:text-sm text-slate-600 leading-relaxed">
                {faqs_html}
            </div>
        </div>
    """

def write_alertwala_post(raw_title, raw_content, category_hint="latest"):
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY set nahi hai!")

    client = genai.Client(api_key=api_key)
    true_cat = detect_true_category(raw_title, raw_content, category_hint)
    word_spec = CATEGORY_WORD_TARGETS[true_cat]

    category_box_rules = {
        "latest": "left_box: '💳 Application Fee', right_box: '⏳ Age Limit', table: Vacancy & Eligibility.",
        "admit": "left_box: '🪪 Mandatory Documents Required', right_box: '⚠️ Exam Day Instructions', table: Exam Schedule & Shift Timings.",
        "result": "left_box: '📊 Result & Scorecard Highlights', right_box: '🎯 Next Selection Stage', table: Cut-Off & Qualifying Details.",
        "answer": "left_box: '📝 Marking Scheme & Negative Marking', right_box: '⚖️ Objection Raise Rules', table: Paper-Wise Answer Key & Objection Dates.",
        "syllabus": "left_box: '📘 Exam Pattern Highlights', right_box: '💡 Best Preparation Tips', table: Subject-Wise Questions & Marks.",
        "admission": "left_box: '💳 Admission / Counselling Fee', right_box: '📄 Documents for Counselling', table: Course, Seats & Eligibility."
    }

    # --- CALL 1: Extract ONLY Verified Facts, Tables & Links (Zero Guessing) ---
    facts_prompt = f"""
    Extract strictly verified facts, dates, fees/instructions, table rows, and official links from the raw data below.
    Raw Title: {raw_title}
    Category: {true_cat.upper()} ({category_box_rules[true_cat]})
    Raw Data:
    {raw_content[:20000]}

    ZERO-GUESSING RULES (CRITICAL):
    1. NEVER invent, guess, or estimate any date, fee, age limit, vacancy count, or salary that is not explicitly present in the Raw Data.
    2. If a specific date, fee, or age limit is not mentioned in the Raw Data, write "Check Official Notification" instead of guessing.
    3. Create a high-CTR Google SEO 'title' (60-75 chars) and 'meta_description' (150-160 chars) using only verified facts.
    4. Never put 'get-details' or leading dates in 'title' or 'slug'.
    5. Extract EVERY SINGLE row of vacancy/exam/schedule data into 'table_rows'.
    6. Exclude WhatsApp, Telegram, and App Download links from 'important_links'. Only use URLs explicitly found in '=== EXTRACTED OFFICIAL LINKS ===' (or '#' if none found).
    """

    facts_resp = call_gemini_with_retry(
        client,
        facts_prompt,
        types.GenerateContentConfig(
            temperature=0.1,
            response_mime_type="application/json",
            response_schema={
                "type": "OBJECT",
                "properties": {
                    "title": {"type": "STRING"},
                    "short_card_title": {"type": "STRING"},
                    "slug": {"type": "STRING"},
                    "meta_description": {"type": "STRING"},
                    "meta_keywords": {"type": "STRING"},
                    "highlight_badge": {"type": "STRING"},
                    "important_dates": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {"label": {"type": "STRING"}, "value": {"type": "STRING"}},
                            "required": ["label", "value"],
                        },
                    },
                    "left_box_title": {"type": "STRING"},
                    "left_box_items": {"type": "ARRAY", "items": {"type": "STRING"}},
                    "right_box_title": {"type": "STRING"},
                    "right_box_items": {"type": "ARRAY", "items": {"type": "STRING"}},
                    "table_heading": {"type": "STRING"},
                    "table_col1_header": {"type": "STRING"},
                    "table_col2_header": {"type": "STRING"},
                    "table_col3_header": {"type": "STRING"},
                    "table_rows": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {"col1": {"type": "STRING"}, "col2": {"type": "STRING"}, "col3": {"type": "STRING"}},
                            "required": ["col1", "col2", "col3"],
                        },
                    },
                    "important_links": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {"label": {"type": "STRING"}, "button_text": {"type": "STRING"}, "url": {"type": "STRING"}},
                            "required": ["label", "button_text", "url"],
                        },
                    },
                },
                "required": [
                    "title", "short_card_title", "slug", "meta_description", "meta_keywords",
                    "highlight_badge", "important_dates", "left_box_title", "left_box_items",
                    "right_box_title", "right_box_items", "table_heading", "table_col1_header",
                    "table_col2_header", "table_col3_header", "table_rows", "important_links"
                ],
            },
        ),
    )
    facts_data = json.loads(facts_resp.text)

    # --- CALL 2 (Part A): Category-Balanced Overview, Eligibility & Selection Guide ---
    part_a_prompt = f"""
    You are a senior Indian Sarkari Naukri & Education SEO writer for 'AlertWala'.
    Write Part 1 of a **{word_spec['total']} SEO guide** in easy, natural **Hinglish** (Hindi written in English script).

    Title: {facts_data['title']}
    Category: {true_cat.upper()}
    TARGET WORD COUNT FOR THIS PART: {word_spec['part_a_total']} (Strict — stay within this range, no unnecessary fluff!)
    Scraped Information:
    {raw_content[:20000]}

    ANTI-HALLUCINATION & SEO LENGTH RULES:
    1. NEVER invent or guess dates, fees, salary figures, cut-off marks, or vacancy numbers that are NOT in the Scraped Information. Whenever a specific figure is not provided in the source, clearly advise candidates to verify it from the official notification PDF.
    2. 'detailed_intro_html': Write 2 to 3 crisp `<p>` paragraphs ({word_spec['intro_words']} total) naturally weaving long-tail SEO keywords. Explain the recruiting body, what this update covers, verified post/exam highlights, and why candidates must check the official schedule carefully.
    3. 'eligibility_and_selection_html': Write a clear {word_spec['eligibility_words']} HTML breakdown using `<h3 class="font-bold text-slate-900 text-base mt-4">`, `<p>`, and `<ul class="list-disc list-inside space-y-1.5">` tags covering:
       - Verified Educational Qualification & Eligibility requirements from the source (plus clear reminder to check equivalency/percentage rules in the official PDF)
       - Verified Age Limit & standard government category relaxation verification note
       - Verified Pay Scale / Stipend / Cut-Off / Exam Shift details (only if present in source; otherwise explain how candidates can check official pay/cut-off/shift details on the portal)
       - Clear explanation of selection stages (Written CBT/OMR, Skill/Trade/Physical Test, Document Verification, Medical Fitness) relevant to this post.
    """

    part_a_resp = call_gemini_with_retry(
        client,
        part_a_prompt,
        types.GenerateContentConfig(
            max_output_tokens=8192,
            temperature=0.45,
            response_mime_type="application/json",
            response_schema={
                "type": "OBJECT",
                "properties": {
                    "detailed_intro_html": {"type": "STRING"},
                    "eligibility_and_selection_html": {"type": "STRING"},
                },
                "required": ["detailed_intro_html", "eligibility_and_selection_html"],
            },
        ),
    )
    part_a_data = json.loads(part_a_resp.text)

    # --- CALL 3 (Part B): Category-Balanced Practical Guidance, Step-by-Step Guide & Verified FAQs ---
    part_b_prompt = f"""
    You are a senior Indian Sarkari Naukri & Education SEO writer for 'AlertWala'.
    Write Part 2 of the **{word_spec['total']} SEO guide** in easy, natural **Hinglish** (Hindi written in English script).

    Title: {facts_data['title']}
    Category: {true_cat.upper()}
    TARGET WORD COUNT FOR THIS PART: {word_spec['part_b_total']} (Strict — stay within this range, keep every line helpful and concise!)
    Scraped Information:
    {raw_content[:20000]}

    ANTI-HALLUCINATION & SEO LENGTH RULES:
    1. DO NOT invent fake syllabus topics, fake exam dates, or guessed numbers. Keep explanations practical and focused on the official process.
    2. 'preparation_and_docs_html': Write a {word_spec['prep_docs_words']} HTML section using `<h3 class="font-bold text-slate-900 text-base mt-4">`, `<p>`, and `<ul class="list-disc list-inside space-y-1.5">` tags covering:
       - Verified Exam Pattern / Syllabus details from the source (and practical study/revision strategy)
       - Complete Document Readiness Checklist (Recent Passport Photo, Scanned Signature, Valid Govt Photo ID like Aadhaar/PAN/Voter ID, 10th/12th/Graduation Certificates, Caste/EWS/Domicile Certificates)
       - Official Verification & Portal Safety Guidelines (checking official website domain, avoiding last-day server rush, keeping application printout/PDF safe).
    3. 'step_by_step_html': Write a {word_spec['steps_words']} HTML section with:
       - 6 to 8 numbered steps (`<ol class="list-decimal list-inside space-y-2">`) explaining the complete online process (Apply Online / Download Admit Card / Check Result / Raise Objection).
       - Brief "Common Mistakes to Avoid" checklist so students don't face form rejection or exam-center entry issues.
    4. 'faqs': Write **{word_spec['faq_count']} concise, Google People-Also-Ask style FAQs** (each answer 2-3 clear sentences). Base every factual answer strictly on the scraped text, and direct users to the official notification/website for any unmentioned details.
    """

    part_b_resp = call_gemini_with_retry(
        client,
        part_b_prompt,
        types.GenerateContentConfig(
            max_output_tokens=8192,
            temperature=0.45,
            response_mime_type="application/json",
            response_schema={
                "type": "OBJECT",
                "properties": {
                    "preparation_and_docs_html": {"type": "STRING"},
                    "step_by_step_html": {"type": "STRING"},
                    "faqs": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {"question": {"type": "STRING"}, "answer": {"type": "STRING"}},
                            "required": ["question", "answer"],
                        },
                    },
                },
                "required": ["preparation_and_docs_html", "step_by_step_html", "faqs"],
            },
        ),
    )
    part_b_data = json.loads(part_b_resp.text)

    final_html = build_exact_alertwala_html(facts_data, part_a_data, part_b_data, true_cat)

    return {
        "title": facts_data["title"],
        "short_card_title": facts_data["short_card_title"],
        "slug": facts_data["slug"],
        "category": true_cat,
        "meta_description": facts_data["meta_description"],
        "meta_keywords": facts_data["meta_keywords"],
        "main_html": final_html,
    }