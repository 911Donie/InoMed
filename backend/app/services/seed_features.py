"""Idempotent seed data for MediBridge modules (prevention library, medicine details, symptom tracker demo)."""
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.clinical import Prescription, PrescriptionItem
from app.models.features import DiseasePreventionGuide, SymptomLog
from app.models.organization import Doctor, Patient
from app.models.user import User

GUIDES: list[dict] = [
    {
        "slug": "common-cold",
        "category": "infectious",
        "approved": True,
        "keywords": ["cold", "sneezing", "runny nose", "sore throat", "சளி", "जुकाम", "सर्दी"],
        "disease_name": {"en": "Common Cold", "ta": "சாதாரண சளி", "hi": "सामान्य सर्दी-जुकाम"},
        "summary": {
            "en": "A mild viral infection of the nose and throat that spreads through droplets and hands. Most colds settle in 7–10 days.",
            "ta": "மூக்கு மற்றும் தொண்டையைப் பாதிக்கும் லேசான வைரஸ் தொற்று. துளிகள் மற்றும் கைகள் மூலம் பரவும். பெரும்பாலும் 7–10 நாட்களில் சரியாகும்.",
            "hi": "नाक और गले का हल्का वायरल संक्रमण जो छींक की बूंदों और हाथों से फैलता है। ज़्यादातर 7–10 दिन में ठीक हो जाता है।",
        },
        "prevention_steps": {
            "en": [
                "Wash hands with soap for at least 20 seconds, especially before eating and after coughing or sneezing.",
                "Avoid touching your eyes, nose and mouth with unwashed hands.",
                "Cover coughs and sneezes with a tissue or your elbow.",
                "Keep distance from people who have a cold; do not share cups, towels or utensils.",
                "Sleep 7–8 hours, drink enough water and eat fruits and vegetables to support immunity.",
                "Clean frequently touched surfaces such as phones, door handles and switches.",
            ],
            "ta": [
                "சாப்பிடும் முன்பும் இருமல்/தும்மலுக்குப் பின்பும் குறைந்தது 20 விநாடிகள் சோப்பால் கை கழுவவும்.",
                "கழுவாத கைகளால் கண், மூக்கு, வாயைத் தொடாதீர்கள்.",
                "இருமும்போதும் தும்மும்போதும் கைக்குட்டை அல்லது முழங்கையால் மூடவும்.",
                "சளி உள்ளவர்களிடமிருந்து இடைவெளி வைக்கவும்; கோப்பை, துண்டு, பாத்திரங்களைப் பகிர வேண்டாம்.",
                "7–8 மணி நேரம் தூங்கி, போதுமான நீர் அருந்தி, பழங்கள் காய்கறிகள் சாப்பிடவும்.",
                "கைபேசி, கதவுக் கைப்பிடி போன்ற அடிக்கடி தொடும் இடங்களைச் சுத்தம் செய்யவும்.",
            ],
            "hi": [
                "खाने से पहले और खांसने-छींकने के बाद कम से कम 20 सेकंड साबुन से हाथ धोएँ।",
                "बिना धुले हाथों से आँख, नाक और मुँह न छुएँ।",
                "खांसते-छींकते समय रूमाल या कोहनी से मुँह ढकें।",
                "जुकाम वाले व्यक्ति से दूरी रखें; कप, तौलिया या बर्तन साझा न करें।",
                "7–8 घंटे सोएँ, भरपूर पानी पिएँ और फल-सब्ज़ियाँ खाएँ।",
                "फोन, दरवाज़े के हैंडल और स्विच जैसी बार-बार छूई जाने वाली चीज़ें साफ़ रखें।",
            ],
        },
        "warning_signs": {
            "en": ["Fever above 38.5 °C for more than 3 days", "Difficulty breathing or chest pain", "Symptoms lasting more than 10 days"],
            "ta": ["3 நாட்களுக்கு மேல் 38.5 °C க்கு அதிகமான காய்ச்சல்", "மூச்சுத் திணறல் அல்லது மார்பு வலி", "10 நாட்களுக்கு மேல் நீடிக்கும் அறிகுறிகள்"],
            "hi": ["3 दिन से ज़्यादा 38.5 °C से अधिक बुखार", "साँस लेने में दिक्कत या सीने में दर्द", "10 दिन से ज़्यादा रहने वाले लक्षण"],
        },
        "source_citation": "WHO / CDC guidance on respiratory hygiene",
    },
    {
        "slug": "seasonal-influenza",
        "category": "seasonal",
        "approved": True,
        "keywords": ["flu", "influenza", "fever", "body ache", "காய்ச்சல்", "फ्लू", "बुखार"],
        "disease_name": {"en": "Seasonal Influenza (Flu)", "ta": "பருவகால இன்ஃப்ளூயன்ஸா (ஃப்ளூ)", "hi": "मौसमी इन्फ्लूएंजा (फ्लू)"},
        "summary": {
            "en": "A contagious respiratory infection causing fever, body ache and cough. It can be serious for older adults, pregnant women and people with chronic illness.",
            "ta": "காய்ச்சல், உடல் வலி, இருமல் ஏற்படுத்தும் தொற்றக்கூடிய சுவாச நோய். முதியோர், கர்ப்பிணிகள், நீண்டகால நோயாளிகளுக்கு தீவிரமாகலாம்.",
            "hi": "बुखार, बदन दर्द और खांसी वाला संक्रामक श्वसन रोग। बुज़ुर्गों, गर्भवती महिलाओं और पुरानी बीमारी वालों के लिए गंभीर हो सकता है।",
        },
        "prevention_steps": {
            "en": [
                "Get the annual influenza vaccine, especially if you are above 50, pregnant, or have diabetes, asthma or heart disease.",
                "Wash hands often and use a mask in crowded places during flu season.",
                "Stay home for at least 24 hours after fever ends to avoid spreading it.",
                "Ventilate rooms well and avoid close contact with sick people.",
            ],
            "ta": [
                "ஆண்டுதோறும் இன்ஃப்ளூயன்ஸா தடுப்பூசி போடவும் — குறிப்பாக 50 வயதுக்கு மேல், கர்ப்பிணி, நீரிழிவு, ஆஸ்துமா அல்லது இதய நோய் இருந்தால்.",
                "அடிக்கடி கை கழுவவும்; ஃப்ளூ காலத்தில் கூட்டமான இடங்களில் முகக்கவசம் அணியவும்.",
                "காய்ச்சல் குறைந்த பின் குறைந்தது 24 மணி நேரம் வீட்டிலேயே இருக்கவும்.",
                "அறைகளில் நல்ல காற்றோட்டம் வைத்து, நோயாளிகளுடன் நெருக்கமான தொடர்பைத் தவிர்க்கவும்.",
            ],
            "hi": [
                "हर साल फ्लू का टीका लगवाएँ, खासकर अगर उम्र 50 से ऊपर है, गर्भवती हैं, या डायबिटीज़, अस्थमा या हृदय रोग है।",
                "बार-बार हाथ धोएँ और फ्लू के मौसम में भीड़ में मास्क पहनें।",
                "बुखार उतरने के बाद कम से कम 24 घंटे घर पर रहें।",
                "कमरों में हवा आने दें और बीमार लोगों के नज़दीकी संपर्क से बचें।",
            ],
        },
        "warning_signs": {
            "en": ["Breathlessness or bluish lips", "Persistent chest pain", "Confusion or extreme drowsiness"],
            "ta": ["மூச்சுத் திணறல் அல்லது நீல நிற உதடுகள்", "தொடர்ச்சியான மார்பு வலி", "குழப்பம் அல்லது அதிக தூக்கக் கலக்கம்"],
            "hi": ["साँस फूलना या होंठ नीले पड़ना", "लगातार सीने में दर्द", "भ्रम या बहुत ज़्यादा सुस्ती"],
        },
        "source_citation": "WHO Influenza (Seasonal) Fact Sheet; ICMR adult immunisation guidance",
    },
    {
        "slug": "dengue",
        "category": "seasonal",
        "approved": True,
        "keywords": ["dengue", "mosquito", "platelet", "fever", "டெங்கு", "கொசு", "डेंगू", "मच्छर"],
        "disease_name": {"en": "Dengue", "ta": "டெங்கு காய்ச்சல்", "hi": "डेंगू"},
        "summary": {
            "en": "A viral fever spread by Aedes mosquitoes that bite during the day. Cases rise during and after the monsoon.",
            "ta": "பகலில் கடிக்கும் ஏடிஸ் கொசுக்களால் பரவும் வைரஸ் காய்ச்சல். மழைக்காலத்திலும் அதன் பின்பும் அதிகரிக்கும்.",
            "hi": "दिन में काटने वाले एडीज़ मच्छरों से फैलने वाला वायरल बुखार। बरसात के दौरान और बाद में मामले बढ़ते हैं।",
        },
        "prevention_steps": {
            "en": [
                "Empty, scrub and cover water containers weekly — coolers, pots, tyres and flower vases breed mosquitoes.",
                "Wear full-sleeved clothes and use mosquito repellent, especially in the early morning and late afternoon.",
                "Use window screens and mosquito nets, including for daytime naps.",
                "Do not take aspirin or ibuprofen for fever without a doctor's advice; paracetamol is safer until dengue is ruled out.",
            ],
            "ta": [
                "வாரந்தோறும் நீர் தேங்கும் பாத்திரங்களைக் காலி செய்து, தேய்த்து, மூடி வைக்கவும் — கூலர், தொட்டிகள், டயர்கள், பூந்தொட்டிகள்.",
                "முழுக்கை ஆடைகள் அணிந்து கொசு விரட்டி பயன்படுத்தவும், குறிப்பாக அதிகாலை மற்றும் மாலை நேரத்தில்.",
                "ஜன்னல் வலைகள் மற்றும் கொசுவலை பயன்படுத்தவும் — பகல் தூக்கத்திற்கும்.",
                "மருத்துவர் ஆலோசனையின்றி காய்ச்சலுக்கு ஆஸ்பிரின் அல்லது இப்யூபுரூஃபன் எடுக்க வேண்டாம்.",
            ],
            "hi": [
                "हर हफ्ते पानी के बर्तन खाली करें, रगड़कर साफ़ करें और ढकें — कूलर, गमले, टायर और फूलदान में मच्छर पनपते हैं।",
                "पूरी बाँह के कपड़े पहनें और मच्छर भगाने वाली क्रीम लगाएँ, खासकर सुबह और शाम।",
                "खिड़कियों पर जाली और मच्छरदानी का इस्तेमाल करें, दिन में सोते समय भी।",
                "डॉक्टर की सलाह के बिना बुखार में एस्पिरिन या आइबुप्रोफेन न लें।",
            ],
        },
        "warning_signs": {
            "en": ["Severe abdominal pain or persistent vomiting", "Bleeding gums, nose bleed or blood in vomit/stool", "Extreme tiredness or restlessness after fever drops"],
            "ta": ["கடுமையான வயிற்று வலி அல்லது தொடர் வாந்தி", "ஈறு, மூக்கில் இரத்தம் அல்லது வாந்தி/மலத்தில் இரத்தம்", "காய்ச்சல் குறைந்த பின் அதிக சோர்வு அல்லது அமைதியின்மை"],
            "hi": ["तेज़ पेट दर्द या लगातार उल्टी", "मसूड़ों या नाक से खून, उल्टी/मल में खून", "बुखार उतरने के बाद बहुत ज़्यादा थकान या बेचैनी"],
        },
        "source_citation": "National Center for Vector Borne Diseases Control (NCVBDC), India",
    },
    {
        "slug": "type-2-diabetes",
        "category": "chronic",
        "approved": True,
        "keywords": ["diabetes", "sugar", "glucose", "hba1c", "நீரிழிவு", "சர்க்கரை", "मधुमेह", "शुगर"],
        "disease_name": {"en": "Type 2 Diabetes", "ta": "டைப் 2 நீரிழிவு நோய்", "hi": "टाइप 2 मधुमेह (डायबिटीज़)"},
        "summary": {
            "en": "A long-term condition where the body cannot use insulin well. Healthy habits can delay or prevent it, especially with a family history.",
            "ta": "உடல் இன்சுலினைச் சரியாகப் பயன்படுத்த முடியாத நீண்டகால நிலை. ஆரோக்கியமான பழக்கங்கள் இதைத் தடுக்கவோ தாமதப்படுத்தவோ உதவும்.",
            "hi": "लंबी अवधि की स्थिति जिसमें शरीर इंसुलिन का ठीक से उपयोग नहीं कर पाता। स्वस्थ आदतें इसे टाल या रोक सकती हैं।",
        },
        "prevention_steps": {
            "en": [
                "Be active for at least 150 minutes a week — brisk walking counts.",
                "Fill half your plate with vegetables; choose whole grains and limit sweets, sugary drinks and refined flour.",
                "Keep a healthy waist size (below 90 cm for men, 80 cm for women in South Asian adults).",
                "Get fasting glucose or HbA1c checked every year after 30, or earlier with a family history.",
                "Avoid tobacco and limit alcohol.",
            ],
            "ta": [
                "வாரத்திற்கு குறைந்தது 150 நிமிடம் உடற்பயிற்சி செய்யவும் — வேகமான நடை போதும்.",
                "தட்டில் பாதி காய்கறிகள்; முழு தானியங்கள் தேர்வு செய்து, இனிப்பு, சர்க்கரை பானங்கள், மைதா குறைக்கவும்.",
                "இடுப்பு அளவை ஆரோக்கியமாக வைக்கவும் (ஆண்களுக்கு 90 செ.மீ, பெண்களுக்கு 80 செ.மீ க்குக் கீழ்).",
                "30 வயதுக்குப் பின் ஆண்டுதோறும் சர்க்கரை அல்லது HbA1c பரிசோதனை செய்யவும்.",
                "புகையிலையைத் தவிர்த்து, மதுவைக் குறைக்கவும்.",
            ],
            "hi": [
                "हफ्ते में कम से कम 150 मिनट सक्रिय रहें — तेज़ चलना भी गिना जाता है।",
                "आधी थाली सब्ज़ियों से भरें; साबुत अनाज चुनें और मिठाई, मीठे पेय व मैदा कम करें।",
                "कमर का माप स्वस्थ रखें (पुरुष 90 सेमी, महिलाएँ 80 सेमी से कम)।",
                "30 की उम्र के बाद हर साल शुगर या HbA1c जाँच कराएँ।",
                "तंबाकू से बचें और शराब सीमित करें।",
            ],
        },
        "warning_signs": {
            "en": ["Excessive thirst and frequent urination", "Unexplained weight loss", "Slow-healing wounds or blurred vision"],
            "ta": ["அதிக தாகம் மற்றும் அடிக்கடி சிறுநீர் கழித்தல்", "காரணமில்லாத எடை இழப்பு", "மெதுவாக ஆறும் புண்கள் அல்லது மங்கலான பார்வை"],
            "hi": ["बहुत प्यास और बार-बार पेशाब", "बिना कारण वज़न घटना", "घाव देर से भरना या धुंधला दिखना"],
        },
        "source_citation": "ICMR Guidelines for Management of Type 2 Diabetes; WHO Diabetes Fact Sheet",
    },
    {
        "slug": "hypertension",
        "category": "chronic",
        "approved": True,
        "keywords": ["blood pressure", "bp", "hypertension", "salt", "இரத்த அழுத்தம்", "रक्तचाप", "बीपी"],
        "disease_name": {"en": "High Blood Pressure (Hypertension)", "ta": "உயர் இரத்த அழுத்தம்", "hi": "उच्च रक्तचाप (हाई बीपी)"},
        "summary": {
            "en": "Often called a 'silent' condition because it rarely causes symptoms, yet it raises the risk of stroke, heart and kidney disease.",
            "ta": "பெரும்பாலும் அறிகுறி இல்லாத 'அமைதியான' நிலை, ஆனால் பக்கவாதம், இதய மற்றும் சிறுநீரக நோய் அபாயத்தை அதிகரிக்கும்.",
            "hi": "इसे 'साइलेंट' बीमारी कहते हैं क्योंकि लक्षण कम दिखते हैं, पर यह स्ट्रोक, हृदय और गुर्दा रोग का खतरा बढ़ाता है।",
        },
        "prevention_steps": {
            "en": [
                "Keep salt under 5 g (one teaspoon) a day; limit pickles, papads and packaged snacks.",
                "Exercise 30 minutes on most days and maintain a healthy weight.",
                "Check your blood pressure at least once a year, and more often if it is above 120/80.",
                "Manage stress, sleep well, avoid tobacco and limit alcohol.",
            ],
            "ta": [
                "தினமும் உப்பை 5 கிராமுக்குக் (ஒரு தேக்கரண்டி) கீழ் வைக்கவும்; ஊறுகாய், அப்பளம், பாக்கெட் தின்பண்டங்களைக் குறைக்கவும்.",
                "பெரும்பாலான நாட்களில் 30 நிமிடம் உடற்பயிற்சி செய்து, எடையைக் கட்டுக்குள் வைக்கவும்.",
                "ஆண்டுக்கு ஒரு முறையாவது இரத்த அழுத்தம் பரிசோதிக்கவும்; 120/80 க்கு மேல் இருந்தால் அடிக்கடி.",
                "மன அழுத்தத்தைக் குறைத்து, நன்றாகத் தூங்கி, புகையிலையைத் தவிர்த்து, மதுவைக் குறைக்கவும்.",
            ],
            "hi": [
                "रोज़ नमक 5 ग्राम (एक चम्मच) से कम रखें; अचार, पापड़ और पैकेट वाले स्नैक्स कम करें।",
                "ज़्यादातर दिन 30 मिनट व्यायाम करें और वज़न नियंत्रित रखें।",
                "साल में कम से कम एक बार बीपी जाँचें; 120/80 से ऊपर हो तो ज़्यादा बार।",
                "तनाव कम करें, अच्छी नींद लें, तंबाकू से बचें और शराब सीमित करें।",
            ],
        },
        "warning_signs": {
            "en": ["Sudden severe headache", "Chest pain or breathlessness", "Weakness on one side of the body or slurred speech"],
            "ta": ["திடீர் கடுமையான தலைவலி", "மார்பு வலி அல்லது மூச்சுத் திணறல்", "உடலின் ஒரு பக்கம் பலவீனம் அல்லது குழறிய பேச்சு"],
            "hi": ["अचानक तेज़ सिरदर्द", "सीने में दर्द या साँस फूलना", "शरीर के एक तरफ कमज़ोरी या लड़खड़ाती बोली"],
        },
        "source_citation": "India Hypertension Control Initiative (IHCI); WHO Hypertension Fact Sheet",
    },
    {
        "slug": "typhoid",
        "category": "infectious",
        "approved": False,
        "keywords": ["typhoid", "contaminated water", "food safety", "டைபாய்டு", "टाइफाइड"],
        "disease_name": {"en": "Typhoid Fever", "ta": "டைபாய்டு காய்ச்சல்", "hi": "टाइफाइड बुखार"},
        "summary": {
            "en": "A bacterial infection spread through contaminated food and water, causing prolonged fever.",
            "ta": "மாசுபட்ட உணவு மற்றும் நீர் மூலம் பரவும் பாக்டீரியா தொற்று; நீண்ட நாள் காய்ச்சலை ஏற்படுத்தும்.",
            "hi": "दूषित भोजन और पानी से फैलने वाला बैक्टीरियल संक्रमण, जिसमें लंबे समय तक बुखार रहता है।",
        },
        "prevention_steps": {
            "en": [
                "Drink boiled or properly purified water.",
                "Eat freshly cooked hot food; avoid raw salads and cut fruit from street vendors.",
                "Wash hands with soap after using the toilet and before handling food.",
                "Ask your doctor about the typhoid conjugate vaccine before travel or if you live in a high-risk area.",
            ],
            "ta": [
                "காய்ச்சிய அல்லது சுத்திகரிக்கப்பட்ட நீரை மட்டும் குடிக்கவும்.",
                "புதிதாகச் சமைத்த சூடான உணவை உண்ணவும்; தெருவில் விற்கப்படும் பச்சை சாலட், வெட்டிய பழங்களைத் தவிர்க்கவும்.",
                "கழிவறை பயன்படுத்திய பின்பும் உணவு தொடும் முன்பும் சோப்பால் கை கழுவவும்.",
                "பயணத்திற்கு முன் டைபாய்டு தடுப்பூசி பற்றி மருத்துவரிடம் கேளுங்கள்.",
            ],
            "hi": [
                "उबला या ठीक से साफ़ किया हुआ पानी पिएँ।",
                "ताज़ा पका गरम खाना खाएँ; ठेले के कच्चे सलाद और कटे फल से बचें।",
                "शौचालय के बाद और खाना छूने से पहले साबुन से हाथ धोएँ।",
                "यात्रा से पहले टाइफाइड टीके के बारे में डॉक्टर से पूछें।",
            ],
        },
        "warning_signs": {
            "en": ["Fever lasting more than 3 days", "Severe abdominal pain"],
            "ta": ["3 நாட்களுக்கு மேல் நீடிக்கும் காய்ச்சல்", "கடுமையான வயிற்று வலி"],
            "hi": ["3 दिन से ज़्यादा बुखार", "तेज़ पेट दर्द"],
        },
        "source_citation": "WHO Typhoid Fact Sheet",
    },
    {
        "slug": "heat-stroke",
        "category": "seasonal",
        "approved": False,
        "keywords": ["heat", "summer", "dehydration", "sunstroke", "வெப்பம்", "லூ", "लू", "गर्मी"],
        "disease_name": {"en": "Heat Stroke & Heat Exhaustion", "ta": "வெப்பத் தாக்கம்", "hi": "लू और हीट स्ट्रोक"},
        "summary": {
            "en": "Dangerous overheating of the body during hot weather, especially for outdoor workers, children and older adults.",
            "ta": "கோடையில் உடல் அதிகமாகச் சூடாவது; வெளிப்புறப் பணியாளர்கள், குழந்தைகள், முதியோருக்கு அபாயம் அதிகம்.",
            "hi": "गर्म मौसम में शरीर का खतरनाक रूप से गरम होना, खासकर बाहर काम करने वालों, बच्चों और बुज़ुर्गों के लिए।",
        },
        "prevention_steps": {
            "en": [
                "Drink water regularly even if not thirsty; use ORS, buttermilk or lemon water.",
                "Avoid going out between 12 noon and 3 pm; wear light, loose cotton clothes and a hat.",
                "Never leave children or the elderly in parked vehicles.",
            ],
            "ta": [
                "தாகம் இல்லாவிட்டாலும் தொடர்ந்து நீர் அருந்தவும்; ORS, மோர், எலுமிச்சை நீர் பயன்படுத்தவும்.",
                "மதியம் 12 முதல் 3 மணி வரை வெளியே செல்வதைத் தவிர்க்கவும்; தளர்வான பருத்தி ஆடை, தொப்பி அணியவும்.",
                "நிறுத்தப்பட்ட வாகனங்களில் குழந்தைகளையோ முதியோரையோ விட்டுச் செல்லாதீர்கள்.",
            ],
            "hi": [
                "प्यास न लगे तब भी पानी पीते रहें; ORS, छाछ या नींबू पानी लें।",
                "दोपहर 12 से 3 बजे तक बाहर निकलने से बचें; हल्के ढीले सूती कपड़े और टोपी पहनें।",
                "खड़ी गाड़ी में बच्चों या बुज़ुर्गों को कभी न छोड़ें।",
            ],
        },
        "warning_signs": {
            "en": ["Confusion or fainting", "Hot dry skin with no sweating", "Body temperature above 40 °C"],
            "ta": ["குழப்பம் அல்லது மயக்கம்", "வியர்வையில்லாத சூடான உலர்ந்த தோல்", "40 °C க்கு மேல் உடல் வெப்பநிலை"],
            "hi": ["भ्रम या बेहोशी", "पसीना न आना और त्वचा गरम-सूखी होना", "शरीर का तापमान 40 °C से ऊपर"],
        },
        "source_citation": "NDMA Heat Wave Guidelines; NCDC Heat-Related Illness advisory",
    },
]


