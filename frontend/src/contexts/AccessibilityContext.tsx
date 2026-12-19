import React, { createContext, useContext, useEffect, useState } from 'react';
import { Entry, SCREEN_STRINGS } from '../i18n';

export type Language = 'en' | 'ta' | 'hi';

export const LANGUAGES: { code: Language; label: string; native: string }[] = [
  { code: 'en', label: 'English', native: 'English' },
  { code: 'ta', label: 'Tamil', native: 'தமிழ்' },
  { code: 'hi', label: 'Hindi', native: 'हिन्दी' },
];

const CORE_TRANSLATIONS: Record<string, Entry> = {
  appTitle: { en: 'MediBridge', ta: 'மெடிபிரிட்ஜ்', hi: 'मेडीब्रिज' },
  tagline: {
    en: 'Unified patient–doctor portal for records, prevention & follow-ups',
    ta: 'பதிவுகள், தடுப்பு மற்றும் பின்தொடர்தலுக்கான ஒருங்கிணைந்த நோயாளி–மருத்துவர் தளம்',
    hi: 'रिकॉर्ड, रोकथाम और फॉलो-अप के लिए एकीकृत मरीज़–डॉक्टर पोर्टल',
  },
  overview: { en: 'Overview', ta: 'மேலோட்டம்', hi: 'सारांश' },
  timeline: { en: 'Health Timeline', ta: 'ஆரோக்கிய காலவரிசை', hi: 'स्वास्थ्य समयरेखा' },
  prescriptions: { en: 'Prescriptions', ta: 'மருந்துச்சீட்டுகள்', hi: 'पर्चे' },
  documents: { en: 'Reports & Documents', ta: 'அறிக்கைகள் & ஆவணங்கள்', hi: 'रिपोर्ट और दस्तावेज़' },
  appointments: { en: 'Appointments', ta: 'நியமனங்கள்', hi: 'अपॉइंटमेंट' },
  preventiveCare: { en: 'Preventive Care Plan', ta: 'தடுப்பு சுகாதாரத் திட்டம்', hi: 'निवारक देखभाल योजना' },
  aiAssistant: { en: 'Health Chatbot', ta: 'சுகாதார சாட்பாட்', hi: 'स्वास्थ्य चैटबॉट' },
  consentPrivacy: { en: 'Consent & Access Log', ta: 'சம்மதம் & அணுகல் பதிவு', hi: 'सहमति और एक्सेस लॉग' },
  messages: { en: 'Secure Messages', ta: 'பாதுகாப்பான செய்திகள்', hi: 'सुरक्षित संदेश' },
  profileSecurity: { en: 'Profile & MFA', ta: 'சுயவிவரம் & MFA', hi: 'प्रोफ़ाइल और MFA' },
  patients: { en: 'Assigned Patients', ta: 'ஒதுக்கப்பட்ட நோயாளிகள்', hi: 'सौंपे गए मरीज़' },
  clinicalWorkspace: { en: 'Clinical Workspace', ta: 'மருத்துவ பணியகம்', hi: 'क्लिनिकल कार्यक्षेत्र' },
  availability: { en: 'Availability', ta: 'நேர அட்டவணை', hi: 'उपलब्धता' },
  userManagement: { en: 'User Accounts', ta: 'பயனர் கணக்குகள்', hi: 'उपयोगकर्ता खाते' },
  verifications: { en: 'Doctor Verifications', ta: 'மருத்துவர் சரிபார்ப்பு', hi: 'डॉक्टर सत्यापन' },
  hospitals: { en: 'Hospitals', ta: 'மருத்துவமனைகள்', hi: 'अस्पताल' },
  securityAudit: { en: 'Security Events', ta: 'பாதுகாப்பு நிகழ்வுகள்', hi: 'सुरक्षा घटनाएँ' },
  departments: { en: 'Departments', ta: 'துறைகள்', hi: 'विभाग' },
  admissions: { en: 'Admissions & Discharge', ta: 'சேர்க்கை & விடுப்பு', hi: 'भर्ती और छुट्टी' },
  lowBandwidth: { en: 'Low Bandwidth', ta: 'குறைந்த இணைய வேகம்', hi: 'कम बैंडविड्थ' },
  largeText: { en: 'Large Text', ta: 'பெரிய எழுத்து', hi: 'बड़ा टेक्स्ट' },
  highContrast: { en: 'High Contrast', ta: 'உயர் மாறுபாடு', hi: 'हाई कॉन्ट्रास्ट' },
  signOut: { en: 'Sign Out', ta: 'வெளியேறு', hi: 'साइन आउट' },
  demoBadge: { en: 'SYNTHETIC DEMO RECORD', ta: 'மாதிரி சோதனைப் பதிவு', hi: 'नमूना डेमो रिकॉर्ड' },
  aiDisclaimer: {
    en: 'AI insights are educational & decision-support only — not a medical diagnosis.',
    ta: 'AI தகவல்கள் கல்வி உதவிக்காக மட்டுமே — மருத்துவ நோயறிதல் அல்ல.',
    hi: 'AI जानकारी केवल शैक्षिक और सहायक है — यह चिकित्सा निदान नहीं है।',
  },
  emergencyBanner: {
    en: 'Emergency? Call 108 / 112 immediately — do not wait for online replies.',
    ta: 'அவசரமா? உடனடியாக 108 / 112 ஐ அழைக்கவும்.',
    hi: 'आपातकाल? तुरंत 108 / 112 पर कॉल करें — ऑनलाइन जवाब का इंतज़ार न करें।',
  },
  language: { en: 'Language', ta: 'மொழி', hi: 'भाषा' },

  // MediBridge modules
  myMedicines: { en: 'My Medicines', ta: 'என் மருந்துகள்', hi: 'मेरी दवाइयाँ' },
  symptomTracker: { en: 'Symptom Tracker', ta: 'அறிகுறி கண்காணிப்பு', hi: 'लक्षण ट्रैकर' },
  preventionLibrary: { en: 'Disease Prevention', ta: 'நோய் தடுப்பு', hi: 'रोग से बचाव' },
  symptomAlerts: { en: 'Symptom Alerts', ta: 'அறிகுறி எச்சரிக்கைகள்', hi: 'लक्षण अलर्ट' },
  preventionReview: { en: 'Prevention Library', ta: 'தடுப்பு நூலகம்', hi: 'रोकथाम पुस्तकालय' },
  notifications: { en: 'Notifications', ta: 'அறிவிப்புகள்', hi: 'सूचनाएँ' },
  markAllRead: { en: 'Mark all read', ta: 'அனைத்தையும் படித்ததாகக் குறி', hi: 'सभी को पढ़ा हुआ करें' },
  noNotifications: { en: 'You are all caught up.', ta: 'புதிய அறிவிப்புகள் இல்லை.', hi: 'कोई नई सूचना नहीं।' },
  howToPrevent: { en: 'How to prevent it', ta: 'தடுப்பு வழிமுறைகள்', hi: 'बचाव के उपाय' },
  warningSigns: { en: 'See a doctor if', ta: 'மருத்துவரை அணுக வேண்டியது எப்போது', hi: 'डॉक्टर को कब दिखाएँ' },
  doctorApproved: { en: 'Doctor approved', ta: 'மருத்துவர் அங்கீகரித்தது', hi: 'डॉक्टर द्वारा स्वीकृत' },
  approvedBy: { en: 'Approved by', ta: 'அங்கீகரித்தவர்', hi: 'स्वीकृतकर्ता' },
  searchDiseases: { en: 'Search a disease (e.g. cold, dengue)', ta: 'நோயைத் தேடுக (எ.கா. சளி, டெங்கு)', hi: 'बीमारी खोजें (जैसे सर्दी, डेंगू)' },
  preventionIntro: {
    en: 'Only guidance reviewed and approved by a verified MediBridge doctor is shown here.',
    ta: 'சரிபார்க்கப்பட்ட மெடிபிரிட்ஜ் மருத்துவர் அங்கீகரித்த வழிகாட்டுதல் மட்டுமே இங்கே காட்டப்படும்.',
    hi: 'यहाँ केवल सत्यापित मेडीब्रिज डॉक्टर द्वारा जाँची और स्वीकृत जानकारी दिखाई जाती है।',
  },
  all: { en: 'All', ta: 'அனைத்தும்', hi: 'सभी' },
  cat_infectious: { en: 'Infectious', ta: 'தொற்று', hi: 'संक्रामक' },
  cat_seasonal: { en: 'Seasonal', ta: 'பருவகால', hi: 'मौसमी' },
  cat_chronic: { en: 'Chronic', ta: 'நீண்டகால', hi: 'दीर्घकालिक' },
  cat_lifestyle: { en: 'Lifestyle', ta: 'வாழ்க்கை முறை', hi: 'जीवनशैली' },

  logSymptom: { en: 'Log a symptom', ta: 'அறிகுறியைப் பதிவு செய்', hi: 'लक्षण दर्ज करें' },
  symptom: { en: 'Symptom', ta: 'அறிகுறி', hi: 'लक्षण' },
  severity: { en: 'Severity', ta: 'தீவிரம்', hi: 'गंभीरता' },
  temperature: { en: 'Temperature (°C, optional)', ta: 'வெப்பநிலை (°C, விருப்பம்)', hi: 'तापमान (°C, वैकल्पिक)' },
  onsetDate: { en: 'Started on', ta: 'தொடங்கிய நாள்', hi: 'कब शुरू हुआ' },
  notes: { en: 'Notes', ta: 'குறிப்புகள்', hi: 'टिप्पणी' },
  submit: { en: 'Submit', ta: 'சமர்ப்பி', hi: 'जमा करें' },
  symptomHistory: { en: 'Your symptom history', ta: 'உங்கள் அறிகுறி வரலாறு', hi: 'आपका लक्षण इतिहास' },
  doctorResponse: { en: 'Doctor response', ta: 'மருத்துவர் பதில்', hi: 'डॉक्टर का जवाब' },
  doctorAlerted: { en: 'Doctor alerted', ta: 'மருத்துவருக்குத் தெரிவிக்கப்பட்டது', hi: 'डॉक्टर को सूचित किया' },
  whyThisLevel: { en: 'Why this level', ta: 'இந்த நிலைக்கான காரணம்', hi: 'यह स्तर क्यों' },
  symptomIntro: {
    en: 'Track how you feel. MediBridge checks each entry for warning signs and alerts your doctor when it needs attention.',
    ta: 'உங்கள் உடல்நிலையைப் பதிவு செய்யுங்கள். எச்சரிக்கை அறிகுறிகள் இருந்தால் மெடிபிரிட்ஜ் உங்கள் மருத்துவருக்குத் தெரிவிக்கும்.',
    hi: 'अपनी तबीयत दर्ज करें। चेतावनी संकेत मिलने पर मेडीब्रिज आपके डॉक्टर को सूचित करता है।',
  },
  level_routine: { en: 'Routine', ta: 'சாதாரணம்', hi: 'सामान्य' },
  level_attention: { en: 'Needs attention', ta: 'கவனம் தேவை', hi: 'ध्यान ज़रूरी' },
  level_urgent: { en: 'Urgent', ta: 'அவசரம்', hi: 'अत्यावश्यक' },
  level_emergency: { en: 'Emergency', ta: 'அவசர நிலை', hi: 'आपातकाल' },
  status_open: { en: 'Awaiting doctor', ta: 'மருத்துவருக்காகக் காத்திருக்கிறது', hi: 'डॉक्टर की प्रतीक्षा' },
  status_acknowledged: { en: 'Doctor reviewed', ta: 'மருத்துவர் பார்த்தார்', hi: 'डॉक्टर ने देखा' },
  status_resolved: { en: 'Closed', ta: 'முடிந்தது', hi: 'बंद' },

  todaysDoses: { en: "Today's doses", ta: 'இன்றைய மருந்துகள்', hi: 'आज की खुराक' },
  taken: { en: 'Taken', ta: 'எடுத்தேன்', hi: 'ले ली' },
  skipped: { en: 'Skipped', ta: 'தவறவிட்டேன்', hi: 'छोड़ दी' },
  markTaken: { en: 'Mark taken', ta: 'எடுத்ததாகக் குறி', hi: 'ली गई' },
  skip: { en: 'Skip', ta: 'தவிர்', hi: 'छोड़ें' },
  purpose: { en: 'What it is for', ta: 'எதற்காக', hi: 'किसलिए' },
  foodTiming: { en: 'When to take', ta: 'எப்போது எடுக்க வேண்டும்', hi: 'कब लें' },
  sideEffects: { en: 'Possible side effects', ta: 'சாத்தியமான பக்கவிளைவுகள்', hi: 'संभावित दुष्प्रभाव' },
  precautions: { en: 'Precautions', ta: 'முன்னெச்சரிக்கைகள்', hi: 'सावधानियाँ' },
  daysLeft: { en: 'days left', ta: 'நாட்கள் மீதம்', hi: 'दिन बाकी' },
  lastDay: { en: 'Last day', ta: 'கடைசி நாள்', hi: 'आखिरी दिन' },
  adherence7d: { en: '7-day adherence', ta: '7 நாள் கடைப்பிடிப்பு', hi: '7-दिन पालन' },
  noActiveMeds: { en: 'No active doctor-signed medicines today.', ta: 'இன்று செயலில் உள்ள மருந்துகள் இல்லை.', hi: 'आज कोई सक्रिय दवा नहीं।' },
  doseTimes: { en: 'Dose times', ta: 'மருந்து நேரங்கள்', hi: 'खुराक का समय' },
  slot_morning: { en: 'Morning', ta: 'காலை', hi: 'सुबह' },
  slot_afternoon: { en: 'Afternoon', ta: 'மதியம்', hi: 'दोपहर' },
  slot_evening: { en: 'Evening', ta: 'மாலை', hi: 'शाम' },
  slot_night: { en: 'Night', ta: 'இரவு', hi: 'रात' },
  food_before_food: { en: 'Before food', ta: 'உணவுக்கு முன்', hi: 'खाने से पहले' },
  food_after_food: { en: 'After food', ta: 'உணவுக்குப் பின்', hi: 'खाने के बाद' },
  food_with_food: { en: 'With food', ta: 'உணவுடன்', hi: 'खाने के साथ' },
  food_empty_stomach: { en: 'Empty stomach', ta: 'வெறும் வயிற்றில்', hi: 'खाली पेट' },
  food_any: { en: 'Any time', ta: 'எப்போது வேண்டுமானாலும்', hi: 'कभी भी' },

  joinMeet: { en: 'Join Google Meet', ta: 'Google Meet இல் சேர்', hi: 'Google Meet से जुड़ें' },
  meetPending: { en: 'Doctor will share the Meet link', ta: 'மருத்துவர் Meet இணைப்பைப் பகிர்வார்', hi: 'डॉक्टर Meet लिंक भेजेंगे' },
  followUp: { en: 'Follow-up', ta: 'பின்தொடர்தல்', hi: 'फॉलो-अप' },
  priority_routine: { en: 'Routine', ta: 'வழக்கமான', hi: 'सामान्य' },
  priority_soon: { en: 'Soon', ta: 'விரைவில்', hi: 'जल्द' },
  priority_urgent: { en: 'Urgent', ta: 'அவசரம்', hi: 'अत्यावश्यक' },

  chatWelcome: {
    en: 'Hi! Ask me how to prevent an illness, about your medicines, your next appointment, or what a lab term means.',
    ta: 'வணக்கம்! நோய்த் தடுப்பு, உங்கள் மருந்துகள், அடுத்த நியமனம் அல்லது பரிசோதனைச் சொற்கள் பற்றிக் கேளுங்கள்.',
    hi: 'नमस्ते! बीमारी से बचाव, अपनी दवाइयों, अगले अपॉइंटमेंट या लैब शब्दों के बारे में पूछें।',
  },
  typeMessage: { en: 'Type your question…', ta: 'உங்கள் கேள்வியை எழுதுங்கள்…', hi: 'अपना सवाल लिखें…' },
  send: { en: 'Send', ta: 'அனுப்பு', hi: 'भेजें' },
  thinking: { en: 'Checking approved sources…', ta: 'அங்கீகரிக்கப்பட்ட ஆதாரங்களைச் சரிபார்க்கிறது…', hi: 'स्वीकृत स्रोत देखे जा रहे हैं…' },
  clearChat: { en: 'Clear chat', ta: 'உரையாடலை அழி', hi: 'चैट साफ़ करें' },
  sources: { en: 'Sources', ta: 'ஆதாரங்கள்', hi: 'स्रोत' },
  emergencyCard: { en: 'Emergency Health Card', ta: 'அவசர சுகாதார அட்டை', hi: 'आपातकालीन स्वास्थ्य कार्ड' },
  print: { en: 'Print', ta: 'அச்சிடு', hi: 'प्रिंट' },
};

