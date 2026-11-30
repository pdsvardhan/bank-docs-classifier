"""Fixed wording in Hindi, Marathi and Tamil for generated documents.

Short, official-style titles, field labels and boilerplate only. Layouts take
their Indian-script lines from here so that the wording is reviewed in one place."""

HI: dict[str, str] = {
    # titles
    "statement_of_account": "खाता विवरण",
    "passbook": "पासबुक",
    "pay_slip": "वेतन पर्ची",
    "loan_application": "ऋण आवेदन पत्र",
    "gold_loan_application": "स्वर्ण ऋण आवेदन पत्र",
    "credit_card_application": "क्रेडिट कार्ड आवेदन पत्र",
    "sale_deed": "विक्रय पत्र",
    "marks_statement": "अंक पत्र",
    "secondary_exam": "माध्यमिक परीक्षा",
    "higher_secondary_exam": "उच्चतर माध्यमिक परीक्षा",
    "income_tax_department": "आयकर विभाग",
    "permanent_account_number": "स्थायी लेखा संख्या",
    "government_of_india": "भारत सरकार",
    "election_identity_card": "निर्वाचक फोटो पहचान पत्र",
    "election_commission": "भारत निर्वाचन आयोग",
    "aadhaar": "आधार",
    "aadhaar_tagline": "मेरा आधार, मेरी पहचान",
    "rent_agreement": "किरायानामा",
    # field labels
    "name": "नाम",
    "father_name": "पिता का नाम",
    "date_of_birth": "जन्म तिथि",
    "address": "पता",
    "gender_male": "पुरुष",
    "gender_female": "महिला",
    "account_number": "खाता संख्या",
    "branch": "शाखा",
    "opening_balance": "प्रारंभिक शेष",
    "closing_balance": "अंतिम शेष",
    "date": "दिनांक",
    "amount": "राशि",
    "signature": "हस्ताक्षर",
    "subject": "विषय",
    "marks_obtained": "प्राप्तांक",
    "total": "योग",
    "result_pass": "उत्तीर्ण",
    "roll_number": "अनुक्रमांक",
    "seller": "विक्रेता",
    "buyer": "क्रेता",
    "property_details": "संपत्ति का विवरण",
    "sale_price": "विक्रय मूल्य",
    "witness": "साक्षी",
    "net_pay": "शुद्ध वेतन",
    "earnings": "आय",
    "deductions": "कटौतियाँ",
    "loan_amount": "ऋण राशि",
    "declaration": "घोषणा",
    # boilerplate
    "sale_deed_body": ("यह विक्रय पत्र आज दिनांक को विक्रेता एवं क्रेता के मध्य निष्पादित किया गया। "
                       "विक्रेता उक्त संपत्ति का पूर्ण स्वामी है और उसने संपूर्ण विक्रय मूल्य प्राप्त कर लिया है। "
                       "आज से उक्त संपत्ति पर क्रेता का पूर्ण अधिकार होगा।"),
    "declaration_body": "मैं घोषणा करता/करती हूँ कि ऊपर दी गई जानकारी सत्य एवं सही है।",
    "marksheet_note": "यह अंक पत्र परीक्षा परिणाम के आधार पर जारी किया गया है।",
}

MR: dict[str, str] = {
    "sale_deed": "खरेदीखत",
    "leave_licence": "रजा व परवाना करारनामा",
    "seller": "लिहून देणार",
    "buyer": "लिहून घेणार",
    "property_details": "मिळकतीचे वर्णन",
    "sale_price": "खरेदी किंमत",
    "witness": "साक्षीदार",
    "date": "दिनांक",
    "address": "पत्ता",
    "name": "नाव",
    "sale_deed_body": ("हे खरेदीखत लिहून देणार व लिहून घेणार यांच्यामध्ये आज रोजी करण्यात आले आहे. "
                       "लिहून देणार हे सदर मिळकतीचे पूर्ण मालक असून त्यांनी संपूर्ण खरेदी किंमत स्वीकारली आहे. "
                       "आजपासून सदर मिळकतीवर लिहून घेणार यांचा पूर्ण हक्क राहील."),
    "leave_licence_body": ("हा करारनामा परवानादार व परवानाधारक यांच्यामध्ये अकरा महिन्यांच्या "
                           "कालावधीसाठी करण्यात आला आहे."),
}

TA: dict[str, str] = {
    "sale_deed": "கிரைய பத்திரம்",
    "marks_statement": "மதிப்பெண் சான்றிதழ்",
    "secondary_exam": "இடைநிலைக் கல்விச் சான்றிதழ் தேர்வு",
    "higher_secondary_exam": "மேல்நிலைக் கல்வித் தேர்வு",
    "loan_application": "கடன் விண்ணப்பப் படிவம்",
    "election_identity_card": "வாக்காளர் புகைப்பட அடையாள அட்டை",
    "election_commission": "இந்திய தேர்தல் ஆணையம்",
    "name": "பெயர்",
    "father_name": "தந்தையின் பெயர்",
    "date_of_birth": "பிறந்த தேதி",
    "address": "முகவரி",
    "date": "தேதி",
    "subject": "பாடம்",
    "marks_obtained": "பெற்ற மதிப்பெண்",
    "total": "மொத்தம்",
    "result_pass": "தேர்ச்சி",
    "roll_number": "பதிவு எண்",
    "seller": "விற்பவர்",
    "buyer": "வாங்குபவர்",
    "property_details": "சொத்து விவரம்",
    "sale_price": "கிரையத் தொகை",
    "witness": "சாட்சி",
    "loan_amount": "கடன் தொகை",
    "declaration": "உறுதிமொழி",
    "sale_deed_body": ("இந்த கிரைய பத்திரம் இன்று விற்பவருக்கும் வாங்குபவருக்கும் இடையே எழுதிக் கொடுக்கப்பட்டது. "
                       "விற்பவர் மேற்படி சொத்தின் முழு உரிமையாளர் ஆவார் மற்றும் முழு கிரையத் தொகையையும் பெற்றுக் கொண்டார். "
                       "இன்று முதல் மேற்படி சொத்தின் முழு உரிமை வாங்குபவருக்கு உரியது."),
    "declaration_body": "மேலே கொடுக்கப்பட்ட விவரங்கள் உண்மையானவை என்று உறுதியளிக்கிறேன்.",
}
