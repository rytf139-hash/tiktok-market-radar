# TikTok Shop Market Radar (TH)

เว็บวิเคราะห์ตลาด TikTok Shop ประเทศไทยแบบส่วนตัว เปิดฟรีบน GitHub Pages

**เว็บจริง:** https://rytf139-hash.github.io/tiktok-market-radar/

## ข้อมูลมาจากไหน

| แหล่ง | สถานะ | หมายเหตุ |
|---|---|---|
| Google Trends TH | ใช้ได้ | คำค้นยอดนิยมในไทย (ข้อมูลจริง) |
| TikTok Creative Center | ถูกบล็อก | TikTok ไม่เปิด API ให้คนนอก |
| collector/seed_products.json | ตัวอย่าง | ยอดขายจำลอง ติดป้ายในเว็บแล้ว |
| collector/input.csv | ของคุณเอง | ข้อมูลที่คุณส่งออกมา |

## เพิ่มข้อมูลจริง
สร้างไฟล์ `collector/input.csv` ได้เลย collector จะอ่านและรวมให้:

```csv
id,name,category,price_thb,units_sold_30d,growth_30d,sellers_count,clips_count
r01,ชื่อสินค้า,ความงาม,299,12000,0.35,5,3
```

## รันในเครื่อง

```bash
python3 collector/collect.py
```

ไม่ต้องติดตั้งอะไร ใช้แค่ Python 3 (standard library)

## อัปเดตอัตโนมัติ
- `deploy.yml` - ทุกครั้งที่ push เข้า main จะรัน collector แล้ว deploy ขึ้น Pages
- `daily.yml` - รันทุกวัน 08:00 เวลาไทย แล้ว commit ข้อมูลใหม่ (ทำให้ deploy รอบใหม่ทำงาน)

## ข้อจำกัด
- ไม่ scrape ข้อมูลส่วนตัวหลังบ้าน TikTok
- ยอดขายจริงต้องมาจาก CSV ที่คุณมีสิทธิ์ หรือ API ที่ได้รับอนุญาต
- คะแนนโอกาสเป็นสูตรประมาณ ไม่ใช่การรับประกัน
