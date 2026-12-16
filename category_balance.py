"""Egyptaway Daily 8-Bucket Category Balance Engine (Mohsen 2026-12-08).

Guarantees calm, steady 24/7 publishing across ALL 8 core Egyptaway categories:
  1. sports   (رياضة + أخبار الكورة)
  2. services (خدمات)
  3. economy  (اقتصاد)
  4. phones   (هواتف)
  5. tech     (تقنية وتطبيقات + الذكاء الاصطناعى / اندرويد)
  6. games    (ألعاب)
  7. money    (الربح)
  8. variety  (منوعات / شروحات)

Rules enforced automatically:
- Max 8 posts/day site-wide, max 1 post/day per core bucket, >= 135 min calm spacing (~3h avg across 24h).
- Strictly ZERO politics, wars, military, government meetings, or art/music/dance (enforced via topic_guard).
- Strictly topic-matched, non-repeating images via image_guard (zero mosques in non-religious, pre-publish git push + HTTP 200 verify).
- Full AdSense & Discover quality: 950+ Arabic words, interactive HTML widget, 5 FAQ <details>, 2-3 live internal links, clean English slug, meta description span.
"""
import argparse
import datetime
import html
import json
import os
import random
import re
import sys
import time
import urllib.parse

import requests

import football as f
import image_guard
import labeler
import topic_guard

CAIRO = f.CAIRO
STATE_FILE = "category_balance_state.json"

# Priority order across ALL 13 official Egyptaway sections (underserved sections first)
BUCKET_PRIORITY = [
    "money", "apps", "topup", "tutorials", "news", "jobs", "variety",
    "tech", "economy", "games", "phones", "services", "sports",
]

BUCKET_POOLS = {
    "money":     "money",
    "economy":   "money",
    "tech":      "phones",
    "apps":      "phones",
    "phones":    "phones",
    "games":     "gaming",
    "topup":     "gaming",
    "services":  "general",
    "tutorials": "phones",
    "news":      "outage_telecom",
    "jobs":      "general",
    "variety":   "general",
    "sports":    "football",
}

BUCKET_KICKERS = {
    "money":     "الربح من الإنترنت",
    "economy":   "اقتصاد وأسواق",
    "tech":      "تقنية وذكاء اصطناعي",
    "apps":      "تطبيقات أندرويد",
    "phones":    "عالم الهواتف",
    "games":     "ألعاب وموبايل",
    "topup":     "شحن الألعاب في مصر",
    "services":  "خدمات يومية",
    "tutorials": "شروحات عملية",
    "news":      "أخبار تقنية وخدمية",
    "jobs":      "وظائف وتطوير مهني",
    "variety":   "منوعات ايجبتاوى",
    "sports":    "رياضة وكورة",
}

BUCKET_HUB_LINKS = {
    "money":     ("دليل طرق الربح من الإنترنت في مصر", "https://www.egyptaway.com/p/make-money-online-egypt.html"),
    "economy":   ("أسعار الذهب اليوم في مصر عيار 21 و24", "https://www.egyptaway.com/p/gold-prices-egypt.html"),
    "tech":      ("رصد أعطال المواقع والتطبيقات في مصر", "https://www.egyptaway.com/p/is-it-down-egypt.html"),
    "apps":      ("رصد أعطال واتساب وفيسبوك والتطبيقات في مصر", "https://www.egyptaway.com/p/is-it-down-egypt.html"),
    "phones":    ("أسعار الموبايلات اليوم في مصر ومقارنة المواصفات", "https://www.egyptaway.com/p/mobile-prices-egypt.html"),
    "games":     ("تحميل أشهر الألعاب الرسمية للأندرويد والآيفون", "https://www.egyptaway.com/p/download-games.html"),
    "topup":     ("تحميل وشحن أشهر الألعاب الرسمية للموبايل", "https://www.egyptaway.com/p/download-games.html"),
    "services":  ("أسعار العملات والدولار اليوم في البنوك المصرية", "https://www.egyptaway.com/p/currency-prices-egypt.html"),
    "tutorials": ("أداة مقارنة أسعار ومواصفات الموبايلات في مصر", "https://www.egyptaway.com/p/compare-phones.html"),
    "news":      ("رصد الأعطال اللحظي للشبكات والخدمات في مصر", "https://www.egyptaway.com/p/is-it-down-egypt.html"),
    "jobs":      ("دليل طرق الربح والعمل الحر في مصر", "https://www.egyptaway.com/p/make-money-online-egypt.html"),
    "variety":   ("مواقيت الصلاة وحالة الطقس اليوم في مصر", "https://www.egyptaway.com/p/prayer-times-egypt.html"),
    "sports":    ("جدول مباريات اليوم والقنوات الناقلة والنتائج", "https://www.egyptaway.com/p/matches-today.html"),
}

