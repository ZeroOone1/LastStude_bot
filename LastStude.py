import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
from google import genai
from keep_alive import keep_alive
import requests

# ==========================================
# 1. إعدادات البوت وبيانات الاعتماد (Credentials)
# ==========================================
BOT_TOKEN = '8688310749:AAEvrCgKFICpLEjbiyx7qDFMigLpLnamHGs'
GEMINI_API_KEY = 'AIzaSyAML4hisLV6sGH2MPpYLHydggo-am_j62Y'
CHANNEL_USERNAME = '@M1VMH'

bot = telebot.TeleBot(BOT_TOKEN)
client = genai.Client(api_key=GEMINI_API_KEY)

# ==========================================
# 2. دوال التحقق من الاشتراك
# ==========================================
def is_subscribed(user_id):
    try:
        member = bot.get_chat_member(CHANNEL_USERNAME, user_id)
        if member.status in ['creator', 'administrator', 'member']:
            return True
        return False
    except Exception as e:
        print(f"Error checking subscription: {e}")
        return False

def send_subscription_warning(chat_id):
    markup = InlineKeyboardMarkup()
    channel_url = f"https://t.me/{CHANNEL_USERNAME.replace('@', '')}"
    markup.add(InlineKeyboardButton("📢 اشترك في المرجع للخدمات الأكاديمية", url=channel_url))
    markup.add(InlineKeyboardButton("🔄 تحقق من الاشتراك", callback_data="check_sub"))
    
    msg_text = "عذراً الباحث الكريم 🎓، لاستخدام كشّاف الدراسات السابقة مجاناً، يجب عليك الاشتراك في قناة [المرجع للخدمات الأكاديمية] أولاً."
    bot.send_message(chat_id, msg_text, reply_markup=markup)

# ==========================================
# 3. دالة جلب الأبحاث الحقيقية (عبر OpenAlex المفتوح والمجاني)
# ==========================================
def fetch_real_academic_papers(query, limit=5):
    """
    البحث في قاعدة بيانات OpenAlex التي توفر 100 ألف طلب يومي مجاناً.
    """
    url = "https://api.openalex.org/works"
    params = {
        "search": query,
        "per_page": limit
    }
    
    try:
        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()
        data = response.json()
        results = data.get("results", [])
        
        if not results:
            return None # لم يتم العثور على أبحاث
        
        papers_text = ""
        for i, p in enumerate(results, 1):
            title = p.get("title") or "بدون عنوان"
            year = p.get("publication_year") or "غير محدد"
            
            # جلب الرابط (يفضل رابط DOI إن وجد)
            paper_url = p.get("doi") or p.get("id") or "لا يوجد رابط متاح"
            
            # جلب اسم الباحث الأول
            authors_list = p.get("authorships", [])
            if authors_list:
                author_name = authors_list[0].get("author", {}).get("display_name", "مؤلف غير معروف")
                if len(authors_list) > 1:
                    author_name += " وآخرون"
            else:
                author_name = "مؤلف غير معروف"
                
            papers_text += f"البحث {i}:\nالعنوان: {title}\nالباحث: {author_name}\nالسنة: {year}\nالرابط: {paper_url}\n\n"
            
        return papers_text
    except Exception as e:
        print(f"Error fetching from OpenAlex: {e}")
        return "error"

# ==========================================
# 4. معالجات الأوامر
# ==========================================
@bot.message_handler(commands=['start'])
def handle_start(message):
    user_id = message.from_user.id
    chat_id = message.chat.id
    if not is_subscribed(user_id):
        send_subscription_warning(chat_id)
        return
    welcome_text = (
        "أهلاً بك في كشّاف الدراسات السابقة 🔍 من (المرجع).\n\n"
        "الرجاء كتابة تخصصك الدقيق أو موضوع بحثك\n"
        "(يفضل كتابة مصطلحات إنجليزية لنتائج أدق، مثال: Artificial Intelligence, Computer Engineering):"
    )
    bot.send_message(chat_id, welcome_text)

