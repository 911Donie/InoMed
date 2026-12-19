"""Built-in health knowledge for the assistant and the doctor's report review.

General, educational information on common symptoms, conditions, lab tests, medicines and healthy habits
(as found in standard patient-education material: WHO, NHS, MedlinePlus, ICMR). It never gives doses
beyond the label and always points to the patient's own doctor for decisions.

`find_topics()` matches a question (English, Tamil or Hindi names, small misspellings) to topics;
`answer()` writes a reply for the aspect asked about (symptoms, causes, treatment, diet, with food...).
"""
from __future__ import annotations

from difflib import SequenceMatcher
import re
from typing import Any

# ---------------------------------------------------------------------
# Topics
# ---------------------------------------------------------------------

T: list[dict[str, Any]] = [
    # ---------------- Symptoms ----------------
    {
        "id": "fever", "kind": "symptom", "name": "Fever", "specialty": "general_medicine",
        "aliases": ["fever", "temperature", "feverish", "high temp", "pyrexia", "காய்ச்சல்", "ஜுரம்", "बुखार", "ज्वर"],
        "overview": "A fever is a body temperature of 100.4°F (38°C) or more. It is the body's normal response to an infection and usually settles in 2–3 days.",
        "causes": ["Viral infections such as cold, flu or COVID-19 (most common)", "Throat, ear, chest or urine infections", "Dengue, malaria or typhoid, especially in the monsoon", "Heat exhaustion, or a reaction after a vaccine"],
        "self_care": ["Rest and drink plenty of fluids — water, ORS, soups, tender coconut water", "Wear light clothes and sponge with lukewarm (not cold) water", "Paracetamol can lower the temperature; follow the label or your doctor's dose", "Check your temperature every 4–6 hours and note it down"],
        "red_flags": ["Fever above 103°F (39.4°C), or lasting more than 3 days", "Severe headache with a stiff neck, confusion or fits", "Rash, bleeding gums or black stools (possible dengue)", "Breathlessness, chest pain, or passing very little urine"],
    },
    {
        "id": "headache", "kind": "symptom", "name": "Headache", "specialty": "general_medicine",
        "aliases": ["headache", "head ache", "head pain", "head is paining", "தலைவலி", "சிர வலி", "सिरदर्द", "सर दर्द", "सिर दर्द"],
        "overview": "Most headaches are tension-type headaches or migraines and are not dangerous. They are often triggered by stress, poor sleep, skipped meals, dehydration or screen strain.",
        "causes": ["Tension and stress, tight neck and shoulder muscles", "Not drinking enough water, or skipping meals", "Too little sleep, long screen time or eye strain", "Migraine, sinus congestion, fever, or too much caffeine"],
        "self_care": ["Drink a large glass of water and eat something if you skipped a meal", "Rest in a quiet, dim room; a cool cloth on the forehead can help", "Gently stretch your neck and shoulders and take screen breaks", "Paracetamol can help; avoid taking painkillers more than 2–3 days a week"],
        "red_flags": ["A sudden, very severe headache ('worst ever')", "Headache with fever and a stiff neck, or with a rash", "Weakness, numbness, slurred speech, blurred or double vision", "Headache after a head injury, or one that wakes you from sleep and keeps getting worse"],
    },
    {
        "id": "cough", "kind": "symptom", "name": "Cough", "specialty": "pulmonology",
        "aliases": ["cough", "coughing", "dry cough", "wet cough", "phlegm", "sputum", "இருமல்", "खांसी", "खाँसी"],
        "overview": "A cough clears the airways. Most coughs after a cold settle within 3 weeks. A cough lasting longer needs a check-up.",
        "causes": ["Cold, flu or other viral infections", "Allergies, dust or smoke, post-nasal drip", "Asthma or acid reflux", "Chest infections, or tuberculosis if it lasts more than 2 weeks with fever or weight loss"],
        "self_care": ["Warm fluids — honey in warm water (not for babies under 1 year), ginger tea, soups", "Steam inhalation and staying away from smoke and dust", "Sleep with your head slightly raised", "Avoid smoking"],
        "red_flags": ["Coughing up blood", "Breathlessness, wheezing or chest pain", "Cough lasting more than 2–3 weeks, or with weight loss and night sweats", "High fever with the cough"],
    },
    {
        "id": "sore_throat", "kind": "symptom", "name": "Sore throat", "specialty": "ent",
        "aliases": ["sore throat", "throat pain", "throat infection", "pain while swallowing", "pharyngitis", "tonsil", "tonsillitis", "தொண்டை வலி", "गले में दर्द", "गला खराब"],
        "overview": "A sore throat is usually caused by a virus and gets better on its own within a week. Some, like strep throat, are bacterial and need a doctor's treatment.",
        "causes": ["Viral infections (cold, flu) — most common", "Bacterial infection (strep throat, tonsillitis)", "Dry air, shouting, smoking or acid reflux"],
        "self_care": ["Gargle with warm salt water 3–4 times a day", "Warm drinks, honey and lemon, soft foods", "Rest your voice and drink plenty of fluids", "Paracetamol can ease the pain"],
        "red_flags": ["Difficulty breathing or swallowing saliva, or drooling", "Unable to open the mouth fully, or a swelling on one side of the throat", "High fever with white patches on the tonsils", "Sore throat lasting more than a week"],
        "diet": ["Warm soups, porridge, khichdi, idli, curd rice", "Avoid very spicy, fried or very cold foods until it settles"],
    },
    {
        "id": "cold", "kind": "condition", "name": "Common cold", "specialty": "general_medicine",
        "aliases": ["common cold", "cold", "runny nose", "blocked nose", "stuffy nose", "sneezing", "catarrh", "சளி", "ஜலதோஷம்", "जुकाम", "सर्दी", "नज़ला"],
        "overview": "A mild viral infection of the nose and throat. It spreads through droplets and hands, and usually settles in 7–10 days.",
        "symptoms": ["Runny or blocked nose and sneezing", "Sore throat and mild cough", "Mild fever, body ache and tiredness"],
        "causes": ["Rhinoviruses and other respiratory viruses"],
        "treatment": ["Antibiotics do not help a cold — it is viral", "Rest, fluids, steam inhalation and saline nose drops", "Paracetamol for fever or body ache"],
        "prevention": ["Wash hands often with soap", "Cover coughs and sneezes", "Avoid touching your eyes, nose and mouth"],
        "red_flags": ["Breathlessness or wheezing", "Fever above 102°F or lasting more than 3 days", "Symptoms lasting more than 10 days, or ear or sinus pain"],
        "contagious": "Yes — it spreads most in the first 2–3 days. Wash hands and cover your coughs.",
    },
    {
        "id": "body_pain", "kind": "symptom", "name": "Body ache", "specialty": "general_medicine",
        "aliases": ["body pain", "body ache", "bodyache", "muscle pain", "myalgia", "உடல் வலி", "बदन दर्द", "शरीर में दर्द"],
        "overview": "Aching muscles are common with viral fevers, after unusual exercise, or with poor sleep and stress.",
        "causes": ["Viral fever, flu, dengue or chikungunya", "Over-exertion or a new exercise", "Low vitamin D, dehydration, poor sleep"],
        "self_care": ["Rest, fluids and a warm bath", "Gentle stretching", "Paracetamol for pain"],
        "red_flags": ["Severe pain with fever and rash, or pain behind the eyes (possible dengue)", "Muscle pain with dark urine or weakness", "Pain lasting more than a week"],
    },
    {
        "id": "fatigue", "kind": "symptom", "name": "Tiredness (fatigue)", "specialty": "general_medicine",
        "aliases": ["tired", "tiredness", "fatigue", "weakness", "weak", "exhausted", "no energy", "low energy", "lethargy", "சோர்வு", "களைப்பு", "थकान", "कमजोरी", "कमज़ोरी"],
        "overview": "Feeling tired most days is common and usually linked to sleep, stress or diet. When it lasts for weeks, simple blood tests can find treatable causes.",
        "causes": ["Too little or poor-quality sleep, stress, low mood", "Anaemia (low haemoglobin), low vitamin B12 or D", "Thyroid problems, diabetes", "Recovering from an infection, or side effects of some medicines"],
        "self_care": ["Keep a regular sleep time and aim for 7–8 hours", "Eat regular, balanced meals; include iron-rich foods (greens, dals, jaggery, meat or eggs)", "A short daily walk often improves energy", "Limit late-night screens and caffeine after 4 pm"],
        "red_flags": ["Tiredness with weight loss, fever or night sweats", "Breathlessness, chest pain or fainting", "Feeling hopeless or low for more than 2 weeks"],
        "tests": ["Complete blood count (CBC)", "Thyroid (TSH)", "Blood sugar / HbA1c", "Vitamin B12 and D"],
    },
    {
        "id": "insomnia", "kind": "symptom", "name": "Trouble sleeping", "specialty": "general_medicine",
        "aliases": ["insomnia", "can't sleep", "cant sleep", "cannot sleep", "no sleep", "sleepless", "trouble sleeping", "sleep problem", "தூக்கமின்மை", "தூக்கம் வரவில்லை", "नींद नहीं", "अनिद्रा"],
        "overview": "Short spells of poor sleep are common with stress. Good sleep habits fix most cases; sleeping pills are rarely the first answer.",
        "causes": ["Stress, worry or low mood", "Screens, tea/coffee or heavy meals late in the evening", "Irregular sleep times, daytime naps", "Pain, frequent urination at night, snoring or sleep apnoea"],
        "self_care": ["Go to bed and get up at the same time every day", "No screens for 30–60 minutes before bed; keep the room dark and cool", "Avoid tea, coffee and cola after 3–4 pm, and late heavy meals", "If you can't sleep in 20 minutes, get up, do something calm, and return when sleepy"],
        "red_flags": ["Loud snoring with pauses in breathing, or daytime sleepiness while driving", "Low mood, anxiety or thoughts of self-harm", "Poor sleep lasting more than 3–4 weeks"],
    },
    {
        "id": "acidity", "kind": "condition", "name": "Acidity / gastritis", "specialty": "gastroenterology",
        "aliases": ["acidity", "acid reflux", "heartburn", "gastritis", "gas", "indigestion", "bloating", "burning in stomach", "gerd", "அமிலத்தன்மை", "நெஞ்செரிச்சல்", "எதுக்களித்தல்", "एसिडिटी", "गैस", "सीने में जलन", "अपच"],
        "overview": "Acidity is a burning feeling in the upper stomach or chest when stomach acid irritates the stomach lining or rises into the food pipe.",
        "symptoms": ["Burning in the chest or upper stomach, often after meals", "Sour taste, belching, bloating", "Nausea, feeling full quickly"],
        "causes": ["Spicy, oily or late meals; long gaps between meals", "Tea/coffee, smoking, alcohol", "Painkillers like ibuprofen or aspirin", "Stress, being overweight, H. pylori infection"],
        "treatment": ["Antacids or acid-reducing medicines (like pantoprazole) as advised by your doctor", "Treating H. pylori if a test shows it"],
        "self_care": ["Eat smaller meals on time; don't lie down for 2–3 hours after eating", "Cut down spicy, fried food, tea, coffee and alcohol", "Raise the head of the bed if symptoms come at night"],
        "red_flags": ["Black or bloody stools, or vomiting blood", "Difficulty swallowing, weight loss", "Chest pain with sweating or breathlessness — this may be the heart: call 108"],
        "diet": ["Good: banana, papaya, oats, curd, buttermilk, boiled vegetables, coconut water", "Limit: chilli, fried snacks, citrus on an empty stomach, tea/coffee, fizzy drinks"],
    },
    {
        "id": "diarrhoea", "kind": "condition", "name": "Diarrhoea (loose motions)", "specialty": "gastroenterology",
        "aliases": ["diarrhea", "diarrhoea", "loose motion", "loose motions", "loose stools", "watery stools", "food poisoning", "வயிற்றுப்போக்கு", "दस्त", "लूज मोशन"],
        "overview": "Loose, watery stools three or more times a day, usually from a gut infection or contaminated food or water. Most cases settle in 2–3 days. The main danger is dehydration.",
        "symptoms": ["Frequent loose or watery stools", "Stomach cramps, nausea, sometimes fever"],
        "causes": ["Viral or bacterial gut infections", "Contaminated food or water", "Some antibiotics"],
        "treatment": ["ORS after every loose stool is the key treatment", "Zinc tablets are advised for children", "Antibiotics only when a doctor finds a bacterial cause"],
        "self_care": ["Sip ORS often; also rice water, buttermilk, tender coconut water", "Eat light food — rice, curd, banana, khichdi, toast", "Wash hands with soap after the toilet and before eating"],
        "red_flags": ["Signs of dehydration: very little urine, dizziness, dry mouth, sunken eyes", "Blood in stools or high fever", "Lasting more than 2 days, or in infants and the elderly"],
        "prevention": ["Drink boiled or purified water", "Eat freshly cooked food; wash fruits and vegetables", "Hand-washing with soap"],
        "diet": ["ORS, rice kanji, curd rice, banana, khichdi, idli", "Avoid milk (if it worsens), fried and spicy food, fruit juices with added sugar"],
    },
    {
        "id": "vomiting", "kind": "symptom", "name": "Vomiting / nausea", "specialty": "gastroenterology",
        "aliases": ["vomit", "vomiting", "nausea", "nauseous", "throwing up", "feel like vomiting", "வாந்தி", "குமட்டல்", "उल्टी", "जी मिचलाना", "मतली"],
        "overview": "Vomiting is most often from a stomach infection, food poisoning, motion sickness or acidity, and settles in a day.",
        "causes": ["Stomach infection or food poisoning", "Acidity, motion sickness, pregnancy", "Migraine, some medicines"],
        "self_care": ["Rest the stomach for an hour, then sip small amounts of ORS or water every few minutes", "Once it settles, try dry toast, rice or banana", "Avoid oily and spicy food for a day"],
        "red_flags": ["Unable to keep any fluids down for 12 hours, or signs of dehydration", "Blood or 'coffee-ground' material in the vomit", "Severe stomach pain, a head injury, or vomiting with a severe headache"],
    },
    {
        "id": "constipation", "kind": "symptom", "name": "Constipation", "specialty": "gastroenterology",
        "aliases": ["constipation", "constipated", "hard stools", "no motion", "மலச்சிக்கல்", "कब्ज"],
        "overview": "Passing stools less than three times a week, or hard, painful stools. It usually improves with more fibre, fluids and activity.",
        "causes": ["Low fibre diet, not enough water", "Inactivity, ignoring the urge", "Some medicines (iron, some painkillers), pregnancy, thyroid problems"],
        "self_care": ["Drink 8–10 glasses of water a day", "Eat fibre: fruits (papaya, guava), vegetables, whole grains, dals", "Walk daily and keep a regular toilet time"],
        "red_flags": ["Blood in stools or black stools", "Weight loss, or a recent lasting change in bowel habit (over 40)", "Severe pain or a swollen stomach with vomiting"],
    },
    {
        "id": "dizziness", "kind": "symptom", "name": "Dizziness", "specialty": "general_medicine",
        "aliases": ["dizzy", "dizziness", "giddiness", "giddy", "vertigo", "light headed", "lightheaded", "தலைச்சுற்றல்", "மயக்கம்", "चक्कर"],
        "overview": "Feeling light-headed or as if the room is spinning. Common causes are dehydration, standing up quickly, low sugar or an inner-ear problem.",
        "causes": ["Dehydration, skipping meals, low blood sugar", "Standing up too fast, low blood pressure, some BP medicines", "Inner-ear problems (vertigo), anaemia"],
        "self_care": ["Sit or lie down at once until it passes", "Drink water and eat something", "Stand up slowly, especially from bed"],
        "red_flags": ["Fainting, chest pain or a racing heartbeat", "Weakness on one side, slurred speech or a drooping face — call 108", "Severe headache or double vision"],
    },
    {
        "id": "back_pain", "kind": "symptom", "name": "Back pain", "specialty": "orthopedics",
        "aliases": ["back pain", "backache", "lower back pain", "low back pain", "முதுகு வலி", "கழுத்து வலி", "neck pain", "कमर दर्द", "पीठ दर्द", "गर्दन दर्द"],
        "overview": "Most back and neck pain comes from strained muscles or posture and improves within a few weeks while staying gently active.",
        "causes": ["Poor posture, long sitting, lifting wrongly", "Muscle strain, lack of exercise, weight gain", "Disc problems (sciatica), arthritis"],
        "self_care": ["Keep moving gently — bed rest makes it slower to heal", "Warm compress, good posture, a break from sitting every 30–45 minutes", "Simple stretches; paracetamol for pain"],
        "red_flags": ["Weakness or numbness in the legs", "Loss of bladder or bowel control, or numbness around the private parts — emergency", "Pain with fever, weight loss, or after a fall"],
    },
    {
        "id": "rash", "kind": "symptom", "name": "Skin rash / itching", "specialty": "dermatology",
        "aliases": ["rash", "itching", "itchy", "hives", "urticaria", "skin allergy", "eczema", "அரிப்பு", "தடிப்பு", "खुजली", "चकत्ते", "दाने"],
        "overview": "Rashes and itching are commonly caused by allergies, dry skin, heat, fungal infections or insect bites.",
        "causes": ["Allergy to food, medicines, soaps or plants", "Heat rash, sweat, fungal infection in skin folds", "Dry skin, eczema, insect bites; viral fevers"],
        "self_care": ["Avoid scratching; use mild soap and a fragrance-free moisturiser", "Wear loose cotton clothes; keep skin folds dry", "A cool compress eases itching; an antihistamine like cetirizine may help"],
        "red_flags": ["Swelling of the lips, face or tongue, or difficulty breathing — emergency", "Rash after starting a new medicine", "Rash with fever, blisters, or spots that don't fade when pressed"],
    },
    {
        "id": "stomach_pain", "kind": "symptom", "name": "Stomach pain", "specialty": "gastroenterology",
        "aliases": ["stomach pain", "stomach ache", "abdominal pain", "tummy pain", "belly pain", "வயிற்று வலி", "पेट दर्द"],
        "overview": "Stomach pain is often from gas, acidity, indigestion or a stomach infection, and settles in a day or two.",
        "causes": ["Gas, acidity, indigestion, constipation", "Stomach infection or food poisoning", "Menstrual cramps; kidney stones, appendicitis or gallstones (less common)"],
        "self_care": ["Rest, sip warm water, eat light meals", "Avoid spicy, oily food and alcohol", "A warm compress for cramps"],
        "red_flags": ["Severe pain, or pain that moves to the lower right side", "Pain with vomiting, fever, a hard swollen belly, or blood in stools/vomit", "Pain in pregnancy"],
    },
    # ---------------- Conditions ----------------
    {
        "id": "diabetes", "kind": "condition", "name": "Type 2 diabetes", "specialty": "endocrinology",
        "aliases": ["diabetes", "diabetic", "sugar", "high sugar", "blood sugar", "sugar problem", "madhumeh", "நீரிழிவு", "சர்க்கரை நோய்", "मधुमेह", "डायबिटीज", "शुगर"],
        "overview": "A long-term condition in which the body doesn't use insulin well, so blood sugar stays high. Over years, high sugar can damage the eyes, kidneys, nerves, heart and feet. Good control prevents most problems.",
        "symptoms": ["Often none early on", "Thirst, passing urine often, tiredness", "Slow-healing wounds, blurred vision, tingling feet"],
        "causes": ["Family history, being overweight (especially around the waist)", "Inactivity and diets high in refined carbs and sugar", "Age over 30–35 (earlier in South Asians)"],
        "tests": ["Fasting blood sugar (diabetes ≥126 mg/dL)", "HbA1c (diabetes ≥6.5%, prediabetes 5.7–6.4%)", "Post-meal sugar (diabetes ≥200 mg/dL)"],
        "treatment": ["Diet, activity and weight loss are the foundation", "Medicines such as metformin, and insulin when needed — only as your doctor prescribes", "Regular checks: HbA1c every 3–6 months, eyes, kidneys and feet yearly"],
        "self_care": ["Walk 30 minutes a day, most days", "Half the plate vegetables, a quarter protein, a quarter whole grains", "Check your feet daily; never miss medicines"],
        "prevention": ["Keep a healthy weight and waist (under 90 cm men, 80 cm women)", "Be active 150 minutes a week", "Cut sugary drinks, sweets and refined flour"],
        "red_flags": ["Very high sugar (over 300) with vomiting, drowsiness or fast breathing", "Low sugar: sweating, shaking, confusion — take sugar at once", "A foot wound that isn't healing"],
        "diet": ["Good: vegetables, dals, millets (ragi, jowar), brown rice in small portions, eggs, fish, nuts", "Limit: sweets, sugary drinks, white rice and maida in large portions, fruit juices, fried snacks"],
    },
    {
        "id": "hypertension", "kind": "condition", "name": "High blood pressure (hypertension)", "specialty": "cardiology",
        "aliases": ["hypertension", "high bp", "high blood pressure", "blood pressure", "bp", "இரத்த அழுத்தம்", "உயர் இரத்த அழுத்தம்", "ரத்த அழுத்தம்", "बीपी", "उच्च रक्तचाप", "हाई बीपी", "रक्तचाप"],
        "overview": "Blood pressure that stays at 140/90 mmHg or higher. It rarely causes symptoms but raises the risk of stroke, heart attack and kidney damage, so it is called a 'silent killer'. It is very treatable.",
        "symptoms": ["Usually none", "Sometimes headache, dizziness or nosebleeds when very high"],
        "causes": ["Too much salt, being overweight, inactivity", "Stress, alcohol, smoking", "Family history, age, kidney disease"],
        "tests": ["BP readings on 2–3 different days (normal is below 120/80)", "Kidney function, cholesterol, blood sugar, ECG"],
        "treatment": ["Lifestyle change for everyone", "BP medicines (like amlodipine or telmisartan) as prescribed — usually long-term; don't stop when readings become normal"],
        "self_care": ["Less than 1 teaspoon of salt a day; avoid pickles, papad, chips", "Walk 30 minutes daily; keep a healthy weight", "Check BP at home and keep a record for your doctor"],
        "prevention": ["Low-salt diet, regular exercise, no smoking, limited alcohol", "Check BP at least once a year after 30"],
        "red_flags": ["BP above 180/120 with headache, chest pain, breathlessness or confusion — emergency", "Weakness on one side or slurred speech — call 108"],
        "diet": ["Good: fruits, vegetables, dals, low-fat curd, nuts, whole grains", "Limit: salt, pickles, papad, processed and fried food, alcohol"],
    },
    {
        "id": "anaemia", "kind": "condition", "name": "Anaemia (low haemoglobin)", "specialty": "general_medicine",
        "aliases": ["anemia", "anaemia", "low hemoglobin", "low haemoglobin", "low hb", "iron deficiency", "ரத்தசோகை", "இரத்த சோகை", "खून की कमी", "एनीमिया"],
        "overview": "Anaemia means too little haemoglobin to carry oxygen in the blood. In India it is most often due to low iron, and is common in women, children and during pregnancy.",
        "symptoms": ["Tiredness, weakness, breathlessness on exertion", "Pale skin, eyelids and nails", "Dizziness, headache, cold hands and feet, hair fall"],
        "causes": ["Low iron in the diet, heavy periods, pregnancy", "Low vitamin B12 or folate", "Worm infections, piles or other blood loss, chronic illness"],
        "tests": ["Haemoglobin (low: under 13 g/dL men, 12 g/dL women)", "Iron studies (ferritin), B12 and folate, peripheral smear"],
        "treatment": ["Iron tablets or injections as prescribed; B12 if low", "Treating the cause (worms, heavy periods, blood loss)"],
        "self_care": ["Eat iron-rich foods with vitamin C (lemon, amla, orange) to absorb more iron", "Avoid tea or coffee within an hour of meals"],
        "diet": ["Good: green leafy vegetables, dals, rajma, chana, jaggery, dates, ragi, eggs, meat, fish", "Take with lemon or amla; avoid tea/coffee with meals"],
        "red_flags": ["Breathlessness at rest, chest pain or fainting", "Black stools or heavy bleeding"],
    },
    {
        "id": "hypothyroidism", "kind": "condition", "name": "Hypothyroidism (underactive thyroid)", "specialty": "endocrinology",
        "aliases": ["hypothyroidism", "thyroid", "underactive thyroid", "low thyroid", "high tsh", "தைராய்டு", "थायराइड"],
        "overview": "The thyroid gland makes too little hormone, slowing the body down. It is common, especially in women, and easily treated with a daily tablet.",
        "symptoms": ["Tiredness, weight gain, feeling cold", "Dry skin, hair fall, constipation", "Low mood, heavy or irregular periods"],
        "causes": ["Autoimmune thyroiditis (Hashimoto's) — most common", "Iodine deficiency, after thyroid treatment or surgery"],
        "tests": ["TSH (high in hypothyroidism; normal about 0.4–4.5 mIU/L)", "Free T4"],
        "treatment": ["Levothyroxine (thyroxine) tablet daily, on an empty stomach, 30–60 minutes before breakfast", "TSH re-check 6–8 weeks after any dose change"],
        "red_flags": ["Extreme drowsiness or confusion", "Swelling in the neck with difficulty swallowing or breathing"],
    },
    {
        "id": "hyperthyroidism", "kind": "condition", "name": "Hyperthyroidism (overactive thyroid)", "specialty": "endocrinology",
        "aliases": ["hyperthyroidism", "overactive thyroid", "low tsh", "graves"],
        "overview": "The thyroid makes too much hormone, speeding the body up.",
        "symptoms": ["Weight loss despite eating well, racing heartbeat", "Tremors, sweating, feeling hot, anxiety", "Loose stools, poor sleep, bulging eyes (Graves' disease)"],
        "tests": ["TSH (low) with high free T4/T3", "Thyroid antibodies or scan"],
        "treatment": ["Anti-thyroid tablets, radioactive iodine or surgery, chosen by an endocrinologist"],
        "red_flags": ["Very fast heartbeat, high fever and confusion — emergency"],
    },
    {
        "id": "high_cholesterol", "kind": "condition", "name": "High cholesterol", "specialty": "cardiology",
        "aliases": ["cholesterol", "high cholesterol", "ldl", "triglycerides", "lipid", "dyslipidemia", "கொழுப்பு", "கொலஸ்ட்ரால்", "कोलेस्ट्रॉल"],
        "overview": "Too much LDL ('bad') cholesterol or triglycerides in the blood builds up in the arteries and raises the risk of heart attack and stroke. It has no symptoms — only a blood test shows it.",
        "symptoms": ["Usually none"],
        "causes": ["Diets high in fried food, ghee/vanaspati, red meat, sweets", "Inactivity, being overweight, diabetes, hypothyroidism, family history"],
        "tests": ["Lipid profile (fasting 9–12 hours): LDL ideally under 100 mg/dL, triglycerides under 150, HDL above 40 (men) / 50 (women)"],
        "treatment": ["Diet and exercise first", "Statins (like atorvastatin) when your doctor advises, based on your overall heart risk"],
        "diet": ["Good: oats, dals, vegetables, fruits, nuts, fish, mustard/groundnut oil in moderation", "Limit: fried food, vanaspati, ghee, butter, bakery items, red meat, sweets"],
        "prevention": ["Exercise 150 minutes a week, healthy weight, no smoking", "Lipid profile every 5 years from age 20, yearly if raised"],
    },
    {
        "id": "dengue", "kind": "condition", "name": "Dengue", "specialty": "general_medicine",
        "aliases": ["dengue", "dengue fever", "டெங்கு", "डेंगू"],
        "overview": "A viral fever spread by Aedes mosquitoes that bite in the daytime. Most people recover in a week, but a few develop a severe form with bleeding or a drop in blood pressure, usually as the fever comes down (days 3–7).",
        "symptoms": ["Sudden high fever, severe headache and pain behind the eyes", "Severe body and joint pain, rash", "Nausea, vomiting, tiredness"],
        "tests": ["NS1 antigen (first 5 days) or dengue IgM", "Platelet count and haematocrit, repeated as advised"],
        "treatment": ["No specific antiviral — rest and plenty of fluids", "Paracetamol for fever only; avoid ibuprofen, aspirin and other painkillers (bleeding risk)", "Platelet checks as the doctor advises"],
        "red_flags": ["Severe stomach pain, persistent vomiting", "Bleeding gums or nose, black stools, red spots", "Drowsiness, restlessness, cold clammy skin — go to hospital at once"],
        "prevention": ["Empty and cover water containers weekly; no stagnant water", "Full sleeves, mosquito repellent and nets, even in the daytime"],
        "contagious": "Not from person to person — only through mosquito bites.",
        "diet": [
            "Plenty of fluids: ORS, coconut water, soups, buttermilk, fresh juice — enough to pass urine every 4–6 hours",
            "Light, soft home food: idli, rice kanji, khichdi, dal, curd rice",
            "Fruits such as papaya, pomegranate, kiwi and oranges are fine — but no food raises platelets quickly; fluids, rest and monitoring matter most",
            "Avoid oily or spicy food, alcohol, and any painkiller other than paracetamol",
        ],
        "self_care": [
            "Rest fully and keep drinking fluids through the day",
            "Paracetamol for fever only, as your doctor advises",
            "Get the platelet count repeated when your doctor asks — the risky days are when the fever settles",
        ],
    },
    {
        "id": "typhoid", "kind": "condition", "name": "Typhoid", "specialty": "general_medicine",
        "aliases": ["typhoid", "enteric fever", "டைபாய்டு", "टाइफाइड", "मियादी बुखार"],
        "overview": "A bacterial infection (Salmonella Typhi) spread through contaminated food and water. It causes a fever that rises over several days and needs antibiotics.",
        "symptoms": ["Fever rising step by step over days", "Headache, weakness, stomach pain, loss of appetite", "Constipation or diarrhoea"],
        "tests": ["Blood culture (best in the first week)", "The Widal test alone is unreliable"],
        "treatment": ["Antibiotics prescribed by a doctor — complete the full course even when you feel better"],
        "prevention": ["Safe drinking water, hand-washing, freshly cooked food", "Typhoid vaccine"],
        "red_flags": ["Severe stomach pain, bleeding in stools, confusion"],
    },
    {
        "id": "malaria", "kind": "condition", "name": "Malaria", "specialty": "general_medicine",
        "aliases": ["malaria", "மலேரியா", "मलेरिया"],
        "overview": "A parasite infection spread by mosquitoes, causing fever with chills that often comes and goes. It is fully treatable when caught early.",
        "symptoms": ["Fever with shivering and chills, then sweating", "Headache, body ache, vomiting"],
        "tests": ["Malaria smear or rapid antigen test"],
        "treatment": ["Anti-malarial medicines prescribed by a doctor, for the full course"],
        "prevention": ["Mosquito nets, repellents, full sleeves at dusk and night", "No stagnant water near the home"],
        "red_flags": ["Confusion, fits, yellow eyes, dark urine, breathlessness — hospital at once"],
    },
    {
        "id": "uti", "kind": "condition", "name": "Urinary tract infection (UTI)", "specialty": "urology",
        "aliases": ["uti", "urine infection", "urinary infection", "burning urine", "burning while urinating", "painful urination", "சிறுநீர் தொற்று", "पेशाब में जलन", "यूरिन इन्फेक्शन"],
        "overview": "A bacterial infection of the bladder or urinary tract, much more common in women. It is treated with a short course of antibiotics.",
        "symptoms": ["Burning or pain while passing urine", "Passing urine often and urgently", "Cloudy or smelly urine, lower stomach pain"],
        "tests": ["Urine routine and urine culture"],
        "treatment": ["Antibiotics prescribed by a doctor (finish the course)", "Plenty of water"],
        "self_care": ["Drink 2–3 litres of water a day", "Don't hold urine for long; wipe front to back"],
        "red_flags": ["Fever with chills, back or side pain, vomiting (kidney infection)", "Blood in urine, or UTI in pregnancy or in men"],
    },
    {
        "id": "asthma", "kind": "condition", "name": "Asthma", "specialty": "pulmonology",
        "aliases": ["asthma", "wheezing", "wheeze", "ஆஸ்துமா", "दमा", "अस्थमा"],
        "overview": "A long-term condition in which the airways narrow and become inflamed, causing wheezing, coughing and breathlessness. With the right inhalers most people live normally.",
        "symptoms": ["Wheezing, breathlessness, chest tightness", "Cough, especially at night or early morning"],
        "causes": ["Allergies (dust, pollen, pets), smoke, cold air, infections, exercise"],
        "treatment": ["Preventer (steroid) inhaler daily and a reliever inhaler for attacks — as prescribed", "Learn the right inhaler technique; use a spacer"],
        "self_care": ["Avoid smoke, dust and known triggers", "Carry your reliever inhaler"],
        "red_flags": ["Too breathless to speak, blue lips, reliever not helping — call 108"],
    },
    {
        "id": "migraine", "kind": "condition", "name": "Migraine", "specialty": "neurology",
        "aliases": ["migraine", "migraines", "ஒற்றைத் தலைவலி", "माइग्रेन", "अधकपारी"],
        "overview": "A recurring headache, often on one side and throbbing, with nausea and sensitivity to light and sound. Attacks last hours to 3 days.",
        "symptoms": ["Throbbing headache, often one-sided", "Nausea, vomiting, sensitivity to light and noise", "Sometimes an 'aura' (flashing lights) before the pain"],
        "causes": ["Triggers: poor sleep, skipped meals, stress, bright light, some foods, periods"],
        "treatment": ["Painkillers early in an attack; specific migraine medicines (triptans) or preventive tablets if attacks are frequent — as prescribed"],
        "self_care": ["Rest in a dark, quiet room", "Keep a headache diary to find triggers; regular sleep and meals"],
        "red_flags": ["A new, sudden, severe headache, or one with weakness, confusion or fever"],
    },
    {
        "id": "covid", "kind": "condition", "name": "COVID-19", "specialty": "general_medicine",
        "aliases": ["covid", "covid-19", "corona", "coronavirus", "கொரோனா", "कोरोना"],
        "overview": "A viral respiratory infection. Most people now have mild illness, but older adults and people with chronic illness can become seriously ill.",
        "symptoms": ["Fever, cough, sore throat, runny nose", "Tiredness, body ache, loss of taste or smell"],
        "treatment": ["Rest, fluids and paracetamol for most people", "High-risk people should contact a doctor early"],
        "prevention": ["Vaccination and boosters as advised", "Masks in crowded places when unwell; hand hygiene"],
        "red_flags": ["Breathlessness, oxygen saturation below 94%, chest pain, confusion"],
        "contagious": "Yes — stay away from others while you have fever and symptoms.",
    },
    {
        "id": "tuberculosis", "kind": "condition", "name": "Tuberculosis (TB)", "specialty": "pulmonology",
        "aliases": ["tuberculosis", "tb", "காசநோய்", "டிபி", "टीबी", "क्षय रोग"],
        "overview": "A bacterial infection, usually of the lungs. It is curable with a 6-month course of free medicines under the national TB programme.",
        "symptoms": ["Cough for more than 2 weeks, sometimes with blood", "Evening fever, night sweats, weight loss, loss of appetite"],
        "tests": ["Sputum test (CBNAAT/TrueNat), chest X-ray"],
        "treatment": ["Daily TB medicines for at least 6 months — never stop early (free under NTEP / Ni-kshay)"],
        "contagious": "Lung TB spreads through the air until treatment has been taken for a few weeks; cover coughs and keep rooms ventilated.",
    },
    {
        "id": "jaundice", "kind": "condition", "name": "Jaundice / hepatitis", "specialty": "gastroenterology",
        "aliases": ["jaundice", "hepatitis", "yellow eyes", "liver infection", "மஞ்சள் காமாலை", "पीलिया", "हेपेटाइटिस"],
        "overview": "Yellowing of the eyes and skin from a raised bilirubin level, most often due to liver inflammation (hepatitis A or E from contaminated water, or B and C through blood).",
        "symptoms": ["Yellow eyes and skin, dark urine, pale stools", "Tiredness, nausea, loss of appetite, pain under the right ribs"],
        "tests": ["Liver function tests (bilirubin, ALT, AST)", "Hepatitis viral markers, ultrasound"],
        "treatment": ["Rest, fluids and a light diet for viral hepatitis A/E", "Avoid alcohol and unnecessary medicines, including herbal remedies, until your doctor clears you"],
        "prevention": ["Safe water and food; hepatitis A and B vaccines"],
        "red_flags": ["Confusion, drowsiness, bleeding, vomiting blood, swelling of the belly — hospital at once", "Jaundice in pregnancy"],
    },
    {
        "id": "pcos", "kind": "condition", "name": "PCOS (polycystic ovary syndrome)", "specialty": "gynecology",
        "aliases": ["pcos", "pcod", "polycystic", "irregular periods", "முறையற்ற மாதவிடாய்", "अनियमित पीरियड्स"],
        "overview": "A common hormonal condition in women causing irregular periods, acne, extra hair growth and weight gain. It raises the risk of diabetes, but lifestyle changes help a lot.",
        "symptoms": ["Irregular or missed periods", "Acne, extra facial or body hair, hair thinning", "Weight gain, difficulty getting pregnant"],
        "tests": ["Pelvic ultrasound, hormone tests, blood sugar"],
        "treatment": ["Weight loss of even 5–10% improves periods", "Medicines for periods, acne or fertility as a gynaecologist advises"],
    },
    {
        "id": "kidney_disease", "kind": "condition", "name": "Kidney problems", "specialty": "nephrology",
        "aliases": ["kidney disease", "kidney problem", "ckd", "high creatinine", "kidney failure", "சிறுநீரக", "किडनी"],
        "overview": "Reduced kidney function, often from long-standing diabetes or high blood pressure. Early stages have no symptoms and are found on blood and urine tests.",
        "symptoms": ["Usually none early", "Swelling of feet or face, foamy urine, tiredness, passing less urine"],
        "tests": ["Serum creatinine and eGFR", "Urine albumin (ACR)"],
        "treatment": ["Control BP and sugar tightly; avoid painkillers like ibuprofen", "Specialist care as advised"],
    },
    {
        "id": "gout", "kind": "condition", "name": "Gout / high uric acid", "specialty": "orthopedics",
        "aliases": ["gout", "uric acid", "high uric acid", "யூரிக் அமிலம்", "यूरिक एसिड", "गठिया"],
        "overview": "Uric acid crystals build up in a joint, causing sudden, severe pain and swelling — often in the big toe.",
        "symptoms": ["Sudden, very painful, red, swollen joint (often big toe), usually at night"],
        "treatment": ["Medicines for the attack and, if attacks repeat, to lower uric acid — as prescribed"],
        "diet": ["Drink plenty of water", "Limit red meat, organ meat, seafood, alcohol (especially beer) and sugary drinks"],
    },
    {
        "id": "arthritis", "kind": "condition", "name": "Joint pain / arthritis", "specialty": "orthopedics",
        "aliases": ["arthritis", "joint pain", "knee pain", "osteoarthritis", "மூட்டு வலி", "जोड़ों का दर्द", "घुटने का दर्द"],
        "overview": "Pain and stiffness in the joints. Osteoarthritis (wear and tear, often the knees) is the most common, especially after 45.",
        "symptoms": ["Joint pain worse with activity, stiffness", "Swelling, crackling, reduced movement"],
        "treatment": ["Exercise to strengthen the muscles around the joint, weight loss, physiotherapy", "Painkillers or other treatment as prescribed"],
        "red_flags": ["A hot, red, very swollen joint with fever"],
    },
    {
        "id": "vitamin_d", "kind": "condition", "name": "Vitamin D deficiency", "specialty": "general_medicine",
        "aliases": ["vitamin d", "vit d", "vitamin d deficiency", "வைட்டமின் டி", "विटामिन डी"],
        "overview": "Very common in India despite sunshine. Low vitamin D weakens bones and can cause aches and tiredness.",
        "symptoms": ["Bone and muscle aches, tiredness, frequent infections"],
        "tests": ["25-OH vitamin D (deficient below 20 ng/mL, insufficient 20–30)"],
        "treatment": ["Vitamin D supplements in the dose your doctor advises"],
        "self_care": ["15–20 minutes of sun on arms and face a few times a week", "Eggs, fish, fortified milk"],
    },
    {
        "id": "vitamin_b12", "kind": "condition", "name": "Vitamin B12 deficiency", "specialty": "general_medicine",
        "aliases": ["vitamin b12", "b12", "vit b12", "b12 deficiency"],
        "overview": "Common in vegetarians and people on metformin or acid-reducing medicines. It can cause anaemia and nerve problems.",
        "symptoms": ["Tiredness, tingling or numbness in hands and feet", "Memory problems, mouth ulcers, pale skin"],
        "treatment": ["B12 tablets or injections as prescribed"],
        "diet": ["Milk, curd, paneer, eggs, fish, meat; fortified foods"],
    },
    {
        "id": "heart_attack", "kind": "condition", "name": "Heart attack warning signs", "specialty": "cardiology",
        "aliases": ["heart attack", "cardiac arrest", "angina", "மாரடைப்பு", "दिल का दौरा", "हार्ट अटैक"],
        "overview": "A heart attack happens when blood flow to part of the heart is blocked. Fast treatment saves heart muscle and lives.",
        "symptoms": ["Chest pain or pressure, which may spread to the arm, jaw or back", "Sweating, breathlessness, nausea, dizziness"],
        "red_flags": ["Any of these signs — call 108/112 at once; don't drive yourself"],
        "prevention": ["Control BP, sugar and cholesterol; no smoking; exercise; healthy weight"],
    },
    {
        "id": "stress", "kind": "condition", "name": "Stress, anxiety and low mood", "specialty": "psychiatry",
        "aliases": ["stress", "stressed", "anxiety", "anxious", "panic", "depression", "depressed", "low mood", "sad", "tension", "மன அழுத்தம்", "பதட்டம்", "तनाव", "चिंता", "डिप्रेशन", "उदास"],
        "overview": "Stress and worry are part of life, but when anxiety or low mood lasts more than two weeks or affects daily life, it is a health problem that responds well to treatment.",
        "symptoms": ["Constant worry, restlessness, racing heart", "Low mood, loss of interest, poor sleep or appetite", "Difficulty concentrating, tiredness"],
        "self_care": ["Slow breathing: in for 4, hold 4, out for 6 — for 5 minutes", "Daily walk or exercise, regular sleep, less caffeine", "Talk to someone you trust; limit news and social media"],
        "treatment": ["Counselling/therapy and, if needed, medicines from a doctor", "Tele-MANAS free helpline: 14416"],
        "red_flags": ["Thoughts of self-harm or suicide — call 14416 or 112 now, or go to the nearest hospital"],
    },
    # ---------------- Lab tests ----------------
    {
        "id": "lab_hb", "kind": "lab", "name": "Haemoglobin (Hb)",
        "aliases": ["hemoglobin", "haemoglobin", "hb", "hgb", "ஹீமோகுளோபின்", "हीमोग्लोबिन"],
        "overview": "The protein in red blood cells that carries oxygen.",
        "normal": "Men 13–17 g/dL, women 12–15 g/dL (pregnancy: 11 or more).",
        "low": "Anaemia — commonly from low iron, B12 or folate, or blood loss.",
        "high": "Can be due to dehydration, smoking, living at altitude or lung disease.",
        "related": ["anaemia"],
    },
    {
        "id": "lab_hba1c", "kind": "lab", "name": "HbA1c",
        "aliases": ["hba1c", "a1c", "glycated hemoglobin", "glycosylated", "average sugar"],
        "overview": "Shows your average blood sugar over the last 2–3 months. No fasting needed.",
        "normal": "Below 5.7% normal; 5.7–6.4% prediabetes; 6.5% or more diabetes. Most people with diabetes aim for under 7%.",
        "high": "Blood sugar has been high on average — diabetes or poor control.",
        "related": ["diabetes"],
    },
    {
        "id": "lab_glucose", "kind": "lab", "name": "Blood sugar (glucose)",
        "aliases": ["fasting sugar", "fbs", "ppbs", "rbs", "glucose", "sugar level", "sugar test", "blood glucose", "post meal sugar"],
        "overview": "The amount of sugar in the blood at the time of the test.",
        "normal": "Fasting 70–99 mg/dL (100–125 prediabetes, 126+ diabetes). 2 hours after food: under 140 (200+ diabetes).",
        "low": "Below 70 mg/dL is low sugar — eat or drink something sugary at once if you have symptoms.",
        "high": "Possible diabetes or poor control; your doctor will confirm with repeat tests or HbA1c.",
        "related": ["diabetes"],
    },
    {
        "id": "lab_tsh", "kind": "lab", "name": "TSH (thyroid test)",
        "aliases": ["tsh", "thyroid test", "t3", "t4", "thyroid profile"],
        "overview": "Thyroid-stimulating hormone shows how well your thyroid is working.",
        "normal": "About 0.4–4.5 mIU/L (labs vary slightly).",
        "high": "Usually an underactive thyroid (hypothyroidism).",
        "low": "Usually an overactive thyroid (hyperthyroidism), or too high a thyroxine dose.",
        "related": ["hypothyroidism", "hyperthyroidism"],
    },
    {
        "id": "lab_lipids", "kind": "lab", "name": "Lipid profile (cholesterol)",
        "aliases": ["lipid profile", "lipid", "hdl", "ldl", "triglyceride", "total cholesterol"],
        "overview": "Measures fats in the blood that affect heart health. Fast 9–12 hours before the test.",
        "normal": "Total cholesterol under 200 mg/dL; LDL under 100; HDL above 40 (men) / 50 (women); triglycerides under 150.",
        "high": "Raised LDL or triglycerides increase heart-attack and stroke risk.",
        "related": ["high_cholesterol"],
    },
    {
        "id": "lab_creatinine", "kind": "lab", "name": "Creatinine (kidney test)",
        "aliases": ["creatinine", "egfr", "kidney function", "rft", "kft", "urea"],
        "overview": "A waste product filtered by the kidneys; it shows how well they are working.",
        "normal": "About 0.7–1.3 mg/dL in men, 0.6–1.1 in women; eGFR 90 or more is normal.",
        "high": "The kidneys may not be filtering well — can be dehydration, or kidney disease.",
        "related": ["kidney_disease"],
    },
    {
        "id": "lab_platelets", "kind": "lab", "name": "Platelet count",
        "aliases": ["platelet", "platelets", "platelet count", "plt", "தட்டணு", "प्लेटलेट"],
        "overview": "Platelets help the blood clot.",
        "normal": "1.5 to 4.5 lakh per microlitre (150,000–450,000).",
        "low": "Seen in dengue and other viral fevers, some medicines and blood disorders. Below 20,000, or any bleeding, needs urgent care.",
        "high": "Can follow infection, inflammation or iron deficiency.",
        "related": ["dengue"],
    },
    {
        "id": "lab_wbc", "kind": "lab", "name": "White blood cells (WBC / TLC)",
        "aliases": ["wbc", "tlc", "white blood cell", "white cells", "leukocyte", "total count"],
        "overview": "The infection-fighting cells in your blood.",
        "normal": "4,000–11,000 per microlitre.",
        "high": "Often a bacterial infection or inflammation; also stress or steroids.",
        "low": "Some viral infections (including dengue and typhoid), medicines or bone-marrow problems.",
    },
    {
        "id": "lab_cbc", "kind": "lab", "name": "Complete blood count (CBC)",
        "aliases": ["cbc", "complete blood count", "hemogram", "blood count"],
        "overview": "A routine test of red cells (haemoglobin), white cells and platelets. It screens for anaemia, infection and bleeding problems.",
        "normal": "Haemoglobin 12–17 g/dL, WBC 4,000–11,000, platelets 1.5–4.5 lakh.",
    },
    {
        "id": "lab_lft", "kind": "lab", "name": "Liver function tests (LFT)",
        "aliases": ["lft", "liver function", "sgpt", "sgot", "alt", "ast", "bilirubin"],
        "overview": "Check how the liver is working: bilirubin, liver enzymes (ALT/SGPT, AST/SGOT), albumin.",
        "normal": "Total bilirubin 0.3–1.2 mg/dL; ALT under about 40 U/L; AST under about 40 U/L.",
        "high": "Raised enzymes or bilirubin suggest liver inflammation — fatty liver, hepatitis, alcohol or some medicines.",
        "related": ["jaundice"],
    },
    {
        "id": "lab_esr_crp", "kind": "lab", "name": "ESR / CRP (inflammation markers)",
        "aliases": ["esr", "crp", "c-reactive protein", "sed rate"],
        "overview": "Non-specific markers that rise with infection or inflammation.",
        "normal": "CRP under 5–10 mg/L; ESR under about 15–20 mm/hr (higher in women and older adults).",
        "high": "Some infection or inflammation is present; your doctor reads it with your symptoms.",
    },
    # ---------------- Medicines ----------------
    {
        "id": "med_paracetamol", "kind": "medicine", "name": "Paracetamol (Dolo, Crocin, Calpol)",
        "aliases": ["paracetamol", "acetaminophen", "dolo", "dolo 650", "crocin", "calpol", "pcm", "pyrigesic", "பாராசிட்டமால்", "पैरासिटामोल"],
        "overview": "Lowers fever and relieves mild to moderate pain (headache, body ache, toothache).",
        "how_to_take": "Swallow with water, at the times your doctor gave. Adults usually take 500–650 mg every 4–6 hours, never more than 4 g (e.g. six 650 mg tablets) in 24 hours.",
        "food": "It can be taken with or without food. Taking it after food (or with a glass of milk) is fine and may be gentler on the stomach — milk does not stop it from working.",
        "alcohol": "Avoid alcohol while taking it — together they can harm the liver.",
        "pregnancy": "Generally considered the safest painkiller in pregnancy and breastfeeding at normal doses, but check with your doctor first.",
        "missed_dose": "Take it when you remember if you still need it, but keep at least 4 hours between doses. Don't double up.",
        "side_effects": "Rare at normal doses: nausea, rash. An overdose can seriously damage the liver even if you feel fine — get help at once.",
        "cautions": "Many cold and flu remedies also contain paracetamol — don't combine them. Take extra care with liver disease or heavy drinking.",
    },
    {
        "id": "med_ibuprofen", "kind": "medicine", "name": "Ibuprofen (Brufen, Combiflam)",
        "aliases": ["ibuprofen", "brufen", "combiflam", "ibugesic", "nsaid", "diclofenac", "voveran", "aceclofenac"],
        "overview": "An anti-inflammatory painkiller (NSAID) for pain, swelling and fever.",
        "how_to_take": "Take after food with a full glass of water, as your doctor or the label says.",
        "food": "Always after food — on an empty stomach it can cause acidity and stomach ulcers.",
        "alcohol": "Avoid alcohol — it raises the risk of stomach bleeding.",
        "pregnancy": "Avoid in pregnancy, especially after 20 weeks, unless a doctor advises.",
        "side_effects": "Acidity, stomach pain, nausea; rarely stomach bleeding (black stools) or kidney problems.",
        "cautions": "Avoid if you might have dengue, or have kidney disease, stomach ulcers, asthma worsened by painkillers, or heart disease — ask your doctor.",
    },
    {
        "id": "med_cetirizine", "kind": "medicine", "name": "Cetirizine (Cetzine, Okacet)",
        "aliases": ["cetirizine", "cetzine", "okacet", "levocetirizine", "levocet", "antihistamine", "allegra", "fexofenadine", "montair"],
        "overview": "An antihistamine for allergies: sneezing, runny nose, itching, hives.",
        "how_to_take": "Usually once a day, often at night because it can cause drowsiness.",
        "food": "Can be taken with or without food.",
        "alcohol": "Avoid alcohol — it adds to the drowsiness.",
        "side_effects": "Drowsiness, dry mouth, headache.",
        "cautions": "Don't drive or operate machinery if it makes you sleepy.",
    },
    {
        "id": "med_pantoprazole", "kind": "medicine", "name": "Pantoprazole (Pan, Pantocid)",
        "aliases": ["pantoprazole", "pan 40", "pantocid", "pan d", "omeprazole", "omez", "rabeprazole", "razo", "esomeprazole", "ppi"],
        "overview": "Reduces stomach acid. Used for acidity, reflux, gastritis and ulcers, and to protect the stomach with some painkillers.",
        "how_to_take": "Swallow whole, usually once a day.",
        "food": "Take on an empty stomach, 30–60 minutes before breakfast, for the best effect.",
        "side_effects": "Headache, diarrhoea, gas. Long-term use can lower vitamin B12 and magnesium.",
        "cautions": "Don't use for months without your doctor reviewing it.",
    },
    {
        "id": "med_metformin", "kind": "medicine", "name": "Metformin (Glycomet, Glucophage)",
        "aliases": ["metformin", "glycomet", "glucophage", "obimet", "gluconorm"],
        "overview": "The usual first medicine for type 2 diabetes. It lowers blood sugar and rarely causes low sugar on its own.",
        "how_to_take": "With or just after meals, at the times your doctor gave. Swallow extended-release tablets whole.",
        "food": "Take with food — it reduces stomach upset.",
        "alcohol": "Limit alcohol; heavy drinking with metformin can be dangerous.",
        "side_effects": "Loose stools, nausea, metallic taste — usually settle in a few weeks. Long-term use can lower B12.",
        "cautions": "Tell your doctor before scans with contrast dye or surgery, and if you have kidney problems.",
        "missed_dose": "Take it with your next meal if you remember soon; otherwise skip it. Don't double up.",
    },
    {
        "id": "med_amlodipine", "kind": "medicine", "name": "Amlodipine (Amlong, Stamlo)",
        "aliases": ["amlodipine", "amlong", "stamlo", "amlopres", "telmisartan", "telma", "losartan", "bp tablet", "bp medicine"],
        "overview": "Lowers blood pressure by relaxing the blood vessels.",
        "how_to_take": "Once a day at the same time. Keep taking it even when your BP is normal — that means it is working.",
        "food": "With or without food.",
        "side_effects": "Ankle swelling, flushing, headache, dizziness when standing up.",
        "cautions": "Don't stop suddenly. Avoid large amounts of grapefruit.",
    },
    {
        "id": "med_amoxicillin", "kind": "medicine", "name": "Antibiotics (amoxicillin, azithromycin...)",
        "aliases": ["antibiotic", "antibiotics", "amoxicillin", "mox", "augmentin", "azithromycin", "azithral", "azee", "cefixime", "taxim", "ciprofloxacin", "doxycycline"],
        "overview": "Antibiotics treat bacterial infections only. They do not help colds, flu or most sore throats and coughs, which are viral.",
        "how_to_take": "Take at evenly spaced times and finish the full course, even if you feel better.",
        "food": "Most can be taken with food to avoid stomach upset; azithromycin is usually taken on a schedule your doctor gives.",
        "alcohol": "Best avoided while you are unwell.",
        "side_effects": "Loose stools, nausea, rash. Stop and call your doctor if you get a rash, swelling or breathing trouble.",
        "cautions": "Never take leftover antibiotics or someone else's — misuse causes resistance.",
        "missed_dose": "Take it as soon as you remember, unless the next dose is due soon. Don't double up.",
    },
    {
        "id": "med_ors", "kind": "medicine", "name": "ORS (oral rehydration solution)",
        "aliases": ["ors", "electral", "oral rehydration", "rehydration salts"],
        "overview": "Replaces water and salts lost in diarrhoea and vomiting. It is the most important treatment for dehydration.",
        "how_to_take": "Mix one packet in exactly the amount of clean water on the packet (usually 1 litre). Sip often; use within 24 hours.",
        "food": "Keep eating light meals alongside it.",
        "cautions": "Don't add sugar or salt; don't make it stronger than directed.",
    },
    # ---------------- Healthy habits ----------------
    {
        "id": "water", "kind": "lifestyle", "name": "Drinking water",
        "aliases": ["water intake", "how much water", "hydration", "dehydration", "drink water", "தண்ணீர்", "पानी"],
        "overview": "Most adults need about 2–3 litres of fluid a day — more in hot weather, with exercise, fever or diarrhoea.",
        "tips": ["Pale yellow urine means you're drinking enough", "Carry a bottle and sip through the day", "If you have heart or kidney disease, follow your doctor's fluid limit"],
    },
    {
        "id": "sleep_hygiene", "kind": "lifestyle", "name": "Healthy sleep",
        "aliases": ["sleep", "how much sleep", "sleep hours", "healthy sleep"],
        "overview": "Adults need 7–9 hours of sleep. Regular sleep improves mood, immunity, weight, BP and sugar control.",
        "tips": ["Same bed and wake time daily", "No screens 30–60 minutes before bed", "Limit caffeine after 3 pm and heavy late meals"],
    },
    {
        "id": "exercise", "kind": "lifestyle", "name": "Exercise",
        "aliases": ["exercise", "workout", "walking", "physical activity", "fitness", "உடற்பயிற்சி", "व्यायाम", "कसरत"],
        "overview": "Adults should aim for 150 minutes a week of moderate activity (like brisk walking, 30 minutes on 5 days) plus muscle-strengthening twice a week.",
        "tips": ["Start small — 10 minutes a day — and build up", "Brisk walking, cycling, swimming, yoga all count", "If you have heart disease, diabetes or joint problems, ask your doctor what's safe"],
    },
    {
        "id": "diet", "kind": "lifestyle", "name": "Healthy eating",
        "aliases": ["healthy diet", "healthy food", "balanced diet", "what to eat", "nutrition", "diet plan", "weight loss", "lose weight", "obesity", "bmi", "உணவு முறை", "எடை குறைப்பு", "आहार", "वजन कम"],
        "overview": "A balanced Indian plate: half vegetables, a quarter whole grains (millets, brown rice, roti), a quarter protein (dal, pulses, eggs, fish, paneer), plus curd and fruit.",
        "tips": ["Cut sugary drinks, sweets, fried snacks and maida", "Use less salt and oil; prefer home-cooked food", "Healthy BMI is 18.5–22.9 for Asians; waist under 90 cm (men) / 80 cm (women)"],
    },
    {
        "id": "smoking", "kind": "lifestyle", "name": "Quitting smoking and tobacco",
        "aliases": ["smoking", "quit smoking", "cigarette", "tobacco", "gutka", "beedi", "புகைபிடித்தல்", "धूम्रपान", "तंबाकू"],
        "overview": "Stopping tobacco at any age cuts the risk of heart attack, stroke, cancer and lung disease. Within a year, heart-attack risk halves.",
        "tips": ["Pick a quit date and remove tobacco from home", "Nicotine gum or patches can double your chances — ask your doctor", "Free quit-line: 1800-112-356"],
    },
]