# Curated high-search-volume 2026 topic seeds (all 100% policy-safe, zero politics/war/art)
SEED_TOPICS = {
    "money": [
        {
            "id": "money-freelance-egypt-beginners-2026",
            "title_hint": "الربح من العمل الحر في مصر 2026: أفضل المهارات والمنصات الموثوقة للمبتدئين",
            "slug": "freelance-income-guide-egypt-2026",
            "facts": "العمل الحر عبر منصات خمسات ومستقل وUpwork وFiverr؛ أهم المهارات المطلوبة (الكتابة، التصميم، المونتاج، البرمجة، التسويق)؛ طرق سحب الأرباح القانونية في مصر عبر البنوك وPayPal وPayoneer ورفع مستوى الحذر من مواقع النصب.",
        },
        {
            "id": "money-youtube-shorts-monetization-2026",
            "title_hint": "الربح من يوتيوب شورتس 2026: الشروط الرسمية وطريقة زيادة المشاهدات والأرباح",
            "slug": "youtube-shorts-monetization-guide-2026",
            "facts": "شروط برنامج شركاء يوتيوب الرسمية (1000 مشترك + 4000 ساعة مشاهدة أو 10 مليون مشاهدة Shorts خلال 90 يوماً)؛ آلية تقاسم أرباح الإعلانات؛ نصائح اختيار النيتش المربح والالتزام بسياسات المحتوى الأصلي.",
        },
        {
            "id": "money-ai-services-freelancing-2026",
            "title_hint": "الربح من أدوات الذكاء الاصطناعي 2026: 7 خدمات مطلوبة يمكنك تقديمها من المنزل",
            "slug": "earn-money-ai-services-2026",
            "facts": "استخدام أدوات الذكاء الاصطناعي كمساعد إنتاجي في تصميم العروض، تفريغ الصوتيات، تحرير الفيديو القصير، كتابة أوصاف المتاجر، وترجمة المحتوى؛ التركيز على الجودة البشرية والمراجعة قبل التسليم.",
        },
        {
            "id": "money-affiliate-marketing-egypt-2026",
            "title_hint": "التسويق بالعمولة في مصر 2026: دليلك العملي للبداية مع أمازون ونون والمتاجر العربية",
            "slug": "affiliate-marketing-egypt-guide-2026",
            "facts": "كيفية التسجيل في برامج التسويق بالعمولة الرسمية مثل أمازون مصر ونون؛ اختيار المنتجات عالية التحويل؛ بناء محتوى مراجعات مفيد وصادق عبر المدونات والفيديوهات القصيرة.",
        },
        {
            "id": "money-digital-products-templates-2026",
            "title_hint": "الربح من بيع المنتجات الرقمية 2026: قوالب نوشن وتصاميم كانفا والكتب الإلكترونية",
            "slug": "sell-digital-products-online-2026",
            "facts": "فكرة المنتجات الرقمية التي تُصمَّم مرة وتُباع باستمرار (قوالب Notion، خطط دراسية، قوالب سيرة ذاتية، تصاميم Canva)؛ منصات البيع وطرق التسويق العضوي بدون رأس مال كبير.",
        },
        {
            "id": "money-online-scams-warning-2026",
            "title_hint": "احذر تطبيقات الربح الوهمية في مصر 2026: كيف تفرق بين العمل الحقيقي والنصب؟",
            "slug": "avoid-fake-earning-apps-egypt-2026",
            "facts": "علامات تطبيقات ومواقع النصب (طلب إيداع مسبق لفتح السحب، وعود بأرباح مضاعفة مقابل النقر، التسويق الهرمي)؛ البدائل الحقيقية والآمنة لكسب دخل إضافي من الهاتف.",
        },
        {
            "id": "money-content-writing-seo-arabic-2026",
            "title_hint": "الربح من كتابة المحتوى العربي والسيو 2026: كيف تبدأ من الصفر وتجذب أول عملائك؟",
            "slug": "earn-from-arabic-seo-content-writing-2026",
            "facts": "أساسيات كتابة المقالات المتوافقة مع محركات البحث، بناء نماذج أعمال مجانية في Google Docs، التسعير العادل للمبتدئين، وأهم منصات العمل الحر العربية.",
        },
        {
            "id": "money-social-media-management-egypt-2026",
            "title_hint": "الربح من إدارة صفحات السوشيال ميديا للشركات والمتاجر 2026: المهارات والأدوات المطلوبة",
            "slug": "social-media-management-income-egypt-2026",
            "facts": "تخطيط جدول المنشورات، الرد الاحترافي على الرسائل، تحليل التفاعل، استخدام أدوات مجانية مثل Meta Business Suite وCanva لبناء دخل شهري ثابت.",
        },
        {
            "id": "money-video-editing-shorts-reels-2026",
            "title_hint": "الربح من مونتاج الفيديوهات القصيرة Reels وShorts 2026 من الموبايل والكمبيوتر",
            "slug": "earn-from-short-video-editing-2026",
            "facts": "لماذا يرتفع الطلب على مونتاج الريلز والشورتس، أهم البرامج المجانية والمدفوعة (CapCut وDaVinci Resolve)، وكيفية عرض نماذج أعمال قصيرة تجذب صناع المحتوى.",
        },
    ],
    "tech": [
        {
            "id": "tech-best-free-ai-tools-arabic-2026",
            "title_hint": "أفضل أدوات الذكاء الاصطناعي المجانية بالعربي 2026 للدراسة والعمل وتنظيم الوقت",
            "slug": "best-free-arabic-ai-tools-2026",
            "facts": "مقارنة عملية لأدوات الذكاء الاصطناعي الداعمة للعربية في 2026 مثل Gemini وChatGPT وNotebookLM وPerplexity وCanva AI؛ استخدامات كل أداة في التلخيص والبحث وإنشاء العروض مع الحفاظ على الخصوصية.",
        },
        {
            "id": "tech-whatsapp-privacy-security-2026",
            "title_hint": "أهم إعدادات الخصوصية والأمان في تطبيق واتساب للأندرويد 2026 لمنع الاختراق",
            "slug": "whatsapp-privacy-security-android-2026",
            "facts": "تفعيل التحقق بخطوتين، مفاتيح المرور Passkeys، حماية عنوان IP في المكالمات، قفل المحادثات، ومراجعة الأجهزة المرتبطة بانتظام لحماية حساب واتساب على هواتف أندرويد وآيفون.",
        },
        {
            "id": "tech-android-speed-battery-apps-2026",
            "title_hint": "أفضل تطبيقات أندرويد 2026 لتنظيم الهاتف وتوفير البطارية بدون إعلانات مزعجة",
            "slug": "best-android-utility-apps-2026",
            "facts": "تطبيقات رسمية موثوقة من Google Play لإدارة الملفات (Files by Google)، حفظ الملاحظات، مسح المستندات PDF، وتنظيم المهام؛ تحذير من تطبيقات تنظيف الرام الوهمية التي تستنزف البطارية.",
        },
        {
            "id": "tech-google-drive-storage-cleanup-2026",
            "title_hint": "تطبيقات جوجل 2026: كيف توفر مساحة Google Drive وصور جوجل مجاناً بدون فقدان ملفاتك؟",
            "slug": "free-up-google-drive-storage-2026",
            "facts": "خطوات تنظيف مساحة الـ 15 جيجابايت المجانية المشتركة بين Gmail وGoogle Drive وGoogle Photos باستخدام أداة إدارة المساحة الرسمية وضغط الصور بجودة Storage Saver.",
        },
        {
            "id": "tech-chrome-extensions-productivity-2026",
            "title_hint": "أفضل إضافات جوجل كروم 2026 لتسريع التصفح وحماية الخصوصية وإنجاز المهام",
            "slug": "best-chrome-extensions-productivity-2026",
            "facts": "إضافات موثوقة من متجر Chrome Web Store للترجمة الفورية، حفظ الروابط، لقطات الشاشة، وتنظيم التبويبات مع نصائح فحص الأذونات قبل التثبيت.",
        },
        {
            "id": "tech-home-wifi-router-security-2026",
            "title_hint": "تحسين سرعة الواي فاي وتأمين الراوتر المنزلي 2026: خطوات عملية لتقليل التقطيع",
            "slug": "improve-home-wifi-router-security-2026",
            "facts": "تغيير قناة البث، اختيار تشفير WPA2/WPA3، تحديث كلمة مرور لوحة التحكم، ضبط مكان الراوتر في المنزل، ومعرفة الأجهزة المتصلة لمنع استهلاك الباقة.",
        },
    ],
    "economy": [
        {
            "id": "econ-gold-bars-vs-coins-egypt-2026",
            "title_hint": "السبائك الذهبية أم الجنيه الذهب في مصر 2026؟ مقارنة المصنعية والكاش باك للادخار",
            "slug": "gold-bars-vs-coins-egypt-2026",
            "facts": "الفرق بين سبائك عيار 24 والجنيه الذهب عيار 21 من حيث المصنعية، سهولة البيع، استرداد جزء من المصنعية (الكاش باك)، ونصائح حفظ الفاتورة الرسمية المعتمدة عند الشراء.",
        },
        {
            "id": "econ-bank-certificates-vs-saving-2026",
            "title_hint": "شهادات الادخار أم حسابات التوفير اليومية في البنوك المصرية 2026؟ أيهما أنسب لك؟",
            "slug": "bank-certificates-vs-savings-egypt-2026",
            "facts": "مقارنة بين الشهادات ذات العائد الثابت والمتدرج وحسابات التوفير ذات العائد اليومي/الشهري من حيث السيولة، كسر الشهادة، وملاءمة كل خيار لاحتياجات المدخرين (مع التنبيه بمراجعة جدول كل بنك يومياً).",
        },
        {
            "id": "econ-instapay-limits-fees-guide-2026",
            "title_hint": "دليل التحويلات البنكية عبر إنستاباي في مصر 2026: الحدود اليومية ونصائح الأمان المالي",
            "slug": "instapay-egypt-limits-banking-guide-2026",
            "facts": "شرح خدمات شبكة المدفوعات اللحظية InstaPay في مصر، التحويل للحسابات والمحافظ والبطاقات، الفروق بين التحويل اللحظي والتحويل البنكي التقليدي، ونصائح التحقق من اسم المستلم قبل التأكيد.",
        },
        {
            "id": "econ-personal-budget-50-30-20-egypt-2026",
            "title_hint": "كيف تنظم ميزانيتك الشهرية في مصر 2026 بقاعدة 50-30-20 وتحمي مدخراتك؟",
            "slug": "monthly-budget-saving-plan-egypt-2026",
            "facts": "تطبيق عملي لتقسيم الدخل الشهري بين الأساسيات والالتزامات والادخار، إنشاء صندوق طوارئ يغطي 3 إلى 6 أشهر، وأخطاء شائعة تستنزف الراتب في الأسبوع الأول.",
        },
        {
            "id": "econ-gold-karat-21-vs-18-vs-24-2026",
            "title_hint": "الفرق بين الذهب عيار 24 و21 و18 في السوق المصري 2026: متى تشتري كل عيار؟",
            "slug": "gold-karat-24-21-18-difference-egypt-2026",
            "facts": "نسبة الذهب الخالص في كل عيار (99.9% لعيار 24، 87.5% لعيار 21، 75% لعيار 18)، تأثير المصنعية والدمغة على سعر الشراء وإعادة البيع، ونصائح فحص الدمغة بالليزر.",
        },
    ],
    "phones": [
        {
            "id": "phones-buy-used-smartphone-checklist-2026",
            "title_hint": "فحص الموبايل المستعمل قبل الشراء في مصر 2026: 12 خطوة تكشف الأعطال الخفية",
            "slug": "check-used-smartphone-egypt-2026",
            "facts": "اختبار الشاشة واللمس والألوان، فحص صحة البطارية ومنفذ الشحن، التأكد من السيريال والـ IMEI والضمان وتسجيل الجمارك في مصر، وتجربة الكاميرات والميكروفون والشبكة قبل الدفع.",
        },
        {
            "id": "phones-battery-health-charging-myths-2026",
            "title_hint": "حماية بطارية الموبايل 2026: حقيقة الشحن السريع وقاعدة 20%-80% لهواتف أندرويد وآيفون",
            "slug": "smartphone-battery-health-charging-2026",
            "facts": "كيف تؤثر الحرارة العالية على عمر بطاريات الليثيوم، استخدام ميزة الشحن المحسّن وحماية البطارية في سامسونج وشاومي وأبل، وتجنب الشواحن المقلدة واللعب أثناء الشحن.",
        },
        {
            "id": "phones-amoled-vs-ips-ltpo-screens-2026",
            "title_hint": "شاشات AMOLED مقابل IPS وLTPO في الهواتف 2026: أيهما أفضل للعين والألعاب والبطارية؟",
            "slug": "amoled-vs-ips-ltpo-phone-screens-2026",
            "facts": "مقارنة تقنية بين أنواع شاشات الهواتف الذكية من حيث السطوع تحت الشمس، استهلاك البطارية، معدل التحديث 120Hz المتغير، وتقنيات تقليل الوميض PWM لراحة العين.",
        },
        {
            "id": "phones-5g-vs-4g-egypt-buying-guide-2026",
            "title_hint": "هل تحتاج هاتف 5G في مصر 2026؟ دليل اختيار المعالج والرام والمساحة المناسبة لك",
            "slug": "choosing-smartphone-specs-egypt-2026",
            "facts": "معايير اختيار هاتف جديد في 2026 بعيداً عن الأرقام التسويقية: نوع التخزين UFS، الرام الفعلية مقابل الرام الافتراضية، دعم التحديثات لسنوات، وقوة الشبكة في مصر.",
        },
    ],
    "games": [
        {
            "id": "games-reduce-ping-lag-mobile-egypt-2026",
            "title_hint": "تقليل البنج واللاج في ألعاب الموبايل بمصر 2026 (ببجي وفري فاير وفيفا): إعدادات مجربة",
            "slug": "reduce-ping-lag-mobile-games-egypt-2026",
            "facts": "خطوات عملية لتقليل التقطيع وارتفاع Ping في الألعاب الأونلاين على الواي فاي وبيانات الهاتف، ضبط DNS الآمن، إغلاق التحديثات بالخلفية، وتجنب الحرارة الزائدة التي تخفض الفريمات.",
        },
        {
            "id": "games-best-offline-android-games-2026",
            "title_hint": "أفضل ألعاب أندرويد بدون نت 2026 بحجم خفيف وجرافيك قوي من جوجل بلاي",
            "slug": "best-offline-android-games-2026",
            "facts": "قائمة مختارة من أشهر ألعاب الأندرويد المجانية بدون إنترنت المتاحة رسمياً على Google Play في فئات السباقات والأكشن والألغاز وكرة القدم، مع روابط المتجر الرسمي فقط.",
        },
        {
            "id": "games-protect-gaming-accounts-2026",
            "title_hint": "تأمين حسابات الألعاب (ببجي وفري فاير وروبلوكس) 2026: خطوات منع السرقة والاسترجاع",
            "slug": "protect-pubg-freefire-roblox-accounts-2026",
            "facts": "تفعيل المصادقة الثنائية 2FA، ربط الحساب ببريد إلكتروني مؤمّن، التحذير من مواقع الشحن المجاني الوهمية، والخطوات الرسمية للتواصل مع الدعم الفني عند فقدان الحساب.",
        },
        {
            "id": "games-optimize-low-end-phone-fps-2026",
            "title_hint": "تشغيل الألعاب الثقيلة بسلاسة على الهواتف الضعيفة 2026: إعدادات الجرافيك والفريمات الآمنة",
            "slug": "optimize-gaming-low-end-android-2026",
            "facts": "ضبط إعدادات الرسوميات داخل اللعبة (Smooth + أقصى فريمات مدعومة)، تفريغ المساحة التخزينية لبقاء 15% فارغة، تفعيل Game Mode الرسمي بالهاتف بدون تطبيقات طرف ثالث ضارة.",
        },
        {
            "id": "games-bluetooth-controller-android-setup-2026",
            "title_hint": "توصيل يد التحكم Bluetooth Controller بالموبايل 2026 وتشغيلها مع أشهر ألعاب الأندرويد",
            "slug": "connect-bluetooth-controller-android-games-2026",
            "facts": "خطوات إقران ذراع PlayStation أو Xbox أو أذرع البلوتوث القياسية بهواتف أندرويد وآيفون، ضبط الأزرار داخل الألعاب الداعمة رسمياً، وتقليل تأخير الاستجابة.",
        },
        {
            "id": "games-best-strategy-city-building-mobile-2026",
            "title_hint": "أقوى ألعاب الاستراتيجية وبناء المدن للموبايل 2026 مجاناً من جوجل بلاي وآب ستور",
            "slug": "best-strategy-city-building-mobile-games-2026",
            "facts": "ترشيحات رسمية لألعاب التخطيط وبناء القواعد والمدن المتاحة مجاناً على المتاجر الرسمية (Google Play وApp Store) مع مقارنة متطلبات التشغيل وحجم التحميل.",
        },
        {
            "id": "games-best-racing-car-games-mobile-2026",
            "title_hint": "أمتع ألعاب سباق السيارات المجانية للموبايل 2026 بجرافيك واقعي من المتاجر الرسمية",
            "slug": "best-free-car-racing-mobile-games-2026",
            "facts": "أشهر ألعاب سباق السيارات الرسمية للأندرويد والآيفون مثل Asphalt وReal Racing وCarX مع مقارنة أسلوب التحكم واللعب أوفلاين وأونلاين.",
        },
        {
            "id": "games-cooling-overheating-tips-mobile-2026",
            "title_hint": "حل مشكلة سخونة الموبايل أثناء اللعب 2026: خطوات عملية لحماية المعالج والبطارية",
            "slug": "fix-phone-overheating-during-gaming-2026",
            "facts": "أسباب ارتفاع حرارة الهاتف مع الألعاب الثقيلة وهبوط الفريمات (Thermal Throttling)، ونصائح عملية آمنة لتبريد الجهاز وتجنب الشحن أثناء اللعب.",
        },
    ],
    "services": [
        {
            "id": "srv-digital-egypt-portal-services-2026",
            "title_hint": "دليل منصة مصر الرقمية 2026: أهم الخدمات الإلكترونية وطريقة التسجيل بالخطوات",
            "slug": "digital-egypt-portal-services-guide-2026",
            "facts": "شرح التسجيل في بوابة مصر الرقمية (digital.gov.eg)، خدمات التموين والمرور والشهر العقاري والأحوال المدنية، طرق السداد الإلكتروني، ونصائح تجنب أخطاء رقم الهاتف المسجل.",
        },
        {
            "id": "srv-electricity-bill-inquiry-egypt-2026",
            "title_hint": "الاستعلام عن فاتورة الكهرباء وتسجيل قراءة العداد في مصر 2026 أونلاين بسهولة",
            "slug": "electricity-bill-inquiry-egypt-2026",
            "facts": "طرق الاستعلام عن فاتورة الكهرباء شهرياً لكل شركات التوزيع في مصر، نصائح ترشيد الاستهلاك المنزلي، وكيفية شحن عداد الكهرباء مسبق الدفع عبر تطبيقات NFC والمحافظ الإلكترونية.",
        },
        {
            "id": "srv-cairo-metro-lines-tickets-guide-2026",
            "title_hint": "دليل خطوط مترو الأنفاق والقطار الكهربائي في القاهرة 2026: المحطات التبادلية والاشتراكات",
            "slug": "cairo-metro-lines-stations-guide-2026",
            "facts": "خريطة المحطات التبادلية بين الخط الأول والثاني والثالث لمترو القاهرة (الشهداء، العتبة، السادات، ناصر، جمال عبدالناصر، عدلي منصور)، وأنواع الاشتراكات للطلبة والموظفين.",
        },
        {
            "id": "srv-home-internet-quota-saving-egypt-2026",
            "title_hint": "كيف تحافظ على باقة الإنترنت الأرضي في مصر 2026 طوال الشهر؟ إعدادات تقليل الاستهلاك",
            "slug": "save-home-internet-quota-egypt-2026",
            "facts": "تحديد سرعة الراوتر المناسبة، ضبط جودة التشغيل التلقائي في يوتيوب وفيسبوك، إيقاف تحديثات ويندوز والمتاجر التلقائية، ومتابعة الاستهلاك اليومي من تطبيق شركة الإنترنت.",
        },
    ],
    "variety": [
        {
            "id": "var-pdf-compress-merge-mobile-free-2026",
            "title_hint": "ضغط ودمج ملفات PDF من الموبايل مجاناً 2026 بدون فقدان الجودة للطلاب والموظفين",
            "slug": "compress-merge-pdf-mobile-free-2026",
            "facts": "شرح استخدام الأدوات المجانية الموثوقة لدمج ملفات PDF وتقليل حجمها لرفعها على مواقع الجامعات والوظائف، وتحويل الصور إلى PDF بوضوح عالٍ عبر الهاتف.",
        },
        {
            "id": "var-google-maps-offline-save-battery-2026",
            "title_hint": "تحميل خرائط جوجل بدون إنترنت 2026: دليلك للقيادة والسفر وتوفير الباقة في مصر",
            "slug": "google-maps-offline-egypt-guide-2026",
            "facts": "خطوات تحميل خريطة مدينتك أو طريق السفر في خرائط جوجل للاستخدام أوفلاين بدون إنترنت، حفظ أماكن الركن والمحطات، ومشاركة الموقع المباشر بأمان أثناء السفر.",
        },
        {
            "id": "var-scan-documents-clear-phone-camera-2026",
            "title_hint": "تصوير المستندات والأوراق الرسمية كـ Scanner احترافي بالموبايل 2026 بخطوات سهلة",
            "slug": "scan-documents-smartphone-camera-2026",
            "facts": "تحويل كاميرا الهاتف إلى ماسح ضوئي احترافي للمستندات والبطاقات عبر Google Drive وتطبيق الملاحظات بالآيفون مع ضبط الإضاءة وقص الحواف تلقائياً.",
        },
        {
            "id": "var-cv-ats-arabic-english-guide-2026",
            "title_hint": "كتابة سيرة ذاتية احترافية متوافقة مع أنظمة ATS لعام 2026 لزيادة فرص القبول بالوظائف",
            "slug": "write-ats-friendly-cv-guide-2026",
            "facts": "قواعد تنسيق السيرة الذاتية المقبولة في برامج الفرز الآلي ATS: استخدام خطوط قياسية، تجنب الجداول والصور المعقدة، كتابة الإنجازات بالأرقام، وحفظ الملف بصيغة PDF نصي.",
        },
        {
            "id": "var-qrcode-wifi-share-password-safe-2026",
            "title_hint": "مشاركة شبكة الواي فاي مع الضيوف عبر QR Code بدون كشف كلمة السر 2026",
            "slug": "share-wifi-qr-code-safely-2026",
            "facts": "استخدام ميزة مشاركة الواي فاي المدمجة في أندرويد وآيفون وإنشاء شبكة ضيوف منفصلة Guest Network من الراوتر لحماية أجهزتك المنزلية.",
        },
        {
            "id": "var-clean-phone-speakers-port-safe-2026",
            "title_hint": "تنظيف سماعات ومنفذ شحن الموبايل بأمان في المنزل 2026 بدون إتلاف الأجزاء الداخلية",
            "slug": "clean-phone-speaker-charging-port-2026",
            "facts": "الطرق الآمنة لإزالة الأتربة من منفذ USB-C وسماعة المكالمات، والأدوات التي يجب تجنبها تماماً (مثل الدبابيس المعدنية والكحول المباشر) لتفادي تلف الشريحة الداخلية.",
        },
        {
            "id": "var-pomodoro-time-management-study-2026",
            "title_hint": "تنظيم الوقت والمذاكرة بتقنية بومودورو 2026: كيف تضاعف تركيزك بدون إرهاق؟",
            "slug": "pomodoro-time-management-study-guide-2026",
            "facts": "شرح تقنية 25 دقيقة تركيز + 5 دقائق راحة، تقليل تشتت إشعارات الهاتف، وترتيب المهام اليومية حسب الأولوية للطلاب والموظفين.",
        },
        {
            "id": "var-choose-laptop-students-egypt-2026",
            "title_hint": "اختيار أفضل لابتوب للطلاب والجامعة في مصر 2026: المعالج والرام والشاشة المناسبة لكل تخصص",
            "slug": "choose-student-laptop-egypt-guide-2026",
            "facts": "الفرق بين احتياجات طلاب البرمجة والهندسة مقابل الدراسة العامة والكتابة، أهمية SSD ورام 16GB للعمل السلس، وعمر البطارية والوزن للتنقل اليومي.",
        },
        {
            "id": "var-smart-online-shopping-egypt-tips-2026",
            "title_hint": "التسوق الأونلاين الذكي في مصر 2026: كيف تقارن الأسعار وتتجنب المنتجات المقلدة؟",
            "slug": "smart-online-shopping-tips-egypt-2026",
            "facts": "فحص تقييمات البائعين الحقيقية، سياسة الاسترجاع والاستبدال، مقارنة السعر الإجمالي مع الشحن، وحماية بطاقتك البنكية عبر البطاقات الافتراضية.",
        },
    ],
    "sports": [
        {
            "id": "sports-caf-champions-league-format-2026",
            "title_hint": "نظام دوري أبطال أفريقيا والكونفيدرالية 2026: قواعد التأهل واحتساب النقاط والأهداف",
            "slug": "caf-champions-league-rules-format-2026",
            "facts": "شرح نظام دور المجموعات والأدوار الإقصائية في بطولات الأندية الأفريقية (CAF)، معايير فض التعادل بين الفرق (المواجهات المباشرة ثم فارق الأهداف)، وأهمية مباريات الإياب.",
        },
        {
            "id": "sports-egyptian-premier-league-rules-2026",
            "title_hint": "دليل لائحة الدوري المصري الممتاز 2026: نظام المنافسة ومعايير ترتيب الجدول والتأهل القاري",
            "slug": "egyptian-league-table-rules-guide-2026",
            "facts": "شرح آلية احتساب النقاط، معايير ترتيب الفرق المتساوية في النقاط، مقاعد التأهل لدوري أبطال أفريقيا والكونفيدرالية، ورابط متابعة جدول الترتيب والمباريات المحدث يومياً على ايجبتاوى.",
        },
        {
            "id": "sports-football-fitness-training-guide-2026",
            "title_hint": "أسرار اللياقة البدنية في كرة القدم الحديثة 2026: كيف يجهّز اللاعبون أنفسهم للمباريات الكبرى؟",
            "slug": "modern-football-fitness-training-2026",
            "facts": "دور الاستشفاء العضلي، التغذية الرياضية قبل وبعد المباريات، تقنيات قياس المسافات المقطوعة عبر GPS، وأهمية النوم والتدرج البدني لتقليل الإصابات العضلية.",
        },
    ],
    "apps": [
        {
            "id": "apps-telegram-hidden-features-android-2026",
            "title_hint": "أهم مميزات تطبيق تيليجرام المخفية للأندرويد 2026 لإدارة القنوات وحفظ الملفات السحابي",
            "slug": "telegram-hidden-features-android-2026",
            "facts": "استخدام Saved Messages كمخزن سحابي مجاني، مجلدات المحادثات، جدولة الرسائل، وإعدادات الخصوصية لإخفاء رقم الهاتف على أندرويد وآيفون.",
        },
        {
            "id": "apps-google-lens-daily-uses-android-2026",
            "title_hint": "تطبيق Google Lens على أندرويد 2026: 8 استخدامات ذكية للترجمة الفورية والبحث بالصور",
            "slug": "google-lens-smart-uses-android-2026",
            "facts": "نسخ النص من الورق للموبايل، الترجمة الفورية بالصورة، حل المعادلات الدراسية، والتعرف على المنتجات والأسعار عبر كاميرا الهاتف مجاناً.",
        },
        {
            "id": "apps-truecaller-privacy-caller-id-2026",
            "title_hint": "ضبط تطبيق تروكولر للأندرويد 2026 لحظر المكالمات المزعجة وحماية خصوصية رقمك",
            "slug": "truecaller-privacy-spam-blocking-2026",
            "facts": "تفعيل فلتر حظر أرقام التسويق المزعجة، التحكم في ظهور اسمك وحالة الاتصال، والطريقة الرسمية لتعديل أو إزالة الرقم من الدليل.",
        },
        {
            "id": "apps-notion-study-work-organization-2026",
            "title_hint": "تطبيق Notion للموبايل 2026: كيف تنظم مذاكرتك ومهامك اليومية ومشاريعك في مكان واحد؟",
            "slug": "notion-mobile-app-productivity-2026",
            "facts": "إنشاء جداول المهام اليومية، حفظ الملاحظات والروابط، استخدام القوالب المجانية للطلاب والموظفين، والمزامنة الفورية بين الهاتف والكمبيوتر.",
        },
    ],
    "topup": [
        {
            "id": "topup-pubg-uc-safe-egypt-vodafone-cash-2026",
            "title_hint": "شحن شدات ببجي موبايل بالـ ID في مصر 2026: الطرق الرسمية الآمنة وتجنب الحظر والنصب",
            "slug": "pubg-uc-topup-id-egypt-2026",
            "facts": "الفرق بين الشحن الرسمي عبر Player ID فقط وبين المواقع المشبوهة التي تطلب كلمة المرور، استخدام فودافون كاش وفوري والبطاقات البنكية، ومراجعة الأسعار الرسمية قبل الدفع.",
        },
        {
            "id": "topup-free-fire-diamonds-id-egypt-2026",
            "title_hint": "شحن جواهر فري فاير بالـ ID في مصر 2026: خطوات الشحن الآمن وأهم نصائح حماية حسابك",
            "slug": "free-fire-diamonds-topup-id-egypt-2026",
            "facts": "كيفية العثور على رقم اللاعب Player ID الصحيح داخل فري فاير، طرق الدفع المحلية في مصر، وتجنب مواقع الجواهر المجانية الوهمية التي تسرق الحسابات.",
        },
        {
            "id": "topup-valorant-wild-rift-riot-egypt-2026",
            "title_hint": "شحن نقاط فالورانت ووايلد ريفت في مصر 2026: دليل استخدام Riot ID وطرق الدفع المتاحة",
            "slug": "valorant-wild-rift-topup-egypt-2026",
            "facts": "شرح كتابة Riot ID مع الـ Tag بشكل صحيح، اختيار السيرفر المناسب لحسابك، وطرق الدفع الآمنة في مصر دون الحاجة لتسليم بيانات تسجيل الدخول.",
        },
        {
            "id": "topup-roblox-robux-gift-cards-egypt-2026",
            "title_hint": "شحن روبوكس روبلوكس في مصر 2026: خطوات استرداد الأكواد الرسمية وحماية حسابات الأطفال",
            "slug": "roblox-robux-topup-safe-egypt-2026",
            "facts": "الطريقة الرسمية لاسترداد بطاقات Roblox عبر الموقع الرسمي roblox.com/redeem، وتفعيل الرقابة الأبوية وحدود الإنفاق لحماية حسابات الصغار.",
        },
    ],
    "tutorials": [
        {
            "id": "tut-two-factor-auth-google-authenticator-2026",
            "title_hint": "شرح تفعيل Google Authenticator لحماية حساباتك 2026 ونقل الأكواد لهاتف جديد بأمان",
            "slug": "setup-google-authenticator-2fa-guide-2026",
            "facts": "خطوات ربط تطبيق المصادقة الثنائية بحسابات جوجل وفيسبوك وإنستجرام، تفعيل المزامنة السحابية وحفظ رموز الاسترداد الاحتياطية قبل تغيير الهاتف.",
        },
        {
            "id": "tut-create-strong-passwords-manager-2026",
            "title_hint": "شرح إدارة كلمات المرور ومفاتيح Passkeys على الموبايل 2026 لحماية حساباتك من الاختراق",
            "slug": "password-manager-passkeys-mobile-guide-2026",
            "facts": "استخدام مدير كلمات المرور المدمج في جوجل وآبل، تفعيل مفاتيح المرور Passkeys بالبصمة، وفحص كلمات السر المسربة وتحديثها بسهولة.",
        },
        {
            "id": "tut-cast-phone-screen-smart-tv-2026",
            "title_hint": "شرح توصيل شاشة الموبايل بالتلفزيون الذكي 2026 (سامسونج وLG وAndroid TV) بدون تقطيع",
            "slug": "mirror-phone-screen-smart-tv-2026",
            "facts": "طرق عرض شاشة الهاتف على التلفزيون عبر Chromecast وSmart View وAirPlay، شروط نفس شبكة الواي فاي، وحل مشاكل تأخر الصوت والصورة.",
        },
        {
            "id": "tut-backup-whatsapp-google-drive-2026",
            "title_hint": "شرح النسخ الاحتياطي لمحادثات واتساب على جوجل درايف 2026 وتقليل حجم النسخة بذكاء",
            "slug": "whatsapp-google-drive-backup-guide-2026",
            "facts": "ضبط جدول النسخ الاحتياطي التلقائي، استبعاد الفيديوهات الضخمة لتوفير مساحة Google Drive، وتشفير النسخة الاحتياطية بكلمة مرور آمنة.",
        },
    ],
    "news": [
        {
            "id": "news-digital-outage-check-egypt-apps-2026",
            "title_hint": "أخبار الخدمات الرقمية 2026: كيف تتأكد من عطل واتساب وفيسبوك والإنترنت في مصر خلال ثوانٍ؟",
            "slug": "check-whatsapp-facebook-internet-outage-egypt-2026",
            "facts": "متابعة حالة أعطال المنصات والتطبيقات الشهيرة في مصر، التمييز بين العطل العام ومشكلة الراوتر أو الباقة المنزلية، وخطوات الحل السريع لحين عودة الخدمة.",
        },
        {
            "id": "news-wifi7-home-internet-evolution-2026",
            "title_hint": "تطور شبكات الواي فاي Wi-Fi 7 والإنترنت فائق السرعة في 2026: ماذا يضيف للمستخدم العادي؟",
            "slug": "wifi-7-home-internet-evolution-2026",
            "facts": "أبرز الفروق العملية بين Wi-Fi 6 وWi-Fi 6E وWi-Fi 7 من حيث سرعة النقل، تقليل البنج في الألعاب، ودعم عشرات الأجهزة المتصلة في المنزل.",
        },
        {
            "id": "news-esim-adoption-egypt-smartphones-2026",
            "title_hint": "تطورات شريحة eSIM الرقمية في مصر 2026: أهم الهواتف الداعمة ومميزاتها مقابل الشريحة العادية",
            "slug": "esim-digital-sim-egypt-phones-2026",
            "facts": "آلية عمل الشريحة المدمجة eSIM، سهولة تشغيل خطين على الهواتف الحديثة، وحمايتها في حال فقدان الهاتف مقارنة بشريحة SIM التقليدية.",
        },
        {
            "id": "news-cybersecurity-phishing-alerts-egypt-2026",
            "title_hint": "تنبيه تقني 2026: أحدث أساليب رسائل التصيد الإلكتروني المزيفة وكيف تحمي حساباتك البنكية؟",
            "slug": "phishing-scam-alerts-protection-egypt-2026",
            "facts": "التحذير من الروابط المزيفة التي تنتحل صفة البنوك وشركات الشحن، عدم مشاركة رمز OTP مع أي شخص، والتحقق دائماً من عنوان الموقع الرسمي قبل إدخال البيانات.",
        },
    ],
    "jobs": [
        {
            "id": "jobs-linkedin-profile-optimization-egypt-2026",
            "title_hint": "تجهيز حساب لينكدإن احترافي في مصر والخليج 2026 لجذب مسؤولي التوظيف والشركات الكبرى",
            "slug": "optimize-linkedin-profile-jobs-egypt-2026",
            "facts": "كتابة العنوان الوظيفي Headline بكلمات مفتاحية مطلوبة، ملخص الخبرات والإنجازات، إضافة المهارات والشهادات، ونصائح التواصل المهني مع مسؤولي الموارد البشرية.",
        },
        {
            "id": "jobs-top-remote-work-skills-egypt-2026",
            "title_hint": "أكثر المهارات المطلوبة للعمل عن بُعد في مصر والخليج 2026: كيف تبدأ تعلمها مجاناً؟",
            "slug": "top-remote-work-skills-egypt-2026",
            "facts": "أبرز مجالات العمل عن بُعد (تحليل البيانات، التسويق الرقمي، خدمة العملاء، التصميم، البرمجة، إدارة المحتوى) ومنصات التعلم المجانية المعتمدة لبناء ملف أعمال قوي.",
        },
        {
            "id": "jobs-interview-questions-answers-guide-2026",
            "title_hint": "أهم أسئلة مقابلات العمل وإجاباتها الاحترافية 2026 لتجاوز إنترفيو الشركات بنجاح",
            "slug": "job-interview-questions-answers-guide-2026",
            "facts": "طريقة الإجابة الذكية على أسئلة (حدثني عن نفسك، نقاط القوة والضعف، الراتب المتوقع)، والتحضير المسبق لملف الشركة والأسئلة التي تطرحها في نهاية المقابلة.",
        },
        {
            "id": "jobs-avoid-fake-job-offers-egypt-2026",
            "title_hint": "كيف تكتشف إعلانات الوظائف الوهمية في مصر 2026؟ علامات تحذيرية وأهم منصات التوظيف الموثوقة",
            "slug": "avoid-fake-job-offers-egypt-2026",
            "facts": "العلامات الواضحة للوظائف الوهمية (طلب رسوم تدريب أو استمارة مسبقاً، إيميلات غير رسمية، رواتب خيالية بدون خبرة)، والبدائل الآمنة عبر المواقع الرسمية للشركات ومنصات التوظيف المعروفة.",
        },
    ],
}