// Shared strings above; per-screen strings live in src/i18n/*.ts.
const TRANSLATIONS: Record<string, Entry> = { ...CORE_TRANSLATIONS, ...SCREEN_STRINGS };

const CHAT_SUGGESTIONS: Record<Language, string[]> = {
  en: ['What medicine should I take now?', 'How consistent have I been?', 'Who is my doctor?', 'When is my next appointment?', 'How can I avoid dengue?'],
  ta: ['இப்போது என்ன மருந்து எடுக்க வேண்டும்?', 'நான் எவ்வளவு சீராக மருந்து எடுத்தேன்?', 'என் மருத்துவர் யார்?', 'என் அடுத்த நியமனம் எப்போது?', 'டெங்குவை எப்படித் தவிர்ப்பது?'],
  hi: ['अभी कौन सी दवा लेनी है?', 'मैं दवा कितनी नियमित ले रहा हूँ?', 'मेरे डॉक्टर कौन हैं?', 'मेरा अगला अपॉइंटमेंट कब है?', 'डेंगू से कैसे बचें?'],
};

interface AccessibilityContextValue {
  language: Language;
  setLanguage: (lang: Language) => void;
  lowBandwidth: boolean;
  setLowBandwidth: (v: boolean) => void;
  largeText: boolean;
  setLargeText: (v: boolean) => void;
  highContrast: boolean;
  setHighContrast: (v: boolean) => void;
  /** Translate a key; {placeholders} in the text are filled from `vars`. */
  t: (key: string, vars?: Record<string, string | number>) => string;
  /** Picks the current language from a {en, ta, hi} object, falling back to English. */
  pick: <T,>(value: Partial<Record<Language, T>> | null | undefined) => T | undefined;
  chatSuggestions: string[];
}