TOPICS: dict[str, dict] = {t["id"]: t for t in T}

# Conditions a lab finding points to (used by the doctor's report review)
LAB_CONDITION = {
    ("haemoglobin", "low"): "anaemia",
    ("hba1c", "high"): "diabetes",
    ("fasting glucose", "high"): "diabetes",
    ("random glucose", "high"): "diabetes",
    ("post-meal glucose", "high"): "diabetes",
    ("tsh", "high"): "hypothyroidism",
    ("tsh", "low"): "hyperthyroidism",
    ("ldl cholesterol", "high"): "high_cholesterol",
    ("total cholesterol", "high"): "high_cholesterol",
    ("triglycerides", "high"): "high_cholesterol",
    ("creatinine", "high"): "kidney_disease",
    ("platelets", "low"): "dengue",
    ("total bilirubin", "high"): "jaundice",
    ("alt (sgpt)", "high"): "jaundice",
    ("uric acid", "high"): "gout",
    ("vitamin d", "low"): "vitamin_d",
    ("vitamin b12", "low"): "vitamin_b12",
}

# ---------------------------------------------------------------------
# Matching
# ---------------------------------------------------------------------

_WORD = re.compile(r"[a-z0-9]+|[\u0B80-\u0BFF]+|[\u0900-\u097F]+")