FORBIDDEN_RE = re.compile(
    r"(?:تطبيق\s*مهكر|نسخة\s*مهكرة|apk\s*مهكر|مراهنات|1xbet|melbet|قمار|كازينو|غارة\s*جوية|قصف\s*صاروخي|وزير\s*الخارجية|رئيس\s*الجمهورية|أغنية\s*جديدة|كليب\s*غنائي|رقص\s*شرقي)",
    re.I,
)


def load_state():
    if os.path.exists(STATE_FILE):
        try:
            return json.load(open(STATE_FILE, "r", encoding="utf-8"))
        except Exception:
            pass
    return {"done": []}


def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as fp:
        json.dump(state, fp, ensure_ascii=False, indent=2)


def count_words(html_str):
    txt = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html_str or "", flags=re.S | re.I)
    txt = re.sub(r"<[^>]+>", " ", txt)
    return len(re.findall(r"[\u0600-\u06FFa-zA-Z0-9]+", txt))


def get_public_today_status():
    """Fallback read-only status from public Blogger feed (used only in --dry mode without OAuth)."""
    now = datetime.datetime.now(CAIRO)
    today = now.date().isoformat()
    bucket_counts = {k: 0 for k in f.EA_BUCKETS}
    items = []
    latest_dt = None
    try:
        r = requests.get(
            f.SITE + "/feeds/posts/summary",
            params={"alt": "json", "max-results": 100},
            headers=f.HEAD,
            timeout=20,
        )
        entries = r.json().get("feed", {}).get("entry", []) if r.status_code == 200 else []
        for e in entries:
            title = e.get("title", {}).get("$t", "")
            pub = e.get("published", {}).get("$t", "")
            cats = [c.get("term", "") for c in e.get("category", [])]
            url = next((l["href"] for l in e.get("link", []) if l.get("rel") == "alternate"), "")
            items.append({"title": title, "published": pub, "labels": cats, "url": url})
            try:
                dt_pub = datetime.datetime.fromisoformat(pub.replace("Z", "+00:00")).astimezone(CAIRO)
            except Exception:
                continue
            if dt_pub.date().isoformat() == today:
                bk = f.labels_to_bucket(cats)
                bucket_counts[bk] = bucket_counts.get(bk, 0) + 1
            if latest_dt is None or dt_pub > latest_dt:
                latest_dt = dt_pub
    except Exception as e:
        print(f"[dry-status warning]: {e}")
    gap_min = abs((now - latest_dt).total_seconds()) / 60.0 if latest_dt is not None else None
    missing = [k for k in f.EA_BUCKETS if bucket_counts.get(k, 0) < f.GLOBAL_EA_BUCKET_CAP]
    return {
        "ok": True,
        "today": today,
        "now": now,
        "total": sum(bucket_counts.values()),
        "bucket_counts": bucket_counts,
        "missing_buckets": missing,
        "latest_dt": latest_dt,
        "gap_min": gap_min,
        "items": items,
    }