@bot.callback_query_handler(func=lambda call: call.data == "check_sub")
def handle_check_sub(call):
    user_id = call.from_user.id
    chat_id = call.message.chat.id
    bot.answer_callback_query(call.id, "جاري التحقق من اشتراكك...")
    if is_subscribed(user_id):
        bot.delete_message(chat_id, call.message.message_id)
        bot.send_message(chat_id, "تم التحقق بنجاح ✅\nالرجاء كتابة تخصصك الدقيق أو موضوع بحثك:")
    else:
        bot.send_message(chat_id, "❌ لم نجدك ضمن المشتركين. يرجى الاشتراك أولاً ثم المحاولة.")

# ==========================================
# 5. معالجة طلبات البحث والاتصال بـ Gemini
# ==========================================
@bot.message_handler(func=lambda message: True)
def process_research_query(message):
    user_id = message.from_user.id
    chat_id = message.chat.id
    user_query = message.text
    
    if not is_subscribed(user_id):
        send_subscription_warning(chat_id)
        return
    
    wait_msg = bot.send_message(chat_id, "⏳ جاري البحث في قواعد البيانات العالمية (OpenAlex) وجلب أهم 5 دراسات حقيقية، يرجى الانتظار...")
    
    try:
        real_papers = fetch_real_academic_papers(user_query, limit=5)
        
        # إذا حدث خطأ في محرك البحث، نطلب من Gemini تقديم اقتراحات عامة بدلاً من إرسال رسالة خطأ فقط
        if real_papers == "error" or not real_papers:
            fallback_prompt = (
                f"المستخدم يبحث عن أبحاث في تخصص: [{user_query}]. "
                f"لم نتمكن من جلب روابط مباشرة حالياً. "
                f"قم بتقديم 5 كلمات مفتاحية قوية جداً (عربية وإنجليزية) ليستخدمها في بحثه، "
                f"مع روابط محركات بحث مثل Google Scholar و DOAJ، ونصيحة للبحث."
            )
            response = client.models.generate_content(model='gemini-2.5-flash', contents=fallback_prompt)
            ai_response = "⚠️ *لم نتمكن من جلب دراسات مباشرة مطابقة تماماً (جرب البحث باللغة الإنجليزية لنتائج أفضل)، ولكن إليك خطة بحث متكاملة:*\n\n" + response.text.strip()
        else:
            # إذا وجدنا أبحاث، ننسقها عبر Gemini
            prompt = (
                f"أنت مرشد أكاديمي خبير. جلبنا 5 دراسات حقيقية حول: [{user_query}].\n"
                f"البيانات الحقيقية:\n{real_papers}\n\n"
                f"المطلوب:\n"
                f"1. اعرض هذه الدراسات بتنسيق جذاب ومرتب جداً مع إيموجي.\n"
                f"2. تحذير صارم: لا تقم بتأليف أي روابط أو دراسات. استخدم فقط البيانات المرفقة.\n"
                f"3. اقترح 4 كلمات مفتاحية (Keywords) باللغتين العربية والإنجليزية.\n"
                f"4. قدم نصيحة بحثية قصيرة.\n"
                f"لا تكتب مقدمات، أعطه الخلاصة مباشرة."
            )
            response = client.models.generate_content(model='gemini-2.5-flash', contents=prompt)
            ai_response = response.text.strip().replace("```", "")
        
        # إضافة الهوية التسويقية
        marketing_text = (
            "\n\n---\n"
            "💡 لم تجد ما تبحث عنه؟ أو وقتك ضيق؟\n"
            "فريق (المرجع للخدمات الأكاديمية) مستعد لمساعدتك في توفير الدراسات السابقة، تلخيصها، وكتابة الإطار النظري لبحثك بأعلى معايير الرصانة.\n"
            "📩 تواصل معنا للحجز والاستفسار: @M1VMH"
        )
        
        final_message = ai_response + marketing_text
        
        bot.delete_message(chat_id, wait_msg.message_id)
        bot.send_message(chat_id, final_message, disable_web_page_preview=True, parse_mode='Markdown')
        
    except Exception as e:
        print(f"Error: {e}")
        bot.delete_message(chat_id, wait_msg.message_id)
        bot.send_message(chat_id, "❌ حدث خطأ مؤقت، يرجى المحاولة بعد قليل.")

# ==========================================
# 6. تشغيل البوت
# ==========================================
if __name__ == "__main__":
    print("Bot is running...")
    keep_alive() # <<< هذا السطر هو الذي يشغل الخادم الصغير
    while True:
        try:
            bot.polling(none_stop=True, timeout=60)
        except Exception as e:
            print(f"Polling error: {e}")