def _norm(text: str) -> str:
    return " ".join(_WORD.findall((text or "").lower()))


def _alias_hit(q: str, alias: str) -> bool:
    a = _norm(alias)
    if not a:
        return False
    if re.search(r"[\u0B80-\u0BFF\u0900-\u097F]", a):
        return a in q
    return re.search(rf"(?<![a-z0-9]){re.escape(a)}(?![a-z0-9])", q) is not None


def find_topics(text: str, kinds: tuple[str, ...] | None = None, limit: int = 3) -> list[dict]:
    """Topics named in the text, best first. Allows small misspellings of longer words ("diabetis", "hemoglobin")."""
    q = _norm(text)
    if not q:
        return []
    words = q.split()
    scored: list[tuple[float, dict]] = []
    for t in T:
        if kinds and t["kind"] not in kinds:
            continue
        best = 0.0
        for alias in t["aliases"]:
            if _alias_hit(q, alias):
                best = max(best, 10 + len(_norm(alias)))
            elif " " not in alias and len(alias) >= 6 and alias.isascii():
                for w in words:
                    if len(w) >= 5 and abs(len(w) - len(alias)) <= 2 and SequenceMatcher(None, w, alias).ratio() >= 0.84:
                        best = max(best, 5 + len(alias) * 0.5)
        if best:
            scored.append((best, t))
    scored.sort(key=lambda x: x[0], reverse=True)
    out: list[dict] = []
    for _, t in scored:
        if t not in out:
            out.append(t)
    return out[:limit]