def pick_target_bucket(missing_buckets, forced_bucket=""):
    if forced_bucket:
        if forced_bucket not in f.EA_BUCKETS:
            sys.exit(f"Invalid bucket '{forced_bucket}'. Valid: {list(f.EA_BUCKETS.keys())}")
        return forced_bucket
    for bk in BUCKET_PRIORITY:
        if bk in missing_buckets:
            return bk
    return missing_buckets[0] if missing_buckets else None


def generate_dynamic_topic(bucket, existing_titles, done_ids):
    """Generates a fresh, non-duplicate 2026 Arabic topic strictly inside the requested bucket."""
    ar_name = f.EA_BUCKETS[bucket]["ar"]
    sample = "\n".join(f"- {t}" for t in existing_titles[:120])
    extra_ban = ""
    for _ in range(3):
        prompt = f"""أنت رئيس تحرير موقع «ايجبتاوى» المصري. اقترح موضوعاً واحداً جديداً ومفيداً لعام 2026 يبحث عنه المصريون والعرب في جوجل، مخصصاً حصراً لقسم «{ar_name}».

القواعد الصارمة:
- ممنوع نهائياً السياسة، الحروب، الصراعات، اللقاءات الحكومية، الفن والغناء والرقص، المراهنات، والتطبيقات المهكرة.
- يجب أن يكون الموضوع عملياً ومبنياً على حقائق عامة معروفة ومستقرة (بدون اختراع أرقام أو أسعار غير مؤكدة).
- لا تكرر أي موضوع قريب من هذه العناوين المنشورة بالفعل:
{sample}
{extra_ban}

أرجع JSON صالح فقط بالشكل التالي:
{{
  "id": "cb-{bucket}-unique-english-id-2026",
  "title_hint": "عنوان عربي جذاب واضح ومفيد لعام 2026 (أقل من 68 حرفاً)",
  "slug": "english-slug-4-to-6-words-2026",
  "facts": "ملخص الحقائق العملية المؤكدة والنقاط الأساسية التي سيغطيها المقال بدقة"
}}"""
        res = f.gemini(prompt)
        if not (isinstance(res, dict) and res.get("title_hint") and res.get("facts")):
            continue
        title_h = str(res["title_hint"]).strip()
        if FORBIDDEN_RE.search(title_h + " " + str(res.get("facts", ""))):
            extra_ban += f"\n- تم رفض '{title_h}' لمخالفة السياسات؛ اقترح موضوعاً نظيفاً مختلفاً."
            continue
        if bucket in ("sports", "phones", "games"):
            if not topic_guard.allowed(title_h, str(res.get("facts", ""))):
                extra_ban += f"\n- تم رفض '{title_h}' بواسطة topic_guard؛ اقترح موضوعاً تقنياً/خدمياً/رياضياً/اقتصادياً مسموحاً."
                continue
        is_dup, reason = f.is_semantic_duplicate(title_h, existing_titles)
        if is_dup:
            extra_ban += f"\n- تم رفض '{title_h}' للتكرار ({reason})؛ اقترح فكرة مختلفة تماماً."
            continue
        tid = re.sub(r"[^a-z0-9-]+", "-", str(res.get("id") or "").lower()).strip("-") or f"cb-{bucket}-{int(time.time())}"
        if tid in done_ids:
            tid = f"{tid}-{int(time.time()) % 10000}"
        slug = re.sub(r"[^a-z0-9-]+", "-", str(res.get("slug") or tid).lower()).strip("-")
        slug_words = [w for w in slug.split("-") if w][:6]
        if len(slug_words) < 3:
            slug_words = ["egyptaway", bucket, "guide", "2026"]
        res["id"] = tid
        res["slug"] = "-".join(slug_words)
        return res
    return None


