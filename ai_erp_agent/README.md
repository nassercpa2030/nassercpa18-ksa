# AI ERP Agent (Odoo 18)
1. ولّد مفتاح التشفير مرة واحدة واحتفظ به خارج قاعدة البيانات والـrepo:
   python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
2. حطه في متغير البيئة AI_ERP_KEY لخدمة Odoo، وأعد تشغيلها.
3. انسخ فولدر ai_erp_agent في addons، ثم Update Apps List وثبّت AI ERP Agent.
4. افتح AI ERP Agent > المستودعات > New، حط اللينك واضغط "اربط وحلّل".