# Which part of a topic the question is about
ASPECTS: list[tuple[str, str]] = [
    ("red_flags", r"\b(serious|dangerous|danger|emergency|worry|worried|warning sign|when (should|do) i (see|go|visit)|go to (the )?hospital|see a doctor)\b|எப்போது மருத்துவர|कब डॉक्टर|खतरनाक"),
    ("food", r"\b(with|after|before|on) (milk|food|meal|meals|empty stomach|breakfast|lunch|dinner|tea|coffee|juice)\b|\bempty stomach\b|பாலுடன்|உணவுக்கு|दूध के साथ|खाने के (बाद|पहले|साथ)"),
    ("alcohol", r"\b(alcohol|drink(ing)? beer|beer|wine|whisky|liquor|drinks?)\b|மது|शराब"),
    ("pregnancy", r"\b(pregnan\w*|breastfeed\w*|breast feed\w*|lactat\w*|nursing)\b|கர்ப்ப|गर्भ|प्रेगनेंसी"),
    ("missed_dose", r"\b(miss(ed)?|forgot|forget|skip(ped)?)\b.*\b(dose|tablet|medicine|pill)s?\b|மறந்து|भूल"),
    ("side_effects", r"side[- ]?effects?|\bharm(ful)?\b|reaction|பக்க விளைவ|साइड इफेक्ट|दुष्प्रभाव"),
    ("diet", r"\b(diet|food|foods|eat|eating|avoid eating|drink|what to have)\b|உணவு|சாப்பிட|खाना|खाएं|आहार|परहेज"),
    ("prevention", r"\b(prevent\w*|avoid getting|protect|precaution\w*)\b|தடு|बच(ें|ाव|ने|े)|रोकथाम"),
    ("contagious", r"\b(contagious|spread\w*|infectious|catch it|pass it)\b|பரவு|फैल"),
    ("tests", r"\b(test|tests|diagnos\w*|check for|investigation)\b|பரிசோதனை|जांच|टेस्ट"),
    ("causes", r"\b(cause\w*|why (do|does|am|is|did)|reason|due to|trigger\w*)\b|காரணம்|कारण|क्यों"),
    ("symptoms", r"\b(symptom\w*|signs?|how do i know|how to know)\b|அறிகுறி|लक्षण"),
    ("treatment", r"\b(treat\w*|cure\w*|medicine for|tablet for|drug for|remed\w*|get rid|recover\w*|heal)\b|சிகிச்சை|மருந்து என்ன|इलाज|दवा क्या"),
    ("self_care", r"\b(what (should|can) i do|home|reduce|relief|reliev\w*|manage|stop it|help with|tips?)\b|என்ன செய்வது|क्या करें|घरेलू"),
    ("normal", r"\b(normal|range|level|value|ideal|should be)\b|சாதாரண|सामान्य"),
    ("high", r"\b(high|raised|elevated|increased|above)\b|அதிக|ज़्यादा|ज्यादा|बढ़"),
    ("low", r"\b(low|decreased|below|reduced)\b|குறைவ|कम"),
    ("how_to_take", r"\b(how (to|do i|should i) take|when (to|should i) take|how often|dose|dosage|timing)\b|எப்படி எடுத்து|कैसे लें|कब लें"),
    ("overview", r"\b(what is|what's|what are|tell me about|explain|meaning|mean|about)\b|என்றால் என்ன|क्या है|क्या होता"),
]


