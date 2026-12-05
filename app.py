import streamlit as st
from google import genai
from google.genai import types
from PIL import Image
from weasyprint import HTML
import markdown
import json
import base64
from io import BytesIO

# تنظیمات اولیه صفحه
st.set_page_config(page_title="هوش مصنوعی کتاب‌ساز جامع", page_icon="📚", layout="wide")
st.title("📚 هوش مصنوعی مولد کتاب‌های جامع و تخصصی (نسخه حرفه‌ای)")

# نوار کناری تنظیمات
with st.sidebar:
    st.header("⚙️ تنظیمات سیستم")
    api_key = st.text_input("کلید Gemini API خود را وارد کنید:", type="password")
    
    st.subheader("قابلیت‌های پیشرفته")
    use_search = st.checkbox("🔍 جستجوی زنده در منابع وب (Google Search)", value=True)
    use_images = st.checkbox("🎨 تولید تصویر آموزشی اختصاصی برای هر فصل", value=True)
    
    if st.button("🔄 شروع کتاب جدید"):
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.rerun()

if not api_key:
    st.warning("لطفاً برای شروع، کلید Gemini API را در منوی سمت چپ وارد کنید.")
    st.stop()

client = genai.Client(api_key=api_key)

# پرامپت مرحله اول: مصاحبه با کاربر و طراحی سرفصل
INTERVIEW_PROMPT = """
شما یک نویسنده حرفه‌ای، طراح آموزشی و متخصص تالیف کتاب‌های جامع هستید.
قوانین کاری شما:
1. ابتدا با کاربر گفتگو کنید و با پرسیدن سوالات دقیق، اطلاعات کامل را بگیرید:
   - موضوع دقیق کتاب (مثلاً آموزش زبان انگلیسی به فارسی، برنامه‌نویسی پایتون و...)
   - سطح مخاطب (مبتدی، متوسط، پیشرفته)
   - زبان نگارش (فارسی، انگلیسی یا دوزبانه با ترجمه و تلفظ دقیق)
   - تعداد فصل‌ها و میزان جزئیات (تمرین، مثال، کد، نکات کلیدی)
2. اگر کاربر عکسی آپلود کرد، آن را تحلیل کنید و بپرسید چگونه در کتاب استفاده شود.
3. تا زمانی که اطلاعات کامل نشده و کاربر تایید نکرده، کتاب را ننویسید.
4. وقتی تمام اطلاعات گرفته شد و کاربر تایید کرد (مثلاً گفت «بساز» یا «تایید»)، فقط و فقط یک خروجی JSON با ساختار دقیق زیر تولید کنید (بدون هیچ متن اضافه‌ای قبل یا بعد از بلوک JSON):

```json
{
  "status": "READY",
  "book_title": "عنوان کامل کتاب",
  "subtitle": "زیرعنوان یا توضیحات کوتاه کتاب",
  "language_mode": "bilingual_fa_en",
  "chapters": [
    {
      "chapter_number": 1,
      "title": "عنوان فصل اول",
      "description": "شرح کامل موضوعات، گرامرها، مثال‌ها و تمرین‌هایی که باید در این فصل پوشش داده شود",
      "image_prompt": "A clear educational illustration in English describing the main concept of this chapter, clean vector style, no text"
    }
  ]
}
```
"""

# مقداردهی اولیه حافظه برنامه
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": "سلام! من هوش مصنوعی کتاب‌ساز هستم. می‌خواهید در چه زمینه‌ای (آموزش زبان انگلیسی به فارسی، علوم کامپیوتر، یا هر موضوع دیگری) کتاب بسازیم؟ اگر عکسی هم دارید می‌توانید آپلود کنید."}
    ]
if "outline" not in st.session_state:
    st.session_state.outline = None
if "book_ready" not in st.session_state:
    st.session_state.book_ready = False
if "pdf_bytes" not in st.session_state:
    st.session_state.pdf_bytes = None

# تابع تبدیل تصویر به فرمت قابل نمایش در HTML/PDF
def image_to_base64(pil_img):
    buffered = BytesIO()
    pil_img.save(buffered, format="PNG")
    return base64.b64encode(buffered.getvalue()).decode("utf-8")

