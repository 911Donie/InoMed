import { Dictionary } from './types';

/** Doctor screen strings. Keys are prefixed to avoid clashes with other screens. */
export const doctorStrings: Dictionary = {
  // Portal shell & navigation
  dr_portal_title: { en: 'Doctor Portal', ta: 'மருத்துவர் தளம்', hi: 'डॉक्टर पोर्टल' },
  dr_nav_ai_review: { en: 'AI & Report Review', ta: 'AI & அறிக்கை ஆய்வு', hi: 'AI और रिपोर्ट समीक्षा' },
  dr_dismiss: { en: 'Dismiss', ta: 'மூடு', hi: 'हटाएँ' },
  dr_cancel: { en: 'Cancel', ta: 'ரத்து செய்', hi: 'रद्द करें' },

  // Verification required screen
  dr_verify_title: {
    en: 'Doctor Credential Verification Required',
    ta: 'மருத்துவர் சான்று சரிபார்ப்பு தேவை',
    hi: 'डॉक्टर प्रमाण-पत्र सत्यापन ज़रूरी',
  },
  dr_verify_status: { en: 'Current Verification Status:', ta: 'தற்போதைய சரிபார்ப்பு நிலை:', hi: 'वर्तमान सत्यापन स्थिति:' },
  dr_verify_body: {
    en: 'Clinical EHR access, prescription authoring, and patient communications are strictly blocked on the server until a System Administrator or Hospital Administrator verifies and approves your medical license.',
    ta: 'சிஸ்டம் நிர்வாகி அல்லது மருத்துவமனை நிர்வாகி உங்கள் மருத்துவ உரிமத்தைச் சரிபார்த்து அங்கீகரிக்கும் வரை, EHR பதிவுகளைப் பார்ப்பது, மருந்துச்சீட்டு எழுதுவது, நோயாளிகளுடன் தொடர்புகொள்வது ஆகியவை சர்வரில் முழுமையாகத் தடுக்கப்பட்டுள்ளன.',
    hi: 'जब तक सिस्टम एडमिन या अस्पताल एडमिन आपके मेडिकल लाइसेंस की जाँच करके उसे मंज़ूरी नहीं देते, तब तक EHR देखना, पर्चे लिखना और मरीज़ों से बातचीत सर्वर पर पूरी तरह बंद है।',
  },
  dr_verif_pending: { en: 'pending', ta: 'நிலுவையில்', hi: 'लंबित' },
  dr_verif_approved: { en: 'approved', ta: 'அங்கீகரிக்கப்பட்டது', hi: 'स्वीकृत' },
  dr_verif_rejected: { en: 'rejected', ta: 'நிராகரிக்கப்பட்டது', hi: 'अस्वीकृत' },

  // Patient selector
  dr_search_label: {
    en: 'Search Authorised Patients (Name or MRN)',
    ta: 'அனுமதிக்கப்பட்ட நோயாளிகளைத் தேடு (பெயர் அல்லது MRN)',
    hi: 'अधिकृत मरीज़ खोजें (नाम या MRN)',
  },
  dr_search_placeholder: {
    en: 'Search within your care scope...',
    ta: 'உங்கள் பராமரிப்பில் உள்ளவர்களிடையே தேடுக...',
    hi: 'अपने मरीज़ों में खोजें...',
  },
  dr_active_patient: { en: 'Active Patient Context', ta: 'தற்போதைய நோயாளி', hi: 'चुना गया मरीज़' },

  // Overview
  dr_stat_patients: { en: 'Authorised Patients', ta: 'அனுமதிக்கப்பட்ட நோயாளிகள்', hi: 'अधिकृत मरीज़' },
  dr_stat_open_alerts: { en: 'Open Symptom Alerts', ta: 'திறந்த அறிகுறி எச்சரிக்கைகள்', hi: 'खुले लक्षण अलर्ट' },
  dr_stat_scheduled: { en: 'Scheduled Appointments', ta: 'திட்டமிட்ட நியமனங்கள்', hi: 'तय अपॉइंटमेंट' },
  dr_stat_risk_review: {
    en: 'Risk Alerts Requiring Review',
    ta: 'ஆய்வு தேவைப்படும் அபாய எச்சரிக்கைகள்',
    hi: 'समीक्षा वाले जोखिम अलर्ट',
  },
  dr_stat_corrections: { en: 'Open Correction Requests', ta: 'திறந்த திருத்தக் கோரிக்கைகள்', hi: 'खुले सुधार अनुरोध' },
  dr_patient_overview: { en: 'Patient Overview: {name}', ta: 'நோயாளி மேலோட்டம்: {name}', hi: 'मरीज़ का सारांश: {name}' },
  dr_mrn: { en: 'MRN:', ta: 'MRN:', hi: 'MRN:' },
  dr_blood_group: { en: 'Blood Group:', ta: 'இரத்த வகை:', hi: 'ब्लड ग्रुप:' },
  dr_dob: { en: 'DOB:', ta: 'பிறந்த தேதி:', hi: 'जन्म तिथि:' },
  dr_sex: { en: 'Sex:', ta: 'பாலினம்:', hi: 'लिंग:' },
  dr_not_recorded: { en: 'Not recorded', ta: 'பதிவு செய்யப்படவில்லை', hi: 'दर्ज नहीं' },
  dr_allergies: { en: 'Allergies:', ta: 'ஒவ்வாமைகள்:', hi: 'एलर्जी:' },
  dr_none_recorded: { en: 'None recorded', ta: 'எதுவும் பதிவு இல்லை', hi: 'कुछ दर्ज नहीं' },
  dr_active_diagnoses: { en: 'Active Diagnoses:', ta: 'தற்போதைய நோயறிதல்கள்:', hi: 'मौजूदा निदान:' },
  dr_uncoded: { en: 'Uncoded', ta: 'குறியீடு இல்லை', hi: 'कोड नहीं' },
  dr_vitals_title: { en: 'Historical Vital Comparison', ta: 'முந்தைய உடல்நிலை அளவீடுகள் ஒப்பீடு', hi: 'पिछले वाइटल्स की तुलना' },
  dr_systolic_bp: { en: 'Systolic BP', ta: 'சிஸ்டாலிக் BP', hi: 'सिस्टोलिक BP' },
  dr_glucose: { en: 'Glucose', ta: 'குளுக்கோஸ்', hi: 'ग्लूकोज़' },
  dr_no_vitals: { en: 'No vitals recorded.', ta: 'உடல்நிலை அளவீடுகள் எதுவும் பதிவு இல்லை.', hi: 'कोई वाइटल्स दर्ज नहीं।' },
  dr_low_bandwidth_vitals: {
    en: 'Low-bandwidth mode enabled; check table in Clinical Workspace.',
    ta: 'குறைந்த இணைய வேக முறை இயக்கத்தில் உள்ளது; மருத்துவ பணியகத்தில் உள்ள அட்டவணையைப் பார்க்கவும்.',
    hi: 'कम बैंडविड्थ मोड चालू है; क्लिनिकल कार्यक्षेत्र में तालिका देखें।',
  },

  // Clinical workspace
  dr_add_record_title: {
    en: 'Add Clinical Record (Signed v1)',
    ta: 'மருத்துவப் பதிவைச் சேர் (கையொப்பமிட்ட v1)',
    hi: 'क्लिनिकल रिकॉर्ड जोड़ें (हस्ताक्षरित v1)',
  },
  dr_record_title: { en: 'Record Title', ta: 'பதிவின் தலைப்பு', hi: 'रिकॉर्ड का शीर्षक' },
  dr_clinical_summary_ph: { en: 'Clinical summary...', ta: 'மருத்துவச் சுருக்கம்...', hi: 'क्लिनिकल सारांश...' },
  dr_sign_finalise: { en: 'Sign & Finalise Record', ta: 'கையொப்பமிட்டு இறுதிசெய்', hi: 'हस्ताक्षर कर अंतिम करें' },
  dr_fb_record_created: {
    en: 'Finalised clinical record created (v1).',
    ta: 'இறுதிசெய்யப்பட்ட மருத்துவப் பதிவு உருவாக்கப்பட்டது (v1).',
    hi: 'अंतिम क्लिनिकल रिकॉर्ड बन गया (v1)।',
  },
  dr_add_consult_title: { en: 'Add Consultation & Diagnosis', ta: 'ஆலோசனை & நோயறிதலைச் சேர்', hi: 'परामर्श और निदान जोड़ें' },
  dr_chief_complaint: { en: 'Chief Complaint', ta: 'முக்கிய புகார்', hi: 'मुख्य शिकायत' },
  dr_clinical_notes: { en: 'Clinical Notes', ta: 'மருத்துவக் குறிப்புகள்', hi: 'क्लिनिकल नोट्स' },
  dr_diagnosis_optional: { en: 'Diagnosis (Optional)', ta: 'நோயறிதல் (விருப்பம்)', hi: 'निदान (वैकल्पिक)' },
  dr_icd_optional: { en: 'ICD-10 Code (Optional)', ta: 'ICD-10 குறியீடு (விருப்பம்)', hi: 'ICD-10 कोड (वैकल्पिक)' },
  dr_save_consult: { en: 'Save Consultation', ta: 'ஆலோசனையைச் சேமி', hi: 'परामर्श सहेजें' },
  dr_fb_consult_saved: {
    en: 'Consultation and diagnosis recorded.',
    ta: 'ஆலோசனையும் நோயறிதலும் பதிவு செய்யப்பட்டன.',
    hi: 'परामर्श और निदान दर्ज हो गए।',
  },
  dr_records_title: {
    en: 'Medical Records (Author-Owned & Versioned)',
    ta: 'மருத்துவப் பதிவுகள் (எழுதியவருக்குச் சொந்தமானவை, பதிப்புகளுடன்)',
    hi: 'मेडिकल रिकॉर्ड (लेखक के स्वामित्व वाले, संस्करण सहित)',
  },
  dr_record_meta: {
    en: 'Author: {author} • Version {version} ({status})',
    ta: 'எழுதியவர்: {author} • பதிப்பு {version} ({status})',
    hi: 'लेखक: {author} • संस्करण {version} ({status})',
  },
  dr_record_status_draft: { en: 'draft', ta: 'வரைவு', hi: 'ड्राफ़्ट' },
  dr_record_status_finalised: { en: 'finalised', ta: 'இறுதிசெய்யப்பட்டது', hi: 'अंतिम' },
  dr_record_status_amended: { en: 'amended', ta: 'திருத்தப்பட்டது', hi: 'संशोधित' },
  dr_record_status_archived: { en: 'archived', ta: 'காப்பகத்தில்', hi: 'संग्रहीत' },
  dr_prompt_amend_reason: {
    en: 'Enter clinical amendment reason:',
    ta: 'திருத்தத்துக்கான மருத்துவக் காரணத்தை உள்ளிடவும்:',
    hi: 'संशोधन का क्लिनिकल कारण लिखें:',
  },
  dr_prompt_updated_summary: {
    en: 'Enter updated clinical summary:',
    ta: 'புதுப்பித்த மருத்துவச் சுருக்கத்தை உள்ளிடவும்:',
    hi: 'अपडेट किया गया क्लिनिकल सारांश लिखें:',
  },
  dr_fb_record_amended: {
    en: 'Record amended (new immutable version created).',
    ta: 'பதிவு திருத்தப்பட்டது (மாற்ற முடியாத புதிய பதிப்பு உருவாக்கப்பட்டது).',
    hi: 'रिकॉर्ड संशोधित हुआ (नया, न बदलने वाला संस्करण बना)।',
  },
  dr_err_amend_blocked: {
    en: 'Amendment blocked by permission rules.',
    ta: 'அனுமதி விதிகளால் திருத்தம் தடுக்கப்பட்டது.',
    hi: 'अनुमति नियमों के कारण संशोधन रोका गया।',
  },
  dr_amend_new_version: { en: 'Amend (New Version)', ta: 'திருத்து (புதிய பதிப்பு)', hi: 'संशोधित करें (नया संस्करण)' },
  dr_upload_title: {
    en: 'Upload Clinician-Verified Medical Report',
    ta: 'மருத்துவர் சரிபார்த்த மருத்துவ அறிக்கையைப் பதிவேற்று',
    hi: 'डॉक्टर द्वारा जाँची गई मेडिकल रिपोर्ट अपलोड करें',
  },
  dr_report_title: { en: 'Report Title', ta: 'அறிக்கையின் தலைப்பு', hi: 'रिपोर्ट का शीर्षक' },
  dr_upload: { en: 'Upload', ta: 'பதிவேற்று', hi: 'अपलोड' },
  dr_fb_upload_ok: {
    en: 'Encrypted clinician-verified report uploaded.',
    ta: 'மருத்துவர் சரிபார்த்த அறிக்கை மறைகுறியாக்கத்துடன் பதிவேற்றப்பட்டது.',
    hi: 'डॉक्टर द्वारा जाँची गई रिपोर्ट एन्क्रिप्ट होकर अपलोड हो गई।',
  },
  dr_err_upload_failed: { en: 'Upload failed.', ta: 'பதிவேற்றம் தோல்வியடைந்தது.', hi: 'अपलोड नहीं हो सका।' },
  dr_audit_title: { en: 'Patient Record Audit Trail', ta: 'நோயாளி பதிவு அணுகல் வரலாறு', hi: 'मरीज़ रिकॉर्ड ऑडिट ट्रेल' },
  dr_outcome_success: { en: 'success', ta: 'வெற்றி', hi: 'सफल' },
  dr_outcome_denied: { en: 'denied', ta: 'மறுக்கப்பட்டது', hi: 'अस्वीकृत' },
  dr_select_patient: { en: 'Select an assigned patient.', ta: 'ஒதுக்கப்பட்ட நோயாளியைத் தேர்ந்தெடுக்கவும்.', hi: 'सौंपा गया मरीज़ चुनें।' },

  // Prescriptions
  dr_rx_create_title: { en: 'Create Digital Prescription', ta: 'டிஜிட்டல் மருந்துச்சீட்டு உருவாக்கு', hi: 'डिजिटल पर्चा बनाएँ' },
  dr_diagnosis_reference: { en: 'Diagnosis Reference', ta: 'நோயறிதல் குறிப்பு', hi: 'निदान संदर्भ' },
  dr_medication_name: { en: 'Medication Name', ta: 'மருந்தின் பெயர்', hi: 'दवा का नाम' },
  dr_medication: { en: 'Medication', ta: 'மருந்து', hi: 'दवा' },
  dr_dosage: { en: 'Dosage', ta: 'அளவு', hi: 'खुराक' },
  dr_dosage_ph: { en: 'e.g., 5 mg', ta: 'எ.கா., 5 mg', hi: 'जैसे, 5 mg' },
  dr_frequency: { en: 'Frequency', ta: 'எத்தனை முறை', hi: 'कितनी बार' },
  dr_duration_days: { en: 'Duration (Days)', ta: 'காலம் (நாட்கள்)', hi: 'अवधि (दिन)' },
  dr_purpose_ph: {
    en: 'e.g., Controls blood pressure',
    ta: 'எ.கா., இரத்த அழுத்தத்தைக் கட்டுப்படுத்தும்',
    hi: 'जैसे, ब्लड प्रेशर नियंत्रित करती है',
  },
  dr_instructions: { en: 'Instructions', ta: 'அறிவுறுத்தல்கள்', hi: 'निर्देश' },
  dr_sign_issue_rx: { en: 'Sign & Issue Prescription', ta: 'கையொப்பமிட்டு மருந்துச்சீட்டு வழங்கு', hi: 'हस्ताक्षर कर पर्चा जारी करें' },
  dr_fb_rx_created: {
    en: 'Digitally signed prescription created.',
    ta: 'டிஜிட்டல் கையொப்பமிட்ட மருந்துச்சீட்டு உருவாக்கப்பட்டது.',
    hi: 'डिजिटल हस्ताक्षर वाला पर्चा बन गया।',
  },
  dr_err_rx_create: {
    en: 'Prescription could not be created.',
    ta: 'மருந்துச்சீட்டை உருவாக்க முடியவில்லை.',
    hi: 'पर्चा नहीं बन सका।',
  },
  dr_prescription: { en: 'Prescription', ta: 'மருந்துச்சீட்டு', hi: 'पर्चा' },
  dr_rx_by: { en: 'By {name} • {date}', ta: '{name} • {date}', hi: '{name} द्वारा • {date}' },
  dr_rx_status_active: { en: 'active', ta: 'செயலில்', hi: 'सक्रिय' },
  dr_rx_status_amended: { en: 'amended', ta: 'திருத்தப்பட்டது', hi: 'संशोधित' },
  dr_rx_status_superseded: { en: 'superseded', ta: 'மாற்றப்பட்டது', hi: 'बदला गया' },
  dr_rx_status_cancelled: { en: 'cancelled', ta: 'ரத்து செய்யப்பட்டது', hi: 'रद्द' },
  dr_amend_version: { en: 'Amend Version', ta: 'பதிப்பைத் திருத்து', hi: 'संस्करण संशोधित करें' },
  dr_n_days: { en: '{n} days', ta: '{n} நாட்கள்', hi: '{n} दिन' },
  dr_amend_rx_title: {
    en: 'Amend Prescription (Creates New Version)',
    ta: 'மருந்துச்சீட்டைத் திருத்து (புதிய பதிப்பு உருவாகும்)',
    hi: 'पर्चा संशोधित करें (नया संस्करण बनेगा)',
  },
  dr_amend_reason: { en: 'Amendment Reason', ta: 'திருத்தத்துக்கான காரணம்', hi: 'संशोधन का कारण' },
  dr_remove_medicine: { en: 'Remove this medicine', ta: 'இந்த மருந்தை நீக்கு', hi: 'यह दवा हटाएँ' },
  dr_confirm_new_version: { en: 'Confirm New Version', ta: 'புதிய பதிப்பை உறுதிசெய்', hi: 'नया संस्करण पक्का करें' },
  dr_fb_rx_amended: {
    en: 'Prescription amended: new version active, previous version preserved.',
    ta: 'மருந்துச்சீட்டு திருத்தப்பட்டது: புதிய பதிப்பு செயலில் உள்ளது, பழைய பதிப்பு பாதுகாக்கப்பட்டது.',
    hi: 'पर्चा संशोधित हुआ: नया संस्करण सक्रिय है, पुराना संस्करण सुरक्षित है।',
  },
  dr_err_amend_rejected: { en: 'Amendment rejected.', ta: 'திருத்தம் நிராகரிக்கப்பட்டது.', hi: 'संशोधन अस्वीकार हुआ।' },

  // AI & risk review
  dr_ai_summary_title: { en: 'AI Traceable Patient Summary', ta: 'ஆதாரத்துடன் AI நோயாளி சுருக்கம்', hi: 'स्रोत सहित AI मरीज़ सारांश' },
  dr_clinician_reviewed: { en: 'Clinician Reviewed', ta: 'மருத்துவர் சரிபார்த்தது', hi: 'डॉक्टर ने जाँचा' },
  dr_awaiting_review: { en: 'Awaiting Doctor Review', ta: 'மருத்துவர் சரிபார்ப்புக்குக் காத்திருக்கிறது', hi: 'डॉक्टर की जाँच बाकी' },
  dr_ai_diagnoses: {
    en: 'Diagnoses (with Record Traceability):',
    ta: 'நோயறிதல்கள் (பதிவு ஆதாரத்துடன்):',
    hi: 'निदान (रिकॉर्ड स्रोत सहित):',
  },
  dr_abnormal_labs: { en: 'Abnormal Labs:', ta: 'இயல்பற்ற பரிசோதனை முடிவுகள்:', hi: 'असामान्य लैब नतीजे:' },
  dr_missing_fields: {
    en: 'Unavailable / Missing EHR Fields:',
    ta: 'கிடைக்காத / விடுபட்ட EHR விவரங்கள்:',
    hi: 'उपलब्ध नहीं / छूटे हुए EHR विवरण:',
  },
  dr_confirm_review: { en: 'Confirm Clinician Review', ta: 'மருத்துவர் சரிபார்ப்பை உறுதிசெய்', hi: 'डॉक्टर जाँच पक्की करें' },
  dr_fb_ai_reviewed: {
    en: 'AI summary marked as clinician reviewed.',
    ta: 'AI சுருக்கம் மருத்துவர் சரிபார்த்ததாகக் குறிக்கப்பட்டது.',
    hi: 'AI सारांश को डॉक्टर द्वारा जाँचा गया चिह्नित किया गया।',
  },
  dr_risk_title: {
    en: 'Risk Indicators & Preventive Care Approval',
    ta: 'அபாயக் குறிகாட்டிகள் & தடுப்பு பராமரிப்பு அங்கீகாரம்',
    hi: 'जोखिम संकेत और निवारक देखभाल मंज़ूरी',
  },
  dr_suggested_preventive: { en: 'Suggested Preventive Items', ta: 'பரிந்துரைக்கப்பட்ட தடுப்பு நடவடிக்கைகள்', hi: 'सुझाए गए बचाव उपाय' },
  dr_approve: { en: 'Approve', ta: 'அங்கீகரி', hi: 'मंज़ूर करें' },
  dr_fb_preventive_approved: {
    en: 'Preventive care item approved for patient.',
    ta: 'நோயாளிக்கான தடுப்பு பராமரிப்பு அங்கீகரிக்கப்பட்டது.',
    hi: 'मरीज़ के लिए बचाव उपाय मंज़ूर किया गया।',
  },

  // Appointments
  dr_followup_desc: {
    en: 'Schedule a follow-up for {name} — in person or over Google Meet, prioritised by their recent symptoms.',
    ta: '{name} அவர்களுக்குப் பின்தொடர் சந்திப்பைத் திட்டமிடுங்கள் — நேரில் அல்லது Google Meet மூலம், சமீபத்திய அறிகுறிகளின் அடிப்படையில் முன்னுரிமையுடன்.',
    hi: '{name} के लिए फॉलो-अप तय करें — सीधे मिलकर या Google Meet पर, हाल के लक्षणों के आधार पर प्राथमिकता के साथ।',
  },
  dr_the_active_patient: { en: 'the active patient', ta: 'தற்போதைய நோயாளி', hi: 'चुने गए मरीज़' },
  dr_schedule_followup: { en: 'Schedule follow-up', ta: 'பின்தொடர்தலைத் திட்டமிடு', hi: 'फॉलो-अप तय करें' },
  dr_appt_schedule_title: { en: 'Appointment Schedule', ta: 'நியமன அட்டவணை', hi: 'अपॉइंटमेंट सूची' },
  dr_no_appts: { en: 'No appointments yet.', ta: 'இன்னும் நியமனங்கள் இல்லை.', hi: 'अभी कोई अपॉइंटमेंट नहीं।' },
  dr_appt_type_in_person: { en: 'in person', ta: 'நேரில்', hi: 'सीधे मिलकर' },
  dr_appt_type_teleconsultation: { en: 'teleconsultation', ta: 'ஆன்லைன் ஆலோசனை', hi: 'ऑनलाइन परामर्श' },
  dr_appt_status_scheduled: { en: 'scheduled', ta: 'திட்டமிடப்பட்டது', hi: 'तय' },
  dr_appt_status_rescheduled: { en: 'rescheduled', ta: 'மாற்றியமைக்கப்பட்டது', hi: 'समय बदला' },
  dr_appt_status_completed: { en: 'completed', ta: 'முடிந்தது', hi: 'पूरा' },
  dr_appt_status_cancelled: { en: 'cancelled', ta: 'ரத்து செய்யப்பட்டது', hi: 'रद्द' },
  dr_mark_completed: { en: 'Mark Completed', ta: 'முடிந்ததாகக் குறி', hi: 'पूरा चिह्नित करें' },

  // Messages
  dr_comms_title: { en: 'Patient Communications', ta: 'நோயாளி தொடர்புகள்', hi: 'मरीज़ों से बातचीत' },
  dr_message_patient_title: { en: 'Message Active Patient', ta: 'தற்போதைய நோயாளிக்குச் செய்தி அனுப்பு', hi: 'चुने गए मरीज़ को संदेश' },
  dr_subject: { en: 'Subject', ta: 'தலைப்பு', hi: 'विषय' },
  dr_message: { en: 'Message', ta: 'செய்தி', hi: 'संदेश' },
  dr_send_secure: { en: 'Send Secure Message', ta: 'பாதுகாப்பான செய்தியை அனுப்பு', hi: 'सुरक्षित संदेश भेजें' },

  // Availability
  dr_avail_title: {
    en: 'Manage Clinic & Teleconsultation Availability',
    ta: 'கிளினிக் & ஆன்லைன் ஆலோசனை நேரங்களை நிர்வகி',
    hi: 'क्लिनिक और ऑनलाइन परामर्श का समय प्रबंधित करें',
  },
  dr_monday_slots: { en: 'Monday Slots', ta: 'திங்கள் நேரங்கள்', hi: 'सोमवार के समय' },
  dr_enable_tele: {
    en: 'Enable Teleconsultation Bookings',
    ta: 'ஆன்லைன் ஆலோசனை முன்பதிவை இயக்கு',
    hi: 'ऑनलाइन परामर्श बुकिंग चालू करें',
  },
  dr_save_avail: { en: 'Save Availability', ta: 'நேரங்களைச் சேமி', hi: 'उपलब्धता सहेजें' },
  dr_fb_avail_saved: {
    en: 'Availability schedule updated.',
    ta: 'நேர அட்டவணை புதுப்பிக்கப்பட்டது.',
    hi: 'उपलब्धता का समय अपडेट हो गया।',
  },
};