def detect_aspects(text: str) -> list[str]:
    ql = (text or "").lower()
    return [name for name, pat in ASPECTS if re.search(pat, ql)]


# A first-person complaint ("I have a headache", "my throat hurts") rather than a question about the topic
_COMPLAINT = re.compile(
    r"\b(i have|i've got|i got|i am having|i'm having|i feel|i'm feeling|feeling|suffering|my .{0,20}(hurts|pain|ache|is paining)|since (yesterday|morning|last|\d)|for \d+ days)\b"
    r"|எனக்கு|இருக்கிறது|मुझे|मेरे|हो रहा|हो रही|है$"
)


def is_complaint(text: str) -> bool:
    return bool(_COMPLAINT.search((text or "").lower()))


# ---------------------------------------------------------------------
# Writing the answer
# ---------------------------------------------------------------------

_LABELS = {
    "en": {
        "symptoms": "Common symptoms", "causes": "Common causes", "self_care": "What helps", "treatment": "How it's treated",
        "prevention": "Prevention", "red_flags": "See a doctor urgently if", "diet": "Food", "tests": "Tests doctors use",
        "contagious": "Is it contagious?", "normal": "Normal range", "high": "If it's high", "low": "If it's low",
        "how_to_take": "How to take it", "food": "With food or milk?", "alcohol": "Alcohol", "pregnancy": "Pregnancy & breastfeeding",
        "missed_dose": "If you miss a dose", "side_effects": "Possible side effects", "cautions": "Be careful", "tips": "Tips",
        "more": "You can also ask about", "sorry": "Sorry you're dealing with {topic}.", "english_note": "",
    },
    "ta": {
        "symptoms": "பொதுவான அறிகுறிகள்", "causes": "பொதுவான காரணங்கள்", "self_care": "உதவுபவை", "treatment": "சிகிச்சை",
        "prevention": "தடுப்பு", "red_flags": "உடனே மருத்துவரை அணுக வேண்டியது", "diet": "உணவு", "tests": "பரிசோதனைகள்",
        "contagious": "பரவுமா?", "normal": "சாதாரண அளவு", "high": "அதிகமாக இருந்தால்", "low": "குறைவாக இருந்தால்",
        "how_to_take": "எப்படி எடுப்பது", "food": "உணவு / பாலுடன்?", "alcohol": "மது", "pregnancy": "கர்ப்பம் / தாய்ப்பால்",
        "missed_dose": "மருந்தை மறந்தால்", "side_effects": "பக்க விளைவுகள்", "cautions": "கவனிக்க", "tips": "குறிப்புகள்",
        "more": "இதையும் கேட்கலாம்", "sorry": "{topic} — உங்களுக்கு சிரமமாக இருப்பதற்கு வருந்துகிறேன்.",
        "english_note": "(விரிவான தகவல் ஆங்கிலத்தில்)",
    },
    "hi": {
        "symptoms": "आम लक्षण", "causes": "आम कारण", "self_care": "क्या मदद करता है", "treatment": "इलाज",
        "prevention": "बचाव", "red_flags": "तुरंत डॉक्टर को दिखाएँ अगर", "diet": "खान-पान", "tests": "जाँचें",
        "contagious": "क्या यह फैलता है?", "normal": "सामान्य स्तर", "high": "ज़्यादा हो तो", "low": "कम हो तो",
        "how_to_take": "कैसे लें", "food": "खाने / दूध के साथ?", "alcohol": "शराब", "pregnancy": "गर्भावस्था और स्तनपान",
        "missed_dose": "खुराक छूट जाए तो", "side_effects": "संभावित साइड इफेक्ट", "cautions": "सावधानी", "tips": "सुझाव",
        "more": "आप यह भी पूछ सकते हैं", "sorry": "{topic} — आपको तकलीफ़ है, यह सुनकर दुख हुआ।",
        "english_note": "(विस्तृत जानकारी अंग्रेज़ी में)",
    },
}