# تابع ساخت تصویر آموزشی با هوش مصنوعی
def generate_chapter_image(prompt_text):
    try:
        result = client.models.generate_images(
            model='imagen-3.0-generate-002',
            prompt=prompt_text,
            config=types.GenerateImagesConfig(
                number_of_images=1,
                output_mime_type="image/png",
                aspect_ratio="16:9"
            )
        )
        for generated_image in result.generated_images:
            img = Image.open(BytesIO(generated_image.image.image_bytes))
            return image_to_base64(img)
    except Exception:
        return None
    return None

# تابع تبدیل محتوای کتاب به فایل PDF با طراحی استاندارد دوزبانه
def build_pdf(outline, chapters_html_list, user_img_b64=None):
    user_img_section = ""
    if user_img_b64:
        user_img_section = f"""
        <div class="image-box">
            <img src="data:image/png;base64,{user_img_b64}" alt="تصویر مرجع کاربر"/>
            <p class="caption">تصویر مرجع ارائه شده برای کتاب</p>
        </div>
        """

    toc_items = "".join([f"<li>فصل {ch['chapter_number']}: {ch['title']}</li>" for ch in outline["chapters"]])
    chapters_combined = "\n".join(chapters_html_list)

    full_html = f"""
    <!DOCTYPE html>
    <html lang="fa" dir="rtl">
    <head>
        <meta charset="UTF-8">
        <style>
            @import url('https://jsdelivr.net');
            body {{
                font-family: 'Vazirmatn', Tahoma, sans-serif;
                line-height: 1.85;
                color: #1e293b;
                margin: 0;
                padding: 25px;
                direction: rtl;
                text-align: right;
            }}
            .cover {{
                text-align: center;
                padding: 90px 20px;
                border: 3px solid #2563eb;
                border-radius: 14px;
                background-color: #f8fafc;
                page-break-after: always;
            }}
            .cover h1 {{
                font-size: 32px;
                color: #1e3a8a;
                margin-bottom: 15px;
            }}
            .cover p {{
                font-size: 18px;
                color: #475569;
            }}
            .toc {{
                page-break-after: always;
                background: #f1f5f9;
                padding: 25px;
                border-radius: 10px;
            }}
            .toc h2 {{
                color: #1e3a8a;
                border-bottom: 2px solid #2563eb;
                padding-bottom: 8px;
            }}
            .chapter {{
                page-break-before: always;
            }}
            h2.chapter-title {{
                color: #1d4ed8;
                border-bottom: 2px solid #93c5fd;
                padding-bottom: 8px;
                margin-top: 20px;
            }}
            h3 {{
                color: #0f172a;
                margin-top: 20px;
            }}
            code, pre {{
                direction: ltr;
                text-align: left;
                background-color: #f1f5f9;
                padding: 4px 8px;
                border-radius: 5px;
                font-family: monospace;
                font-size: 13px;
            }}
            pre {{
                padding: 12px;
                border-left: 4px solid #2563eb;
                white-space: pre-wrap;
            }}
            table {{
                width: 100%;
                border-collapse: collapse;
                margin: 15px 0;
            }}
            th, td {{
                border: 1px solid #cbd5e1;
                padding: 10px;
                text-align: right;
            }}
            th {{
                background-color: #e2e8f0;
                color: #1e293b;
            }}
            .image-box {{
                text-align: center;
                margin: 20px 0;
            }}
            .image-box img {{
                max-width: 85%;
                border-radius: 8px;
                border: 1px solid #cbd5e1;
            }}
            .caption {{
                font-size: 12px;
                color: #64748b;
                margin-top: 5px;
            }}
        </style>
    </head>
    <body>
        <div class="cover">
            <h1>{outline.get('book_title', 'کتاب آموزشی جامع')}</h1>
            <p>{outline.get('subtitle', 'تدوین شده توسط هوش مصنوعی کتاب‌ساز')}</p>
            {user_img_section}
        </div>
        
        <div class="toc">
            <h2>فهرست مطالب</h2>
            <ul>{toc_items}</ul>
        </div>

        {chapters_combined}
    </body>
    </html>
    """
    return HTML(string=full_html).write_pdf()

