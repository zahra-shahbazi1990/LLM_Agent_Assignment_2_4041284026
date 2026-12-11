# LLM Agent Assignment 2 — 4041284026

سامانه چندعاملی تولید داستان اختصاصی کودک با Microsoft AutoGen AgentChat و AvalAI.

## قابلیت‌ها
- سه عامل مستقل: Author، Editor و Storyteller
- انتقال واقعی پیش‌نویس از نویسنده به ویراستار
- حداکثر دو دور اصلاح نویسنده بر اساس بازخورد ویراستار
- انتخاب نسخه برتر و بازنویسی برای بلندخوانی
- بازبینی نهایی نسخه داستانگو توسط ویراستار
- خروجی JSON با پنج کلید قراردادی
- ثبت رویدادهای اصلی اجرا در پوشه logs
- حالت offline-demo فقط برای آزمایش ورودی/خروجی و بدون فراخوانی مدل

## ساختار
```text
LLM_Agent_Assignment_2_4041284026/
├── main.py
├── requirements.txt
├── README.md
├── report.md
├── .env.example
├── .gitignore
├── agents/
│   ├── __init__.py
│   └── workflow.py
├── prompts/
│   ├── author.txt
│   ├── editor.txt
│   └── storyteller.txt
├── examples/
│   ├── inputs/
│   └── outputs/
├── logs/
└── tests/
```

## نصب
Python 3.10 یا بالاتر پیشنهاد می‌شود.

```bash
python -m venv .venv
```

Windows:
```powershell
.venv\Scripts\activate
```

Linux/macOS:
```bash
source .venv/bin/activate
```

سپس:
```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## تنظیم AvalAI
از فایل `.env.example` یک کپی با نام `.env` بسازید و کلید واقعی خود را وارد کنید:

```env
AVALAI_API_KEY=your_real_key
AVALAI_BASE_URL=https://api.avalai.ir/v1
AVALAI_MODEL=gpt-4o-mini
```

نام مدل باید با مدلی که در حساب AvalAI شما فعال است یکسان باشد. فایل `.env` در Git نادیده گرفته می‌شود؛ کلید API را در GitHub قرار ندهید.

## اجرا
فرمت اصلی مورد انتظار تمرین:

```bash
python main.py --input examples/inputs/01_arad.json --output examples/outputs/01_arad_output.json
```

اجرای آنلاین واقعی:
```bash
python main.py --input examples/inputs/01_arad.json --output output.json --mode online
```

تست قرارداد JSON بدون API:
```bash
python main.py --input examples/inputs/01_arad.json --output output_demo.json --mode offline-demo
```

حالت offline-demo مدل زبانی یا همکاری واقعی AutoGen نیست؛ فقط برای بررسی مسیر فایل‌ها و قالب JSON است.

## خروجی
خروجی دقیقاً شامل کلیدهای زیر است:
`story_id`, `title`, `story`, `moral`, `age_range`

## تست
```bash
python -m unittest discover -s tests -v
```

## نکته حریم خصوصی
برای آزمایش فقط از نام و مشخصات ساختگی استفاده کنید. نام خانوادگی، آدرس، شماره تماس، نام مدرسه یا اطلاعات حساس کودک را وارد نکنید.