_ASPECT_FOR_KIND = {
    "symptom": ["overview", "causes", "self_care", "red_flags", "diet"],
    "condition": ["overview", "symptoms", "causes", "tests", "treatment", "self_care", "diet", "prevention", "contagious", "red_flags"],
    "lab": ["overview", "normal", "high", "low"],
    "medicine": ["overview", "how_to_take", "food", "alcohol", "pregnancy", "missed_dose", "side_effects", "cautions"],
    "lifestyle": ["overview", "tips"],
}

_ALIASES = {"self_care": ("self_care", "treatment", "tips"), "treatment": ("treatment", "self_care"), "diet": ("diet", "self_care"), "food": ("food", "how_to_take")}


def _section(topic: dict, aspect: str, lang: str, limit: int = 5) -> str | None:
    val = topic.get(aspect)
    if not val:
        return None
    lbl = _LABELS.get(lang, _LABELS["en"])[aspect] if aspect != "overview" else None
    if isinstance(val, list):
        body = "\n".join(f"• {v}" for v in val[:limit])
        return f"{lbl}:\n{body}" if lbl else body
    return f"{lbl}: {val}" if lbl else val


def _more(topic: dict, shown: set[str], lang: str) -> str | None:
    names = {
        "en": {"symptoms": "symptoms", "causes": "causes", "treatment": "treatment", "self_care": "what helps", "diet": "food", "prevention": "prevention",
               "red_flags": "warning signs", "tests": "tests", "food": "taking it with food", "side_effects": "side effects", "alcohol": "alcohol",
               "pregnancy": "pregnancy", "missed_dose": "a missed dose", "normal": "normal range", "high": "high values", "low": "low values"},
    }["en"]
    rest = [names[a] for a in _ASPECT_FOR_KIND.get(topic["kind"], []) if a in names and a not in shown and topic.get(a)][:4]
    if not rest:
        return None
    return f"{_LABELS.get(lang, _LABELS['en'])['more']}: " + ", ".join(rest) + "."