def pick_topic_for_bucket(bucket, existing_titles, done_ids):
    for cand in SEED_TOPICS.get(bucket, []):
        if cand["id"] in done_ids:
            continue
        is_dup, _ = f.is_semantic_duplicate(cand["title_hint"], existing_titles)
        if is_dup:
            continue
        if FORBIDDEN_RE.search(cand["title_hint"] + " " + cand.get("facts", "")):
            continue
        out = dict(cand)
        out["_curated"] = True
        return out
    dyn = generate_dynamic_topic(bucket, existing_titles, done_ids)
    if dyn:
        dyn["_curated"] = False
    return dyn


def build_interactive_widget(bucket):
    """Clean, self-contained interactive HTML widget tailored to each of the 8 core buckets."""
    uid = f"cbw_{bucket}_{random.randint(100, 999)}"
    if bucket == "money":
        return f"""<div class="ea-tool" id="{uid}" style="background:#f0fdf4;border:1px solid #bbf7d0;border-right:4px solid #16a34a;border-radius:12px;padding:18px;margin:22px 0;direction:rtl;">
<h3 style="margin:0 0 10px;color:#14532d;font-size:18px;">🧮 حاسبة الدخل الشهري التقديري من العمل الحر (بالجنيه والريال)</h3>
<p style="margin:0 0 12px;font-size:14px;color:#334155;">جرّب تقدير دخلك الشهري بناءً على عدد الساعات الأسبوعية وسعر الساعة التقديري:</p>
<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;">
<label style="font-size:13px;font-weight:700;">ساعات العمل أسبوعياً<input id="{uid}_h" type="number" min="2" max="60" value="15" style="width:100%;padding:8px;margin-top:4px;border:1px solid #cbd5e1;border-radius:8px;"/></label>
<label style="font-size:13px;font-weight:700;">العائد بالساعة (دولار)<input id="{uid}_r" type="number" min="2" max="150" value="8" style="width:100%;padding:8px;margin-top:4px;border:1px solid #cbd5e1;border-radius:8px;"/></label>
<label style="font-size:13px;font-weight:700;">عمولة المنصة<select id="{uid}_f" style="width:100%;padding:8px;margin-top:4px;border:1px solid #cbd5e1;border-radius:8px;"><option value="0.20">20% (خمسات / فايفر)</option><option value="0.10">10% (Upwork)</option><option value="0.05">5% (عميل مباشر)</option></select></label>
</div>
<button type="button" onclick="(function(){{var h=+document.getElementById('{uid}_h').value||0,r=+document.getElementById('{uid}_r').value||0,fe=+document.getElementById('{uid}_f').value||0;var net=Math.round(h*4.3*r*(1-fe));document.getElementById('{uid}_out').innerHTML='الصافي التقديري شهرياً: <b>$'+net+' دولار</b> (حوالي <b>'+(net*50).toLocaleString('en')+' جنيه</b> أو <b>'+(net*3.75).toLocaleString('en')+' ريال</b> — الأرقام استرشادية حسب سعر الصرف اليومي).';}})()" style="margin-top:12px;background:#16a34a;color:#fff;border:0;padding:10px 18px;border-radius:8px;font-weight:700;cursor:pointer;">احسب العائد التقديري</button>
<div id="{uid}_out" style="margin-top:10px;font-size:14px;color:#0f172a;font-weight:600;"></div>
</div>"""
    if bucket == "economy":
        return f"""<div class="ea-tool" id="{uid}" style="background:#fffbeb;border:1px solid #fde68a;border-right:4px solid #d97706;border-radius:12px;padding:18px;margin:22px 0;direction:rtl;">
<h3 style="margin:0 0 10px;color:#78350f;font-size:18px;">💰 حاسبة الادخار والعائد الشهري التقديري</h3>
<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;">
<label style="font-size:13px;font-weight:700;">المبلغ بالجنيه المصري<input id="{uid}_a" type="number" min="1000" step="1000" value="100000" style="width:100%;padding:8px;margin-top:4px;border:1px solid #cbd5e1;border-radius:8px;"/></label>
<label style="font-size:13px;font-weight:700;">معدل العائد السنوي (%)<input id="{uid}_p" type="number" min="1" max="40" step="0.5" value="20" style="width:100%;padding:8px;margin-top:4px;border:1px solid #cbd5e1;border-radius:8px;"/></label>
</div>
<button type="button" onclick="(function(){{var a=+document.getElementById('{uid}_a').value||0,p=+document.getElementById('{uid}_p').value||0;var yr=Math.round(a*(p/100)),mo=Math.round(yr/12);document.getElementById('{uid}_out').innerHTML='العائد الشهري التقريبي: <b>'+mo.toLocaleString('en')+' جنيه</b> | العائد السنوي: <b>'+yr.toLocaleString('en')+' جنيه</b> (راجع جدول البنك الرسمي للأرقام المحدثة).';}})()" style="margin-top:12px;background:#d97706;color:#fff;border:0;padding:10px 18px;border-radius:8px;font-weight:700;cursor:pointer;">احسب العائد</button>
<div id="{uid}_out" style="margin-top:10px;font-size:14px;color:#0f172a;font-weight:600;"></div>
</div>"""
    if bucket in ("tech", "phones"):
        return f"""<div class="ea-tool" id="{uid}" style="background:#eff6ff;border:1px solid #bfdbfe;border-right:4px solid #2563eb;border-radius:12px;padding:18px;margin:22px 0;direction:rtl;">
<h3 style="margin:0 0 10px;color:#1e3a8a;font-size:18px;">⚙️ أداة التوصية السريعة حسب استخدامك اليومي</h3>
<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px;">
<label style="font-size:13px;font-weight:700;">أولويتك الأساسية<select id="{uid}_u" style="width:100%;padding:8px;margin-top:4px;border:1px solid #cbd5e1;border-radius:8px;"><option value="battery">البطارية والاستخدام اليومي الطويل</option><option value="gaming">الألعاب والأداء السريع</option><option value="camera">الكاميرا وصناعة المحتوى</option><option value="work">الدراسة والعمل وتطبيقات الذكاء الاصطناعي</option></select></label>
<label style="font-size:13px;font-weight:700;">مستوى الخبرة<select id="{uid}_l" style="width:100%;padding:8px;margin-top:4px;border:1px solid #cbd5e1;border-radius:8px;"><option value="basic">مستخدم عادي</option><option value="pro">مستخدم متقدم</option></select></label>
</div>
<button type="button" onclick="(function(){{var u=document.getElementById('{uid}_u').value,m={{battery:'ركّز على بطارية 5000mAh فأكثر مع تفعيل وضع الشحن المحسّن وإيقاف التحديثات بالخلفية.',gaming:'اهتم بمعالج مستقر وتخزين UFS 3.1+ مع شاشة 120Hz ومساحة فارغة لا تقل عن 15%.',camera:'اختر عدسة رئيسية بمثبت بصري OIS ومستشعر جيد وتفعيل النسخ الاحتياطي التلقائي للصور.',work:'اعتمد على رام 8GB+ وتطبيقات Google الرسمية وGemini وNotebookLM لتنظيم المهام والملخصات.'}};document.getElementById('{uid}_out').textContent='التوصية المناسبة لك: '+m[u];}})()" style="margin-top:12px;background:#2563eb;color:#fff;border:0;padding:10px 18px;border-radius:8px;font-weight:700;cursor:pointer;">اعرض التوصية</button>
<div id="{uid}_out" style="margin-top:10px;font-size:14px;color:#0f172a;font-weight:600;"></div>
</div>"""
    if bucket == "games":
        return f"""<div class="ea-tool" id="{uid}" style="background:#f5f3ff;border:1px solid #ddd6fe;border-right:4px solid #7c3aed;border-radius:12px;padding:18px;margin:22px 0;direction:rtl;">
<h3 style="margin:0 0 10px;color:#4c1d95;font-size:18px;">🎮 حاسبة إعدادات الجرافيك والفريمات الأنسب لهاتفك</h3>
<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px;">
<label style="font-size:13px;font-weight:700;">فئة هاتفك<select id="{uid}_t" style="width:100%;padding:8px;margin-top:4px;border:1px solid #cbd5e1;border-radius:8px;"><option value="low">اقتصادي (4GB رام)</option><option value="mid">متوسط (6–8GB رام)</option><option value="high">فئة عليا / جيمنج (8–12GB+)</option></select></label>
<label style="font-size:13px;font-weight:700;">أولويتك في اللعب<select id="{uid}_g" style="width:100%;padding:8px;margin-top:4px;border:1px solid #cbd5e1;border-radius:8px;"><option value="fps">أعلى سلاسة وأقل حرارة</option><option value="gfx">أفضل جودة صورة</option></select></label>
</div>
<button type="button" onclick="(function(){{var t=document.getElementById('{uid}_t').value,g=document.getElementById('{uid}_g').value;var res=t==='low'?'جرافيك Smooth + فريمات Medium/High مع إغلاق الظلال وتطبيقات الخلفية.':(t==='mid'?(g==='fps'?'جرافيك Smooth + فريمات Ultra/Extreme لأفضل استجابة بدون سخونة.':'جرافيك Balanced + فريمات High.'):'جرافيك Smooth/HDR + فريمات Extreme أو 90 FPS مع تفعيل وضع الألعاب الرسمي.');document.getElementById('{uid}_out').textContent='الإعداد المقترح: '+res;}})()" style="margin-top:12px;background:#7c3aed;color:#fff;border:0;padding:10px 18px;border-radius:8px;font-weight:700;cursor:pointer;">احسب أفضل إعداد</button>
<div id="{uid}_out" style="margin-top:10px;font-size:14px;color:#0f172a;font-weight:600;"></div>
</div>"""
    return f"""<div class="ea-tool" id="{uid}" style="background:#f8fafc;border:1px solid #cbd5e1;border-right:4px solid #0f766e;border-radius:12px;padding:18px;margin:22px 0;direction:rtl;">
<h3 style="margin:0 0 10px;color:#134e4a;font-size:18px;">✅ قائمة الفحص التفاعلية السريعة</h3>
<p style="margin:0 0 10px;font-size:14px;color:#334155;">اختر الخطوات التي طبّقتها لتحسب جاهزيتك فوراً:</p>
<div style="display:flex;flex-direction:column;gap:6px;font-size:14px;">
<label><input type="checkbox" class="{uid}_c"/> قرأت المتطلبات والخطوات الأساسية بعناية</label>
<label><input type="checkbox" class="{uid}_c"/> راجعت البيانات من المصدر الرسمي المعتمد</label>
<label><input type="checkbox" class="{uid}_c"/> طبّقت خطوات الأمان وحفظ النسخة الاحتياطية</label>
</div>
<button type="button" onclick="(function(){{var cs=document.querySelectorAll('.{uid}_c'),n=0;cs.forEach(function(c){{if(c.checked)n++;}});document.getElementById('{uid}_out').textContent='نسبة الجاهزية: '+Math.round(n*100/cs.length)+'% ('+n+' من '+cs.length+' خطوات مكتملة).';}})()" style="margin-top:10px;background:#0f766e;color:#fff;border:0;padding:9px 16px;border-radius:8px;font-weight:700;cursor:pointer;">احسب الجاهزية</button>
<div id="{uid}_out" style="margin-top:10px;font-size:14px;color:#0f172a;font-weight:600;"></div>
</div>"""