def seed_feature_data(db: Session) -> None:
    """Adds MediBridge demo content without touching existing data. Safe to run on every start-up."""
    doc_user = db.query(User).filter(User.email == "doctor.verified@unifiedcare.example").first()
    doctor = db.query(Doctor).filter(Doctor.user_id == doc_user.id).first() if doc_user else None
    now = datetime.now(timezone.utc)

    existing_slugs = {s for (s,) in db.query(DiseasePreventionGuide.slug).all()}
    for g in GUIDES:
        if g["slug"] in existing_slugs:
            continue
        approved = g["approved"] and doctor is not None
        db.add(
            DiseasePreventionGuide(
                slug=g["slug"],
                category=g["category"],
                disease_name=g["disease_name"],
                summary=g["summary"],
                prevention_steps=g["prevention_steps"],
                warning_signs=g["warning_signs"],
                keywords=g["keywords"],
                source_citation=g["source_citation"],
                status="approved" if approved else "pending_review",
                author_doctor_id=doctor.id if doctor else None,
                approved_by_doctor_id=doctor.id if approved else None,
                approved_at=now if approved else None,
            )
        )

    # Doctor-authored medicine details on the demo prescription
    demo_items = (
        db.query(PrescriptionItem)
        .join(Prescription, PrescriptionItem.prescription_id == Prescription.id)
        .filter(Prescription.is_demo.is_(True), PrescriptionItem.medication_name == "Amlodipine (DEMO)", PrescriptionItem.purpose.is_(None))
        .all()
    )
    for item in demo_items:
        item.purpose = "Lowers blood pressure to protect the heart, brain and kidneys."
        item.food_timing = "after_food"
        item.timing_slots = ["morning"]
        item.side_effects = "Ankle swelling, flushing, mild headache or dizziness in the first weeks."
        item.precautions = "Stand up slowly. Do not stop suddenly. Tell your doctor if ankle swelling is troublesome."

    # Symptom tracker demo history for the primary demo patient
    patient_user = db.query(User).filter(User.email == "patient.demo@unifiedcare.example").first()
    patient = db.query(Patient).filter(Patient.user_id == patient_user.id).first() if patient_user else None
    if patient and patient.is_demo and not db.query(SymptomLog).filter(SymptomLog.patient_id == patient.id).first():
        db.add_all([
            SymptomLog(
                patient_id=patient.id,
                symptom="Headache",
                severity=3,
                notes="Mild, in the evening after work (DEMO).",
                triage_level="routine",
                triage_reasons=["Mild symptom with no warning signs; no doctor alert needed."],
                status="resolved",
                is_demo=True,
                created_at=now - timedelta(days=3),
            ),
            SymptomLog(
                patient_id=patient.id,
                symptom="Dizziness",
                severity=6,
                notes="Light-headed when standing up quickly (DEMO).",
                triage_level="attention",
                triage_reasons=["Severity rated 6/10 (5 or above)."],
                doctors_notified=1,
                status="open",
                is_demo=True,
                created_at=now - timedelta(hours=20),
            ),
        ])

    db.commit()