const AccessibilityContext = createContext<AccessibilityContextValue | undefined>(undefined);

const readStorage = (key: string): string | null => {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
};
const writeStorage = (key: string, value: string) => {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* storage unavailable (private mode) – preferences just won't persist */
  }
};

export const AccessibilityProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [language, setLanguage] = useState<Language>(() => {
    const saved = readStorage('uc_lang');
    return saved === 'ta' || saved === 'hi' ? saved : 'en';
  });
  const [lowBandwidth, setLowBandwidth] = useState<boolean>(() => readStorage('uc_low_bw') === 'true');
  const [largeText, setLargeText] = useState<boolean>(() => readStorage('uc_large_text') === 'true');
  const [highContrast, setHighContrast] = useState<boolean>(() => readStorage('uc_high_contrast') === 'true');

  useEffect(() => {
    writeStorage('uc_lang', language);
    document.documentElement.lang = language;
  }, [language]);

  useEffect(() => {
    writeStorage('uc_low_bw', String(lowBandwidth));
    document.documentElement.classList.toggle('low-bandwidth', lowBandwidth);
  }, [lowBandwidth]);

  useEffect(() => {
    writeStorage('uc_large_text', String(largeText));
    document.documentElement.classList.toggle('large-text', largeText);
  }, [largeText]);

  useEffect(() => {
    writeStorage('uc_high_contrast', String(highContrast));
    document.documentElement.classList.toggle('high-contrast', highContrast);
  }, [highContrast]);

  const t = (key: string, vars?: Record<string, string | number>) => {
    const text = TRANSLATIONS[key]?.[language] || TRANSLATIONS[key]?.en || key;
    return vars ? text.replace(/\{(\w+)\}/g, (m, name) => (name in vars ? String(vars[name]) : m)) : text;
  };
  const pick = <T,>(value: Partial<Record<Language, T>> | null | undefined): T | undefined =>
    value ? value[language] ?? value.en : undefined;

  return (
    <AccessibilityContext.Provider
      value={{
        language,
        setLanguage,
        lowBandwidth,
        setLowBandwidth,
        largeText,
        setLargeText,
        highContrast,
        setHighContrast,
        t,
        pick,
        chatSuggestions: CHAT_SUGGESTIONS[language],
      }}
    >
      {children}
    </AccessibilityContext.Provider>
  );
};

export const useAccessibility = () => {
  const ctx = useContext(AccessibilityContext);
  if (!ctx) throw new Error('useAccessibility must be used inside AccessibilityProvider');
  return ctx;
};
