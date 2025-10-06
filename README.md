# Munjiz Backend API

Backend API للتطبيق "منجز" - سوق خدمات المنزل الذكي

## الميزات المتوفرة

### 🔐 المصادقة والمستخدمين
- تسجيل مستخدم جديد (عميل أو مقدم خدمة)
- تسجيل الدخول
- الحصول على معلومات المستخدم الحالي
- إدارة ملفات المستخدمين

### 📝 إدارة المشاريع
- إنشاء مشروع جديد
- عرض المشاريع (للعملاء: مشاريعهم، لمقدمي الخدمات: المشاريع المنشورة)
- نشر المشاريع لجعلها مرئية لمقدمي الخدمات

### 💬 نظام الدردشة
- عرض المحادثات
- عرض الرسائل في محادثة
- إرسال رسائل جديدة

### 🏷️ فئات الخدمات
- عرض جميع فئات الخدمات المتاحة

## التقنيات المستخدمة

- **Flask**: إطار عمل Python للـ Web API
- **SQLite**: قاعدة بيانات محلية
- **JWT**: للمصادقة والترخيص
- **bcrypt**: لتشفير كلمات المرور
- **Flask-CORS**: لدعم CORS

## تشغيل الـ Backend

### المتطلبات
```bash
pip install -r requirements.txt
```

### تشغيل الخادم
```bash
python app.py
```

الخادم سيعمل على: `http://localhost:5000`

## API Endpoints

### المصادقة
- `POST /api/auth/register` - تسجيل مستخدم جديد
- `POST /api/auth/login` - تسجيل الدخول
- `GET /api/auth/me` - معلومات المستخدم الحالي

### المشاريع
- `GET /api/projects` - عرض المشاريع
- `POST /api/projects` - إنشاء مشروع جديد
- `POST /api/projects/{id}/publish` - نشر مشروع

### فئات الخدمات
- `GET /api/categories` - عرض جميع الفئات

### الدردشة
- `GET /api/conversations` - عرض المحادثات
- `GET /api/conversations/{id}/messages` - عرض رسائل محادثة
- `POST /api/conversations/{id}/messages` - إرسال رسالة

### أخرى
- `GET /api/health` - فحص حالة الخادم

## قاعدة البيانات

يتم إنشاء قاعدة البيانات تلقائيًا عند تشغيل التطبيق لأول مرة. تحتوي على الجداول التالية:

- `users` - المستخدمين
- `projects` - المشاريع
- `service_categories` - فئات الخدمات
- `conversations` - المحادثات
- `messages` - الرسائل
- `reviews` - التقييمات

## أمثلة على الاستخدام

### تسجيل مستخدم جديد
```bash
curl -X POST http://localhost:5000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "firstName": "أحمد",
    "lastName": "محمد",
    "email": "ahmed@example.com",
    "password": "password123",
    "userType": "client",
    "phoneNumber": "+966501234567"
  }'
```

### تسجيل الدخول
```bash
curl -X POST http://localhost:5000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "email": "ahmed@example.com",
    "password": "password123"
  }'
```

### إنشاء مشروع جديد
```bash
curl -X POST http://localhost:5000/api/projects \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -d '{
    "title": "تنظيف المنزل",
    "description": "أحتاج لتنظيف شامل للمنزل",
    "categoryId": "cleaning",
    "budget": 500,
    "priority": "medium"
  }'
```

## الملاحظات

- هذا Backend أساسي للتطوير والاختبار
- في الإنتاج، يجب تغيير `JWT_SECRET_KEY`
- يجب إضافة المزيد من التحقق من صحة البيانات
- يمكن إضافة المزيد من الميزات مثل رفع الملفات، الإشعارات، إلخ