def answer(topic: dict, question: str, lang: str = "en", complaint: bool = False) -> tuple[str, list[str]]:
    """Reply for the aspect(s) the question asks about, and the aspects shown."""
    asked = [a for a in detect_aspects(question) if a in _ASPECT_FOR_KIND.get(topic["kind"], []) or a in _ALIASES]
    # Map loosely-worded aspects to what the topic actually has
    resolved: list[str] = []
    for a in asked:
        for cand in _ALIASES.get(a, (a,)):
            if topic.get(cand) and cand not in resolved:
                resolved.append(cand)
                break
    specific = [a for a in resolved if a != "overview"]

    parts: list[str] = []
    shown: set[str] = set()
    title = topic["name"]
    note = _LABELS.get(lang, _LABELS["en"])["english_note"]
    if complaint and topic["kind"] in ("symptom", "condition") and specific:
        parts.append(_LABELS.get(lang, _LABELS["en"])["sorry"].format(topic=title.lower() if lang == "en" else title) + (f" {note}" if note else ""))
        plan = specific[:3]
    elif complaint and topic["kind"] in ("symptom", "condition"):
        parts.append(_LABELS.get(lang, _LABELS["en"])["sorry"].format(topic=title.lower() if lang == "en" else title) + (f" {note}" if note else ""))
        plan = ["causes", "self_care", "red_flags"] if topic.get("causes") else ["self_care", "red_flags"]
    elif specific:
        parts.append(f"{title}{' ' + note if note else ''}")
        plan = specific[:3]
    else:
        parts.append(f"{title}{' ' + note if note else ''}")
        plan = {
            "symptom": ["overview", "causes", "self_care", "red_flags"],
            "condition": ["overview", "symptoms", "treatment"],
            "lab": ["overview", "normal", "high", "low"],
            "medicine": ["overview", "how_to_take", "food", "side_effects"],
            "lifestyle": ["overview", "tips"],
        }[topic["kind"]]
    for a in plan:
        sec = _section(topic, a, lang)
        if sec:
            parts.append(sec)
            shown.add(a)
    if topic["kind"] in ("symptom", "condition") and "red_flags" not in shown and topic.get("red_flags") and (specific or complaint):
        sec = _section(topic, "red_flags", lang, limit=3)
        if sec:
            parts.append(sec)
            shown.add("red_flags")
    if topic["kind"] == "medicine" and "cautions" not in shown and topic.get("cautions"):
        sec = _section(topic, "cautions", lang)
        if sec:
            parts.append(sec)
            shown.add("cautions")
    more = _more(topic, shown, lang)
    if more:
        parts.append(more)
    return "\n\n".join(parts), sorted(shown)