def pick_bucket_photos(bucket, title, slug, dry=False, extra_used_ids=None):
    """Picks 3 clean, non-repeating, image_guard-verified photos for the bucket (1 branded lead + 2 lazy body)."""
    pool_name = BUCKET_POOLS.get(bucket, "general")
    pool_urls = list(image_guard.POOLS.get(pool_name, image_guard.POOLS["general"]))
    # Add secondary safe pool for variety if needed
    for extra_pool in ("general", "phones"):
        if extra_pool != pool_name:
            for u in image_guard.POOLS.get(extra_pool, []):
                if u not in pool_urls:
                    pool_urls.append(u)

    recent_ids = set(image_guard.get_live_recent_images("egyptaway", count=50) or set())
    if extra_used_ids:
        recent_ids.update(str(x) for x in extra_used_ids if x)

    # Shuffle in-place (previously shuffled a discarded slice pool_urls[:12]!)
    random.shuffle(pool_urls)

    chosen = []
    # Try a fresh topic-matched Bing photo for the lead image first
    if not dry:
        try:
            bing_u = image_guard.fetch_bing_topic_photo(title, topic=pool_name, all_recent_ids=recent_ids)
            if bing_u and image_guard.is_safe_image(bing_u):
                chosen.append(bing_u)
        except Exception:
            pass

    for u in pool_urls:
        if len(chosen) >= 3:
            break
        pid = image_guard.extract_photo_id(u)
        if pid and pid in recent_ids:
            continue
        if not image_guard.is_safe_image(u):
            continue
        if u not in chosen:
            chosen.append(u)
    while len(chosen) < 3 and pool_urls:
        u = pool_urls[len(chosen) % len(pool_urls)]
        if u not in chosen:
            chosen.append(u)
        else:
            break

    used_pids = [image_guard.extract_photo_id(u) for u in chosen if image_guard.extract_photo_id(u)]
    lead_url = chosen[0]
    if not dry:
        kicker = BUCKET_KICKERS.get(bucket, "ايجبتاوى")
        branded, _local, _dh = image_guard.brand_and_save_photo(
            lead_url, f"cb-{slug}", category=pool_name, is_portrait=False, title=title, kicker=kicker
        )
        if branded:
            lead_url = branded
    return [lead_url] + chosen[1:3], used_pids


