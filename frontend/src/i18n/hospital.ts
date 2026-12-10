import { Dictionary } from './types';

/** Hospital screen strings. Keys are prefixed to avoid clashes with other screens. */
export const hospitalStrings: Dictionary = {
  hs_portal_title: { en: 'Hospital Portal', ta: 'மருத்துவமனை தளம்', hi: 'अस्पताल पोर्टल' },
  hs_nav_doctors: { en: 'Hospital Doctors', ta: 'மருத்துவமனை மருத்துவர்கள்', hi: 'अस्पताल के डॉक्टर' },
  hs_default_title: { en: 'Hospital Institution Portal', ta: 'மருத்துவமனை நிறுவனத் தளம்', hi: 'अस्पताल संस्थान पोर्टल' },
  hs_access_notice: {
    en: 'Hospital access is restricted to patients with an active admission or explicit hospital consent.',
    ta: 'தற்போது சேர்க்கப்பட்டுள்ள அல்லது மருத்துவமனைக்கு வெளிப்படையாகச் சம்மதம் அளித்த நோயாளிகளின் தகவல்களை மட்டுமே மருத்துவமனை அணுக முடியும்.',
    hi: 'अस्पताल केवल उन्हीं मरीज़ों की जानकारी देख सकता है जो अभी भर्ती हैं या जिन्होंने अस्पताल को साफ़ तौर पर सहमति दी है।',
  },

  // Overview stats
  hs_stat_doctors: { en: 'Doctors', ta: 'மருத்துவர்கள்', hi: 'डॉक्टर' },
  hs_stat_active_admissions: { en: 'Active Admissions', ta: 'தற்போதைய சேர்க்கைகள்', hi: 'मौजूदा भर्ती' },
  hs_stat_appointments: { en: 'Coordinated Appointments', ta: 'ஒருங்கிணைக்கப்பட்ட நியமனங்கள்', hi: 'समन्वित अपॉइंटमेंट' },

  // Departments
  hs_departments_title: { en: 'Hospital Departments', ta: 'மருத்துவமனைத் துறைகள்', hi: 'अस्पताल के विभाग' },
  hs_dept_lead: { en: 'Lead: {name}', ta: 'தலைவர்: {name}', hi: 'प्रमुख: {name}' },
  hs_add_department: { en: 'Add Department', ta: 'துறையைச் சேர்', hi: 'विभाग जोड़ें' },
  hs_department_name: { en: 'Department Name', ta: 'துறையின் பெயர்', hi: 'विभाग का नाम' },
  hs_description: { en: 'Description', ta: 'விளக்கம்', hi: 'विवरण' },
  hs_create_department: { en: 'Create Department', ta: 'துறையை உருவாக்கு', hi: 'विभाग बनाएँ' },

  // Doctors
  hs_doctors_title: { en: 'Institutional Doctors & Verification', ta: 'நிறுவன மருத்துவர்கள் & சரிபார்ப்பு', hi: 'संस्थान के डॉक्टर और सत्यापन' },
  hs_license: { en: 'License', ta: 'உரிமம்', hi: 'लाइसेंस' },
  hs_verify_doctor: { en: 'Verify Doctor', ta: 'மருத்துவரைச் சரிபார்', hi: 'डॉक्टर सत्यापित करें' },
  hs_vstatus_pending: { en: 'Pending', ta: 'நிலுவையில்', hi: 'लंबित' },
  hs_vstatus_approved: { en: 'Approved', ta: 'அங்கீகரிக்கப்பட்டது', hi: 'स्वीकृत' },
  hs_vstatus_rejected: { en: 'Rejected', ta: 'நிராகரிக்கப்பட்டது', hi: 'अस्वीकृत' },

  // Admissions
  hs_admissions_title: { en: 'Patient Admissions & Discharge Workflows', ta: 'நோயாளி சேர்க்கை & டிஸ்சார்ஜ்', hi: 'मरीज़ों की भर्ती और छुट्टी' },
  hs_no_admissions: { en: 'No active inpatient admissions recorded.', ta: 'தற்போது உள்நோயாளி சேர்க்கைகள் எதுவும் இல்லை.', hi: 'अभी कोई मरीज़ भर्ती नहीं है।' },
  hs_general_ward: { en: 'General Ward', ta: 'பொது வார்டு', hi: 'जनरल वार्ड' },
  hs_discharge_prompt: { en: 'Enter discharge summary:', ta: 'டிஸ்சார்ஜ் சுருக்கத்தை உள்ளிடவும்:', hi: 'डिस्चार्ज सारांश लिखें:' },
  hs_discharge: { en: 'Discharge', ta: 'டிஸ்சார்ஜ்', hi: 'डिस्चार्ज करें' },
  hs_adm_admitted: { en: 'Admitted', ta: 'சேர்க்கப்பட்டுள்ளார்', hi: 'भर्ती' },
  hs_adm_discharged: { en: 'Discharged', ta: 'டிஸ்சார்ஜ் ஆனார்', hi: 'छुट्टी मिली' },

  // Appointments
  hs_appointments_title: { en: 'Hospital Appointment Coordination', ta: 'மருத்துவமனை நியமன ஒருங்கிணைப்பு', hi: 'अस्पताल अपॉइंटमेंट प्रबंधन' },
  hs_patient_with_doctor: { en: '{patient} with {doctor}', ta: '{patient} — {doctor} உடன்', hi: '{patient} — {doctor} के साथ' },
  hs_appt_scheduled: { en: 'Scheduled', ta: 'திட்டமிடப்பட்டது', hi: 'तय' },
  hs_appt_rescheduled: { en: 'Rescheduled', ta: 'மாற்றியமைக்கப்பட்டது', hi: 'समय बदला' },
  hs_appt_completed: { en: 'Completed', ta: 'முடிந்தது', hi: 'पूरा हुआ' },
  hs_appt_cancelled: { en: 'Cancelled', ta: 'ரத்து செய்யப்பட்டது', hi: 'रद्द' },
  hs_atype_in_person: { en: 'In person', ta: 'நேரில்', hi: 'आमने-सामने' },
  hs_atype_teleconsultation: { en: 'Teleconsultation', ta: 'தொலை ஆலோசனை', hi: 'ऑनलाइन परामर्श' },
  hs_atype_rural_clinic: { en: 'Rural clinic', ta: 'கிராமப்புற கிளினிக்', hi: 'ग्रामीण क्लिनिक' },
};