def overview_card(topic_id: str) -> dict | None:
    """A compact condition overview for the doctor's review screen."""
    t = TOPICS.get(topic_id)
    if not t:
        return None
    return {
        "id": t["id"],
        "name": t["name"],
        "kind": t["kind"],
        "specialty": t.get("specialty"),
        "overview": t.get("overview"),
        "symptoms": t.get("symptoms") or [],
        "causes": t.get("causes") or [],
        "tests": t.get("tests") or [],
        "treatment": t.get("treatment") or t.get("self_care") or [],
        "red_flags": t.get("red_flags") or [],
    }


def topic_suggestions(topic: dict, shown: list[str]) -> list[str]:
    """Follow-up questions about the same topic, in plain English."""
    name = topic["name"].split(" (")[0]
    q = {
        "symptoms": f"What are the symptoms of {name.lower()}?",
        "causes": f"What causes {name.lower()}?",
        "treatment": f"How is {name.lower()} treated?",
        "self_care": "What can I do at home?",
        "diet": "What should I eat?",
        "prevention": f"How can I prevent {name.lower()}?",
        "red_flags": "When should I see a doctor?",
        "food": f"Can I take {name.split(' ')[0]} with milk?",
        "side_effects": f"Side effects of {name.split(' ')[0]}?",
        "alcohol": "Can I drink alcohol with it?",
        "missed_dose": "What if I miss a dose?",
        "normal": f"What is a normal {name.lower()}?",
        "high": "What does a high value mean?",
    }
    out = [q[a] for a in _ASPECT_FOR_KIND.get(topic["kind"], []) if a in q and a not in shown and topic.get(a)]
    return out[:3]
