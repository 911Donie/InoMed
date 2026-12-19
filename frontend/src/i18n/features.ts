import { Dictionary } from './types';

/** Strings for the MediBridge feature modules (src/features). Keys are prefixed to avoid clashes. */
export const featuresStrings: Dictionary = {
  // Generic
  ft_cancel: { en: 'Cancel', ta: 'ரத்து செய்', hi: 'रद्द करें' },
  ft_save: { en: 'Save', ta: 'சேமி', hi: 'सेव करें' },
  ft_dismiss: { en: 'Dismiss', ta: 'மூடு', hi: 'हटाएँ' },
  ft_loading: { en: 'Loading…', ta: 'ஏற்றுகிறது…', hi: 'लोड हो रहा है…' },

  // Follow-up form (doctor)
  ft_reasonDefault: {
    en: 'Follow-up for reported {symptom}',
    ta: 'தெரிவிக்கப்பட்ட {symptom} க்கான பின்தொடர் சந்திப்பு',
    hi: 'बताए गए {symptom} के लिए फॉलो-अप',
  },
  ft_fuScheduledPending: {
    en: 'Follow-up scheduled. Add the Google Meet link from Appointments before the visit.',
    ta: 'பின்தொடர் சந்திப்பு திட்டமிடப்பட்டது. சந்திப்புக்கு முன் நியமனங்கள் பகுதியில் Google Meet இணைப்பைச் சேர்க்கவும்.',
    hi: 'फॉलो-अप तय हो गया। विज़िट से पहले अपॉइंटमेंट में जाकर Google Meet लिंक जोड़ें।',
  },
  ft_fuScheduledMeet: {
    en: 'Follow-up scheduled with a Google Meet link. The patient has been notified.',
    ta: 'Google Meet இணைப்புடன் பின்தொடர் சந்திப்பு திட்டமிடப்பட்டது. நோயாளிக்குத் தெரிவிக்கப்பட்டது.',
    hi: 'Google Meet लिंक के साथ फॉलो-अप तय हो गया। मरीज़ को सूचना भेज दी गई है।',
  },
  ft_fuScheduledInPerson: {
    en: 'In-person follow-up scheduled. The patient has been notified.',
    ta: 'நேரடி பின்தொடர் சந்திப்பு திட்டமிடப்பட்டது. நோயாளிக்குத் தெரிவிக்கப்பட்டது.',
    hi: 'क्लिनिक में फॉलो-अप तय हो गया। मरीज़ को सूचना भेज दी गई है।',
  },
  ft_fuScheduleFailed: {
    en: 'Could not schedule the follow-up.',
    ta: 'பின்தொடர் சந்திப்பைத் திட்டமிட முடியவில்லை.',
    hi: 'फॉलो-अप तय नहीं हो सका।',
  },
  ft_suggestedBy: { en: 'Suggested by necessity:', ta: 'தேவையின் அடிப்படையில் பரிந்துரை:', hi: 'ज़रूरत के हिसाब से सुझाव:' },
  ft_modeMeetVideo: { en: 'Google Meet video', ta: 'Google Meet வீடியோ', hi: 'Google Meet वीडियो' },
  ft_modeInPersonVisit: { en: 'In-person visit', ta: 'நேரடி வருகை', hi: 'क्लिनिक में मुलाक़ात' },
  ft_withinToday: { en: 'within today', ta: 'இன்றே', hi: 'आज ही' },
  ft_withinDays: { en: 'within {days} day(s)', ta: '{days} நாளுக்குள்', hi: '{days} दिन के अंदर' },
  ft_basedOn: { en: 'Based on: {symptom} ({level})', ta: 'அடிப்படை: {symptom} ({level})', hi: 'आधार: {symptom} ({level})' },
  ft_patientLabel: { en: 'Patient: {name}', ta: 'நோயாளி: {name}', hi: 'मरीज़: {name}' },
  ft_visitMode: { en: 'Visit mode', ta: 'சந்திப்பு முறை', hi: 'मुलाक़ात का तरीका' },
  ft_optVideoMeet: { en: 'Video — Google Meet', ta: 'வீடியோ — Google Meet', hi: 'वीडियो — Google Meet' },
  ft_optInPersonClinic: { en: 'In-person clinic visit', ta: 'கிளினிக்கில் நேரடி வருகை', hi: 'क्लिनिक में आकर मुलाक़ात' },
  ft_priority: { en: 'Priority', ta: 'முன்னுரிமை', hi: 'प्राथमिकता' },
  ft_dateTime: { en: 'Date & time', ta: 'தேதி & நேரம்', hi: 'तारीख और समय' },
  ft_duration: { en: 'Duration', ta: 'கால அளவு', hi: 'अवधि' },
  ft_minutes: { en: '{n} minutes', ta: '{n} நிமிடங்கள்', hi: '{n} मिनट' },
  ft_reason: { en: 'Reason', ta: 'காரணம்', hi: 'कारण' },
  ft_meetAuto: {
    en: 'A Google Meet link will be created automatically on the clinic calendar.',
    ta: 'கிளினிக் காலண்டரில் Google Meet இணைப்பு தானாக உருவாக்கப்படும்.',
    hi: 'क्लिनिक कैलेंडर पर Google Meet लिंक अपने-आप बन जाएगा।',
  },
  ft_meetLinkOptional: {
    en: 'Google Meet link (optional — can be added later)',
    ta: 'Google Meet இணைப்பு (விருப்பம் — பின்னர் சேர்க்கலாம்)',
    hi: 'Google Meet लिंक (वैकल्पिक — बाद में भी जोड़ सकते हैं)',
  },
  ft_createNewMeet: { en: 'Create a new Meet', ta: 'புதிய Meet உருவாக்கு', hi: 'नया Meet बनाएँ' },
  ft_meetLinkHint: {
    en: 'Paste a link like https://meet.google.com/abc-defg-hij',
    ta: 'https://meet.google.com/abc-defg-hij போன்ற இணைப்பை ஒட்டவும்',
    hi: 'https://meet.google.com/abc-defg-hij जैसा लिंक पेस्ट करें',
  },
  ft_scheduleFollowUp: { en: 'Schedule follow-up', ta: 'பின்தொடர் சந்திப்பைத் திட்டமிடு', hi: 'फॉलो-अप तय करें' },

  // Attach Meet link
  ft_changeMeetLink: { en: 'Change Meet link', ta: 'Meet இணைப்பை மாற்று', hi: 'Meet लिंक बदलें' },
  ft_addMeetLink: { en: 'Add Meet link', ta: 'Meet இணைப்பைச் சேர்', hi: 'Meet लिंक जोड़ें' },
  ft_meetLinkSaved: {
    en: 'Google Meet link saved and patient notified.',
    ta: 'Google Meet இணைப்பு சேமிக்கப்பட்டது, நோயாளிக்குத் தெரிவிக்கப்பட்டது.',
    hi: 'Google Meet लिंक सेव हो गया और मरीज़ को सूचना भेज दी गई।',
  },
  ft_meetLinkSaveFailed: { en: 'Could not save the link.', ta: 'இணைப்பைச் சேமிக்க முடியவில்லை.', hi: 'लिंक सेव नहीं हो सका।' },
  ft_meetLink: { en: 'Google Meet link', ta: 'Google Meet இணைப்பு', hi: 'Google Meet लिंक' },
  ft_newMeet: { en: 'New Meet ↗', ta: 'புதிய Meet ↗', hi: 'नया Meet ↗' },

  // Symptom alerts (doctor)
  ft_responseSent: { en: 'Response sent to the patient.', ta: 'பதில் நோயாளிக்கு அனுப்பப்பட்டது.', hi: 'जवाब मरीज़ को भेज दिया गया।' },
  ft_responseFailed: { en: 'Could not save the response.', ta: 'பதிலைச் சேமிக்க முடியவில்லை.', hi: 'जवाब सेव नहीं हो सका।' },
  ft_severityOf: { en: 'severity {value}/10', ta: 'தீவிரம் {value}/10', hi: 'गंभीरता {value}/10' },
  ft_responseLabel: { en: 'Response: {text}', ta: 'பதில்: {text}', hi: 'जवाब: {text}' },
  ft_respond: { en: 'Respond', ta: 'பதிலளி', hi: 'जवाब दें' },
  ft_responseToPatient: { en: 'Response to patient', ta: 'நோயாளிக்கான பதில்', hi: 'मरीज़ के लिए जवाब' },
  ft_responsePlaceholder: {
    en: 'Advice for the patient (they will see this in their Symptom Tracker)…',
    ta: 'நோயாளிக்கான ஆலோசனை (அவர்களின் அறிகுறி கண்காணிப்பில் இது தெரியும்)…',
    hi: 'मरीज़ के लिए सलाह (यह उन्हें लक्षण ट्रैकर में दिखेगी)…',
  },
  ft_sendKeepMonitoring: { en: 'Send & keep monitoring', ta: 'அனுப்பி கண்காணிப்பைத் தொடர்', hi: 'भेजें और निगरानी जारी रखें' },
  ft_sendClose: { en: 'Send & close', ta: 'அனுப்பி மூடு', hi: 'भेजें और बंद करें' },
  ft_alertsIntro: {
    en: 'Patient-reported symptoms that crossed a triage threshold, most serious first.',
    ta: 'ட்ரையாஜ் வரம்பைத் தாண்டிய நோயாளி தெரிவித்த அறிகுறிகள், மிகத் தீவிரமானவை முதலில்.',
    hi: 'मरीज़ों के बताए वे लक्षण जो ट्रायाज सीमा से ऊपर गए, सबसे गंभीर पहले।',
  },
  ft_showReviewed: { en: 'Show reviewed', ta: 'பார்த்தவற்றையும் காட்டு', hi: 'देखे गए भी दिखाएँ' },
  ft_noOpenAlerts: {
    en: 'No open symptom alerts for your patients.',
    ta: 'உங்கள் நோயாளிகளுக்கு நிலுவையில் உள்ள அறிகுறி எச்சரிக்கைகள் இல்லை.',
    hi: 'आपके मरीज़ों का कोई खुला लक्षण अलर्ट नहीं है।',
  },

  // Patient monitoring card (doctor)
  ft_homeMonitoring: { en: 'Home Monitoring', ta: 'வீட்டுக் கண்காணிப்பு', hi: 'घर पर निगरानी' },
  ft_adherence7dMeds: { en: '7-day medicine adherence', ta: '7 நாள் மருந்து கடைப்பிடிப்பு', hi: '7 दिन में दवा का पालन' },
  ft_openSymptomReports: { en: 'Open symptom reports', ta: 'நிலுவையில் உள்ள அறிகுறி அறிக்கைகள்', hi: 'खुली लक्षण रिपोर्ट' },
  ft_dosesCount: { en: '{taken}/{expected} doses', ta: '{taken}/{expected} டோஸ்கள்', hi: '{taken}/{expected} खुराक' },
  ft_recentSymptoms: { en: 'Recent symptoms', ta: 'சமீபத்திய அறிகுறிகள்', hi: 'हाल के लक्षण' },
  ft_noSymptoms: { en: 'No symptoms reported.', ta: 'அறிகுறிகள் எதுவும் தெரிவிக்கப்படவில்லை.', hi: 'कोई लक्षण नहीं बताया गया।' },

  // Symptom tracker (patient)
  ft_symptomSaveFailed: { en: 'Could not save the symptom.', ta: 'அறிகுறியைச் சேமிக்க முடியவில்லை.', hi: 'लक्षण सेव नहीं हो सका।' },
  ft_noCareTeam: {
    en: 'No doctor is linked to your account yet — book an appointment or grant consent so a doctor can see alerts.',
    ta: 'உங்கள் கணக்குடன் இன்னும் எந்த மருத்துவரும் இணைக்கப்படவில்லை — மருத்துவர் எச்சரிக்கைகளைப் பார்க்க நியமனம் பதிவு செய்யுங்கள் அல்லது சம்மதம் அளியுங்கள்.',
    hi: 'आपके खाते से अभी कोई डॉक्टर नहीं जुड़ा है — अपॉइंटमेंट बुक करें या सहमति दें ताकि डॉक्टर अलर्ट देख सकें।',
  },

  // Prevention library
  ft_gstatus_pending_review: { en: 'pending review', ta: 'பரிசீலனைக்குக் காத்திருக்கிறது', hi: 'समीक्षा बाकी' },
  ft_gstatus_approved: { en: 'approved', ta: 'அங்கீகரிக்கப்பட்டது', hi: 'स्वीकृत' },
  ft_gstatus_archived: { en: 'archived', ta: 'காப்பகப்படுத்தப்பட்டது', hi: 'संग्रहित' },
  ft_reviewPrompt: {
    en: 'Reason / notes for this decision (optional):',
    ta: 'இந்த முடிவுக்கான காரணம் / குறிப்புகள் (விருப்பம்):',
    hi: 'इस फ़ैसले का कारण / नोट (वैकल्पिक):',
  },
  ft_guideApproved: {
    en: 'Guide approved — patients can now see it.',
    ta: 'வழிகாட்டி அங்கீகரிக்கப்பட்டது — இனி நோயாளிகள் பார்க்கலாம்.',
    hi: 'गाइड स्वीकृत — अब मरीज़ इसे देख सकते हैं।',
  },
  ft_guideMoved: { en: 'Guide moved to {status}.', ta: 'வழிகாட்டி "{status}" நிலைக்கு மாற்றப்பட்டது.', hi: 'गाइड "{status}" में भेजी गई।' },
  ft_reviewFailed: { en: 'Review failed.', ta: 'பரிசீலனை தோல்வியடைந்தது.', hi: 'समीक्षा नहीं हो सकी।' },
  ft_approvePublish: { en: 'Approve & publish', ta: 'அங்கீகரித்து வெளியிடு', hi: 'स्वीकृत करें और प्रकाशित करें' },
  ft_unpublish: { en: 'Unpublish', ta: 'வெளியீட்டை நிறுத்து', hi: 'प्रकाशन हटाएँ' },
  ft_archive: { en: 'Archive', ta: 'காப்பகப்படுத்து', hi: 'संग्रहित करें' },
  ft_reviewNotes: { en: 'Review notes: {notes}', ta: 'பரிசீலனைக் குறிப்புகள்: {notes}', hi: 'समीक्षा नोट: {notes}' },
  ft_authorGuide: { en: 'Author a new prevention guide', ta: 'புதிய தடுப்பு வழிகாட்டியை எழுதுங்கள்', hi: 'नई बचाव गाइड लिखें' },
  ft_authorGuideIntro: {
    en: 'New guides start as “pending review” and are hidden from patients until a verified doctor approves them.',
    ta: 'புதிய வழிகாட்டிகள் “பரிசீலனைக்குக் காத்திருக்கிறது” நிலையில் தொடங்கும்; சரிபார்க்கப்பட்ட மருத்துவர் அங்கீகரிக்கும் வரை நோயாளிகளுக்குத் தெரியாது.',
    hi: 'नई गाइड “समीक्षा बाकी” स्थिति में शुरू होती है और सत्यापित डॉक्टर की मंज़ूरी तक मरीज़ों को नहीं दिखती।',
  },
  ft_guideSubmitted: { en: 'Guide submitted for review.', ta: 'வழிகாட்டி பரிசீலனைக்குச் சமர்ப்பிக்கப்பட்டது.', hi: 'गाइड समीक्षा के लिए भेजी गई।' },
  ft_guideCreateFailed: { en: 'Could not create the guide.', ta: 'வழிகாட்டியை உருவாக்க முடியவில்லை.', hi: 'गाइड नहीं बन सकी।' },
  ft_diseaseNameEn: { en: 'Disease name (English)', ta: 'நோயின் பெயர் (ஆங்கிலம்)', hi: 'बीमारी का नाम (अंग्रेज़ी)' },
  ft_category: { en: 'Category', ta: 'வகை', hi: 'श्रेणी' },
  ft_nameTa: { en: 'Name in Tamil (optional)', ta: 'தமிழில் பெயர் (விருப்பம்)', hi: 'तमिल में नाम (वैकल्पिक)' },
  ft_nameHi: { en: 'Name in Hindi (optional)', ta: 'இந்தியில் பெயர் (விருப்பம்)', hi: 'हिंदी में नाम (वैकल्पिक)' },
  ft_oneLineSummary: { en: 'One-line summary', ta: 'ஒரு வரிச் சுருக்கம்', hi: 'एक लाइन में सारांश' },
  ft_preventionSteps: {
    en: 'Prevention steps (one per line)',
    ta: 'தடுப்பு வழிமுறைகள் (ஒரு வரிக்கு ஒன்று)',
    hi: 'बचाव के उपाय (हर लाइन में एक)',
  },
  ft_warningSignsLines: {
    en: 'Warning signs (one per line)',
    ta: 'எச்சரிக்கை அறிகுறிகள் (ஒரு வரிக்கு ஒன்று)',
    hi: 'चेतावनी के लक्षण (हर लाइन में एक)',
  },
  ft_searchKeywords: {
    en: 'Search keywords (comma separated)',
    ta: 'தேடல் சொற்கள் (காற்புள்ளியால் பிரிக்கவும்)',
    hi: 'खोज शब्द (कॉमा से अलग करें)',
  },
  ft_keywordsPlaceholder: { en: 'pink eye, eye flu', ta: 'மெட்ராஸ் ஐ, கண் வலி', hi: 'आँख आना, आई फ्लू' },
  ft_sourceGuideline: { en: 'Source / guideline', ta: 'ஆதாரம் / வழிகாட்டுதல்', hi: 'स्रोत / दिशानिर्देश' },
  ft_submitForReview: { en: 'Submit for review', ta: 'பரிசீலனைக்குச் சமர்ப்பி', hi: 'समीक्षा के लिए भेजें' },
  ft_closeForm: { en: 'Close form', ta: 'படிவத்தை மூடு', hi: 'फ़ॉर्म बंद करें' },
  ft_newGuide: { en: 'New guide', ta: 'புதிய வழிகாட்டி', hi: 'नई गाइड' },
  ft_status: { en: 'Status', ta: 'நிலை', hi: 'स्थिति' },
  ft_nothingToReview: { en: 'Nothing waiting for review.', ta: 'பரிசீலனைக்கு எதுவும் காத்திருக்கவில்லை.', hi: 'समीक्षा के लिए कुछ बाकी नहीं।' },
  ft_noMatchingGuides: { en: 'No matching guides.', ta: 'பொருந்தும் வழிகாட்டிகள் இல்லை.', hi: 'कोई मिलती-जुलती गाइड नहीं।' },

  // My medicines
  ft_doseRecordFailed: { en: 'Could not record the dose.', ta: 'டோஸைப் பதிவு செய்ய முடியவில்லை.', hi: 'खुराक दर्ज नहीं हो सकी।' },
  ft_adherenceShared: {
    en: 'Shared with your doctor to guide follow-ups.',
    ta: 'பின்தொடர் சந்திப்புகளுக்கு உதவ உங்கள் மருத்துவருடன் பகிரப்படுகிறது.',
    hi: 'फॉलो-अप तय करने के लिए आपके डॉक्टर के साथ साझा किया जाता है।',
  },
  ft_medicineDetails: { en: 'Medicine details', ta: 'மருந்து விவரங்கள்', hi: 'दवा की जानकारी' },
  ft_instructions: { en: 'Instructions', ta: 'அறிவுறுத்தல்கள்', hi: 'निर्देश' },
  ft_noExtraDetails: {
    en: 'No extra details were added by your doctor.',
    ta: 'உங்கள் மருத்துவர் கூடுதல் விவரங்கள் எதுவும் சேர்க்கவில்லை.',
    hi: 'आपके डॉक्टर ने कोई अतिरिक्त जानकारी नहीं जोड़ी है।',
  },
  ft_change: { en: 'Change', ta: 'மாற்று', hi: 'बदलें' },

  // Chat assistant
  ft_assistantUnavailable: {
    en: 'The assistant is unavailable right now.',
    ta: 'உதவியாளர் இப்போது கிடைக்கவில்லை.',
    hi: 'असिस्टेंट अभी उपलब्ध नहीं है।',
  },
};