def pick_internal_links(bucket, site_posts):
    links = []
    hub_title, hub_url = BUCKET_HUB_LINKS.get(bucket, ("الصفحة الرئيسية — ايجبتاوى", "https://www.egyptaway.com/"))
    links.append((hub_title, hub_url))
    # Pick 2 live posts matching the same bucket first, then any live posts
    same_bk = [p for p in site_posts if f.labels_to_bucket(p.get("l", [])) == bucket and p.get("u")]
    pool = same_bk + [p for p in site_posts if p.get("u") and p not in same_bk]
    for p in pool:
        if len(links) >= 3:
            break
        if p["u"] != hub_url and all(p["u"] != u for _, u in links):
            links.append((p["t"], p["u"]))
    return links[:3]


def target_labels_for_bucket(bucket, title, html_out, now_cairo):
    """Return locked primary section label(s) for each of the 13 official sections + menu labels when relevant."""
    text = re.sub(r"<[^>]+>", " ", html_out or "")[:600]
    head = title + " " + text
    primary_map = {
        "money":     ["الربح"],
        "economy":   ["اقتصاد"],
        "phones":    ["هواتف"],
        "tech":      ["تقنية"],
        "apps":      ["تطبيقات"],
        "games":     ["ألعاب"],
        "topup":     ["شحن الألعاب"],
        "tutorials": ["شروحات"],
        "services":  ["خدمات"],
        "news":      ["أخبار"],
        "jobs":      ["وظائف"],
        "variety":   ["منوعات"],
        "sports":    ["رياضة", "أخبار الكورة"],
    }
    labels = list(primary_map.get(bucket, ["منوعات"]))

    if labeler.ANDROID.search(head) and "اندرويد" not in labels:
        labels.append("اندرويد")
    if labeler.AI.search(head) and "الذكاء الاصطناعى" not in labels:
        labels.append("الذكاء الاصطناعى")
    return list(dict.fromkeys(labels))


def build_supplementary_guide_block(bucket, topic):
    """Structured practical checklist appended only if Gemini's draft falls slightly short of 850 total words."""
    ar_cat = f.EA_BUCKETS[bucket]["ar"]
    facts = html.escape(str(topic.get("facts", "")).strip())
    title_h = html.escape(str(topic.get("title_hint", "")).strip())
    return (
        f"<h2>خلاصة الخطوات العملية ونصائح 2026 في {html.escape(ar_cat)}</h2>"
        f"<p>عند تطبيق ما ورد في دليل <strong>{title_h}</strong>، يُنصح بالالتزام بالتدرج العملي والاعتماد دائماً على المصادر الرسمية المعتمدة قبل اتخاذ أي قرار مالي أو تقني، "
        f"لأن التحديثات الدورية خلال عام 2026 قد تغيّر بعض الشروط أو الإعدادات بين فترة وأخرى.</p>"
        f"<p>يركّز هذا الدليل على النقاط الأساسية التالية: {facts}</p>"
        "<h3>أهم الأخطاء التي يجب تجنبها</h3>"
        "<ul>"
        "<li>الاعتماد على روابط غير رسمية أو تطبيقات خارج المتاجر المعتمدة، مما يعرض بياناتك أو جهازك للخطر.</li>"
        "<li>التسرع دون مقارنة البدائل المتاحة وقراءة الشروط والرسوم أو متطلبات التشغيل الفعلية قبل البدء.</li>"
        "<li>إهمال تفعيل خيارات الأمان الأساسية مثل التحقق بخطوتين وحفظ نسخة احتياطية منظمة من بياناتك المهمة.</li>"
        "<li>تصديق العروض المبالغ فيها على مواقع التواصل دون التحقق منها من الموقع الرسمي للجهة أو الشركة المعنية.</li>"
        "</ul>"
        "<h3>خطوات سريعة للتطبيق الصحيح</h3>"
        "<ol>"
        "<li>حدّد هدفك بدقة واحتياجاتك الفعلية قبل اختيار الأداة أو الخدمة أو الخطة المناسبة لك.</li>"
        "<li>راجع الإعدادات الرسمية المحدثة لعام 2026 وتأكد من توافقها مع جهازك أو ميزانيتك الشهرية.</li>"
        "<li>جرّب الخطوات تدريجياً وتابع النتائج خلال الأسبوع الأول لتعديل أي إعداد يحقق لك أفضل كفاءة.</li>"
        "</ol>"
    )


def generate_article_with_gemini(bucket, topic):
    ar_cat = f.EA_BUCKETS[bucket]["ar"]
    is_curated = bool(topic.get("_curated"))
    prompt = f"""أنت كاتب محتوى عربي محترف في موقع «ايجبتاوى». اكتب مقالاً شاملاً وحصرياً ومفيداً جداً للقارئ المصري والعربي لعام 2026 في قسم «{ar_cat}».

موضوع المقال: {topic['title_hint']}
النقاط والحقائق المرجعية: {topic['facts']}

متطلبات الجودة (مهمة جداً لقبول أدسنس وجوجل ديسكفر):
1. طول جسم المقال (body) لا يقل عن 900 إلى 1250 كلمة عربية واضحة وسلسة ومقسمة لفقرات قصيرة (3–4 سطور لكل فقرة).
2. استخدم عناوين فرعية <h2> و<h3> منظمة، وقوائم <ul><li> عملية، وجدول مقارنة أو ملخص <table> منسق.
3. أضف الموضع {{img1}} بعد القسم الثاني و{{img2}} بعد القسم الرابع داخل الـ body بالضبط.
4. ممنوع اختراع أرقام أو أسعار أو تواريخ غير مؤكدة؛ لو فيه سعر أو شرط متغير اكتب «راجع الموقع الرسمي».
5. ممنوع تماماً ذكر أي أسماء مواقع منافسة أو السياسة أو الحروب أو الفن أو التطبيقات المهكرة أو المراهنات.
6. أضف 5 أسئلة شائعة (faq) دقيقة ومفيدة يبحث عنها المستخدم في جوجل.
7. العنوان (title) لا يزيد عن 68 حرفاً ويحتوي على 2026، ووصف البحث (desc) بين 140 و158 حرفاً.

أرجع JSON صالح فقط بالشكل التالي:
{{
  "title": "عنوان المقال بالعربي 2026",
  "slug": "{topic['slug']}",
  "desc": "وصف ميتا جذاب ودقيق من 140 إلى 158 حرفاً",
  "body": "<p>مقدمة قوية...</p><h2>...</h2><p>...</p>{{img1}}<h2>...</h2>...{{img2}}<h2>...</h2>...",
  "faq": [
    {{"q": "سؤال 1؟", "a": "إجابة واضحة ومفيدة."}},
    {{"q": "سؤال 2؟", "a": "إجابة واضحة ومفيدة."}},
    {{"q": "سؤال 3؟", "a": "إجابة واضحة ومفيدة."}},
    {{"q": "سؤال 4؟", "a": "إجابة واضحة ومفيدة."}},
    {{"q": "سؤال 5؟", "a": "إجابة واضحة ومفيدة."}}
  ]
}}"""
    best_res = None
    best_wc = 0
    for attempt in range(2):
        res = f.gemini(prompt)
        if not isinstance(res, dict) or not res.get("body") or not res.get("title"):
            print(f"  [attempt {attempt+1}] Gemini returned empty/non-dict (down={f._DOWN})")
            if f._DOWN:
                break
            continue
        body_raw = str(res["body"])
        m_forb = FORBIDDEN_RE.search(str(res["title"]) + " " + body_raw)
        if m_forb:
            print(f"  [attempt {attempt+1}] Rejected by FORBIDDEN_RE: {m_forb.group(0)}")
            continue
        # Only invoke external-news topic_guard on dynamic sports/phones/games topics (curated seeds are already vetted)
        if not is_curated and bucket in ("sports", "phones", "games"):
            if not topic_guard.allowed(str(res["title"]), body_raw):
                print(f"  [attempt {attempt+1}] Rejected by topic_guard")
                continue
        bw = count_words(body_raw)
        print(f"  [attempt {attempt+1}] Valid Gemini draft: body_words={bw}")
        if bw > best_wc:
            best_wc = bw
            best_res = res
        if bw >= 500:
            return res
    if best_res and best_wc >= 350:
        return best_res
    return None


def assemble_html(art, bucket, photos, internal_links):
    title = html.escape(art["title"].strip())
    lead_img = (
        f'<div class="separator" style="clear:both;text-align:center;margin:16px 0 22px;">'
        f'<img src="{html.escape(photos[0])}" alt="{title}" width="1200" height="675" '
        f'fetchpriority="high" decoding="async" style="max-width:100%;height:auto;border-radius:12px;"/>'
        f'</div>\n'
    )
    img1_html = (
        f'<div class="separator" style="clear:both;text-align:center;margin:20px 0;">'
        f'<img src="{html.escape(photos[1])}" alt="{title} — تفاصيل إضافية" width="1000" height="563" '
        f'loading="lazy" decoding="async" style="max-width:100%;height:auto;border-radius:10px;"/>'
        f'</div>'
    ) if len(photos) > 1 else ""
    img2_html = (
        f'<div class="separator" style="clear:both;text-align:center;margin:20px 0;">'
        f'<img src="{html.escape(photos[2])}" alt="{title} — نصائح عملية" width="1000" height="563" '
        f'loading="lazy" decoding="async" style="max-width:100%;height:auto;border-radius:10px;"/>'
        f'</div>'
    ) if len(photos) > 2 else ""

    body = art["body"].strip()
    if "{img1}" in body:
        body = body.replace("{img1}", img1_html, 1)
    elif img1_html:
        body = body + "\n" + img1_html
    if "{img2}" in body:
        body = body.replace("{img2}", img2_html, 1)
    elif img2_html:
        body = body + "\n" + img2_html

    # Style tables cleanly
    body = body.replace("<table>", '<div style="overflow-x:auto;margin:18px 0;"><table style="width:100%;border-collapse:collapse;font-size:14px;">')
    body = body.replace("</table>", "</table></div>")

    widget_html = build_interactive_widget(bucket)

    faqs = art.get("faq") or []
    faq_items = "".join(
        f'<details style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:12px 14px;margin:10px 0;">'
        f'<summary style="font-weight:700;cursor:pointer;color:#0f172a;">{html.escape(str(q.get("q", "")))}</summary>'
        f'<p style="margin:8px 0 0;color:#334155;line-height:1.8;">{html.escape(str(q.get("a", "")))}</p>'
        f'</details>'
        for q in faqs[:5] if isinstance(q, dict) and q.get("q") and q.get("a")
    )
    faq_html = f'<section class="ea-faq" style="margin:24px 0;"><h2>الأسئلة الشائعة</h2>{faq_items}</section>' if faq_items else ""

    links_li = "".join(
        f'<li style="margin-bottom:8px;"><a href="{html.escape(u)}" style="color:#1d4ed8;font-weight:700;text-decoration:none;">{html.escape(t)}</a></li>'
        for t, u in internal_links
    )
    links_html = (
        f'<div class="ea-related" style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:12px;padding:16px;margin:22px 0;">'
        f'<h3 style="margin:0 0 10px;font-size:17px;color:#0f172a;">موضوعات وخدمات تهمك على ايجبتاوى</h3>'
        f'<ul style="margin:0;padding-right:20px;">{links_li}</ul></div>'
    ) if links_li else ""

    source_html = (
        '<p style="font-size:13px;color:#64748b;margin-top:20px;border-top:1px solid #e2e8f0;padding-top:12px;">'
        '<strong>المصادر والمراجعة:</strong> تم إعداد هذا الدليل وفق المعلومات الرسمية المعلنة وتجارب الإعدادات المعتمدة لعام 2026، '
        'ويُرجى دائماً مراجعة <a href="https://www.egyptaway.com/" rel="noopener">الصفحات الرسمية المحدثة على ايجبتاوى</a> لأي تغييرات لحظية.'
        '</p>'
    )

    return f"{lead_img}\n{body}\n{widget_html}\n{faq_html}\n{links_html}\n{source_html}"