# بخش آپلود عکس توسط کاربر
uploaded_image = st.file_uploader("📷 آپلود عکس مرجع (جزوه، سرفصل، تصویر آموزشی و...)", type=["png", "jpg", "jpeg"])
user_img = None
user_img_b64 = None
if uploaded_image:
    user_img = Image.open(uploaded_image)
    user_img_b64 = image_to_base64(user_img)
    st.image(user_img, caption="تصویر آپلود شده", width=220)

# نمایش تاریخچه گفتگو
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# مرحله اول: گفتگو برای جمع‌آوری اطلاعات و ساخت سرفصل
if not st.session_state.outline:
    if user_input := st.chat_input("پاسخ یا موضوع کتاب را بنویسید..."):
        st.session_state.messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)

        with st.chat_message("assistant"):
            with st.spinner("در حال تحلیل و بررسی..."):
                history_text = "\n".join([f"{m['role']}: {m['content']}" for m in st.session_state.messages])
                payload = [INTERVIEW_PROMPT + "\n\nتاریخچه گفتگو:\n" + history_text]
                if user_img:
                    payload.append(user_img)

                response = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=payload
                )
                reply = response.text

                # بررسی آماده شدن JSON سرفصل نهایی
                if '"status": "READY"' in reply:
                    try:
                        json_str = reply.split("```json")[1].split("```")[0].strip()
                        outline_data = json.loads(json_str)
                        st.session_state.outline = outline_data
                        st.success(f"سرفصل کتاب «{outline_data['book_title']}» با {len(outline_data['chapters'])} فصل آماده شد! در حال شروع نگارش جامع...")
                        st.rerun()
                    except Exception:
                        st.markdown(reply)
                        st.session_state.messages.append({"role": "assistant", "content": reply})
# مرحله دوم: نگارش فصل‌های کتاب بر اساس سرفصل آماده شده
else:
    outline = st.session_state.outline
    st.subheader(f"📖 کتاب: {outline['book_title']}")
    
    # دکمه‌ای برای شروع دوباره در صورت نیاز
    if st.button("شروع کتاب جدید"):
        st.session_state.outline = None
        st.session_state.messages = []
        st.rerun()

    # نگهداری متن کامل کتاب
    if "full_book" not in st.session_state:
        st.session_state.full_book = f"# {outline['book_title']}\n\n"
        
        progress_bar = st.progress(0)
        total_chapters = len(outline["chapters"])
        
        for i, chapter in enumerate(outline["chapters"]):
            with st.spinner(f"در حال نوشتن فصل {i+1} از {total_chapters}: {chapter['title']}..."):
                chapter_prompt = (
                    f"تو یک نویسنده حرفه‌ای هستی. بر اساس این سرفصل کلی:\n{json.dumps(outline, ensure_ascii=False)}\n\n"
                    f"اکنون فصل {i+1} با عنوان «{chapter['title']}» و توضیحات «{chapter.get('summary', '')}» "
                    "را به صورت کامل، روان، جامع و جذاب به زبان فارسی بنویس."
                )
                
                res = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=chapter_prompt
                )
                
                chapter_text = f"## فصل {i+1}: {chapter['title']}\n\n{res.text}\n\n---\n\n"
                st.session_state.full_book += chapter_text
                
                # نمایش لحظه‌ای فصل نوشته شده
                st.markdown(chapter_text)
                
            progress_bar.progress((i + 1) / total_chapters)
            
        st.success("🎉 نگارش تمام فصل‌های کتاب با موفقیت به پایان رسید!")
    else:
        # نمایش متن کتاب در صورتی که قبلاً نوشته شده باشد
        st.markdown(st.session_state.full_book)

    # دکمه دانلود فایل نهایی کتاب
    st.download_button(
        label="📥 دانلود فایل کامل کتاب (Markdown)",
        data=st.session_state.full_book,
        file_name=f"{outline['book_title']}.md",
        mime="text/markdown"
    )