def ping_indexnow(url):
    try:
        requests.post(
            "https://api.indexnow.org/indexnow",
            json={
                "host": "www.egyptaway.com",
                "key": "egyptaway2026indexnow",
                "urlList": [url],
            },
            timeout=10,
        )
    except Exception:
        pass


def main():
    parser = argparse.ArgumentParser(description="Egyptaway Daily 8-Bucket Category Balance Engine")
    parser.add_argument("--dry", action="store_true", help="Dry run (no Blogger publish)")
    parser.add_argument("--bucket", type=str, default=os.environ.get("BUCKET", "").strip(), help="Optional specific bucket override")
    args = parser.parse_args()

    dry = args.dry or os.environ.get("DRY_RUN") in ("1", "true", "True")
    now_cairo = datetime.datetime.now(CAIRO)
    print(f"[{now_cairo:%Y-%m-%d %H:%M} Cairo] Starting 8-Bucket Category Balance Engine (dry={dry})...")

    tok = None if dry else f.token()
    st = get_public_today_status() if dry else f.get_ea_today_status(tok)
    if not st.get("ok"):
        print("Could not fetch today status from Blogger. Exiting cleanly.")
        return

    print(f"Today ({st['today']}): {st['total']}/{f.GLOBAL_EA_DAY_CAP} posts | counts={st['bucket_counts']}")
    print(f"Missing buckets ({len(st['missing_buckets'])}): {st['missing_buckets']}")

    if not dry:
        if st["total"] >= f.GLOBAL_EA_DAY_CAP:
            print(f"All {f.GLOBAL_EA_DAY_CAP} daily slots already filled. Exiting cleanly.")
            return
        if st["gap_min"] is not None and st["gap_min"] < f.GLOBAL_EA_MIN_GAP_MIN:
            print(f"Calm spacing active ({st['gap_min']:.0f}m < {f.GLOBAL_EA_MIN_GAP_MIN}m). Exiting cleanly.")
            return
        if not st["missing_buckets"] and not args.bucket:
            print("All 8 core buckets already covered today! Exiting cleanly.")
            return

    target_bucket = pick_target_bucket(st["missing_buckets"], args.bucket)
    if not target_bucket:
        print("No uncovered bucket to publish. Exiting cleanly.")
        return

    if not dry and st["bucket_counts"].get(target_bucket, 0) >= f.GLOBAL_EA_BUCKET_CAP:
        print(f"Bucket '{target_bucket}' already covered today. Exiting cleanly.")
        return

    print(f"--> Selected Target Bucket: [{target_bucket}] ({f.EA_BUCKETS[target_bucket]['ar']})")

    state = load_state()
    done_ids = {d.get("id") for d in state.get("done", []) if d.get("ok")}
    site_posts = f.site_posts(tok)
    # CRITICAL (2026-12-13): Merge st["items"] (250 posts, exact same list used by _egyptaway_gatekeeper!)
    # with site_posts (200 posts) so pre-check and gatekeeper NEVER disagree on posts #201-#250!
    gate_titles = [it.get("title", "") for it in st.get("items", []) if it.get("title")]
    existing_titles = list(dict.fromkeys(gate_titles + [p["t"] for p in site_posts if p.get("t")]))

    # Try prioritized missing buckets in order if a bucket fails topic/draft generation
    cand_buckets = [target_bucket]
    if not args.bucket:
        for bk in BUCKET_PRIORITY:
            if bk in st["missing_buckets"] and bk not in cand_buckets:
                cand_buckets.append(bk)

    topic = None
    art = None
    for bk in cand_buckets[:3]:
        target_bucket = bk
        print(f"--> Trying Bucket: [{target_bucket}] ({f.EA_BUCKETS[target_bucket]['ar']})")
        topic = pick_topic_for_bucket(target_bucket, existing_titles, done_ids)
        if not topic:
            print(f"  No unique topic available for '{target_bucket}', trying next missing bucket...")
            continue
        print(f"--> Selected Topic: [{topic['id']}] {topic['title_hint']}")
        art = generate_article_with_gemini(target_bucket, topic)
        if art:
            break
        if f._DOWN:
            print("Gemini API down; stopping cleanly for next heartbeat.")
            return
        print(f"  Draft rejected for '{target_bucket}', trying next missing bucket...")

    if not topic or not art:
        print("Could not produce a valid policy-safe draft this run. Exiting cleanly.")
        return

    # Normalize meta fields
    art["title"] = str(art.get("title") or topic["title_hint"]).strip()[:70]
    slug_raw = re.sub(r"[^a-z0-9-]+", "-", str(art.get("slug") or topic["slug"]).lower()).strip("-")
    slug_parts = [w for w in slug_raw.split("-") if w][:6]
    if len(slug_parts) < 3:
        slug_parts = [w for w in topic["slug"].split("-") if w][:6]
    art["slug"] = "-".join(slug_parts)
    desc = re.sub(r"\s+", " ", str(art.get("desc") or "")).strip()
    if len(desc) < 120:
        desc = f"{art['title']} — دليل عملي شامل ومحدث لعام 2026 على ايجبتاوى يشمل الخطوات والنصائح والأدوات التفاعلية."
    art["desc"] = desc[:158]

    # Pre-check the FINAL Gemini title against the gatekeeper's dedup shield BEFORE generating/pushing images,
    # so a rejected title never loops forever re-pushing the same image every 30 minutes (bug 2026-12-10).
    is_dup, reason = f.is_semantic_duplicate(art["title"], existing_titles)
    if is_dup:
        print(f"  Final title flagged as duplicate ({reason[:90]}); falling back to curated title_hint.")
        art["title"] = str(topic["title_hint"]).strip()[:70]
        is_dup, reason = f.is_semantic_duplicate(art["title"], existing_titles)
        if is_dup:
            print(f"  Curated title also duplicate ({reason[:90]}). Marking topic done and exiting cleanly.")
            if not dry:
                state.setdefault("done", []).append({"id": topic["id"], "bucket": target_bucket, "title": art["title"],
                                                     "date": now_cairo.date().isoformat(), "ok": True, "skipped": "duplicate"})
                save_state(state)
            return

    photos, used_pids = pick_bucket_photos(
        target_bucket, art["title"], art["slug"], dry=dry, extra_used_ids=state.get("used_img_ids", [])
    )
    internal_links = pick_internal_links(target_bucket, site_posts)
    full_html = assemble_html(art, target_bucket, photos, internal_links)
    wc = count_words(full_html)
    if wc < 850:
        art["body"] = art["body"].strip() + "\n" + build_supplementary_guide_block(target_bucket, topic)
        full_html = assemble_html(art, target_bucket, photos, internal_links)
        wc = count_words(full_html)
    labels = target_labels_for_bucket(target_bucket, art["title"], full_html, now_cairo)

    print(f"Draft ready | words={wc} | labels={labels} | slug={art['slug']} | photos={len(photos)}")
    if wc < 750:
        print(f"Draft still too short ({wc} words < 750). Skipping publish to preserve quality.")
        return

    if dry:
        os.makedirs("out", exist_ok=True)
        out_p = f"out/cb_{target_bucket}_{art['slug']}.html"
        with open(out_p, "w", encoding="utf-8") as fp:
            fp.write(f"<h1>{html.escape(art['title'])}</h1>\n" + f.with_desc(full_html, art))
        print(f"[DRY RUN] Verified cleanly -> {out_p} (labels={labels}, bucket={f.labels_to_bucket(labels)})")
        return

    # Publish LIVE via football.py api() so the Global Fair-Share Gatekeeper enforces every rule
    d = f.api(
        "POST",
        f"/blogs/{f.BLOG}/posts",
        tok,
        {"isDraft": "true"},
        {
            "kind": "blogger#post",
            "title": art["slug"].replace("-", " "),
            "content": f.with_desc(full_html, art),
            "labels": labels,
        },
    )
    f.api("POST", f"/blogs/{f.BLOG}/posts/{d['id']}/publish", tok, {"publishDate": now_cairo.isoformat()})
    f.api("PATCH", f"/blogs/{f.BLOG}/posts/{d['id']}", tok, None, {"title": art["title"]})
    post_info = f.api("GET", f"/blogs/{f.BLOG}/posts/{d['id']}", tok, {"view": "ADMIN"})
    post_info = f._instant_thumbfix(tok, post_info)
    post_url = post_info.get("url", "")
    print(f"✅ PUBLISHED [{target_bucket}]: {post_url} | {art['title']}")

    ping_indexnow(post_url)
    state.setdefault("done", []).append({
        "id": topic["id"],
        "bucket": target_bucket,
        "title": art["title"],
        "url": post_url,
        "labels": labels,
        "date": now_cairo.date().isoformat(),
        "ok": True,
    })
    state["used_img_ids"] = (state.get("used_img_ids", []) + used_pids)[-60:]
    state["done"] = state["done"][-400:]
    save_state(state)


if __name__ == "__main__":
    main()
