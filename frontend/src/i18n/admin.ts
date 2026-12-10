import { Dictionary } from './types';

/** Admin screen strings. Keys are prefixed to avoid clashes with other screens. */
export const adminStrings: Dictionary = {
  ad_portal_title: { en: 'System Admin Portal', ta: 'கணினி நிர்வாகத் தளம்', hi: 'सिस्टम एडमिन पोर्टल' },
  ad_privacy_title: { en: 'Clinical Privacy Isolation Active', ta: 'மருத்துவத் தனியுரிமைப் பாதுகாப்பு செயலில் உள்ளது', hi: 'क्लिनिकल गोपनीयता सुरक्षा चालू है' },
  ad_access_notice: {
    en: 'System administrators do not have unrestricted access to clinical records.',
    ta: 'கணினி நிர்வாகிகள் மருத்துவப் பதிவுகளைக் கட்டுப்பாடின்றி அணுக முடியாது.',
    hi: 'सिस्टम एडमिन मरीज़ों के क्लिनिकल रिकॉर्ड बिना रोक-टोक नहीं देख सकते।',
  },
  ad_dismiss: { en: 'Dismiss', ta: 'மூடு', hi: 'बंद करें' },

  // Overview stats
  ad_stat_total_accounts: { en: 'Total Accounts', ta: 'மொத்தக் கணக்குகள்', hi: 'कुल खाते' },
  ad_stat_pending_doctors: { en: 'Pending Doctor Approvals', ta: 'நிலுவையில் உள்ள மருத்துவர் ஒப்புதல்கள்', hi: 'लंबित डॉक्टर स्वीकृतियाँ' },
  ad_stat_pending_hospitals: { en: 'Pending Hospitals', ta: 'நிலுவையில் உள்ள மருத்துவமனைகள்', hi: 'लंबित अस्पताल' },
  ad_stat_denials: { en: 'Access Denials Logged', ta: 'பதிவான அணுகல் மறுப்புகள்', hi: 'रोके गए एक्सेस प्रयास' },

  // Doctor verifications
  ad_verif_title: { en: 'Doctor Credential Verification Queue', ta: 'மருத்துவர் சான்றுச் சரிபார்ப்பு வரிசை', hi: 'डॉक्टर प्रमाण-पत्र सत्यापन सूची' },
  ad_license: { en: 'License', ta: 'உரிமம்', hi: 'लाइसेंस' },
  ad_approve: { en: 'Approve', ta: 'அங்கீகரி', hi: 'स्वीकार करें' },
  ad_reject: { en: 'Reject', ta: 'நிராகரி', hi: 'अस्वीकार करें' },
  ad_approved_feedback: { en: 'Approved {name}.', ta: '{name} அங்கீகரிக்கப்பட்டார்.', hi: '{name} को स्वीकृत किया गया।' },
  ad_vstatus_pending: { en: 'Pending', ta: 'நிலுவையில்', hi: 'लंबित' },
  ad_vstatus_approved: { en: 'Approved', ta: 'அங்கீகரிக்கப்பட்டது', hi: 'स्वीकृत' },
  ad_vstatus_rejected: { en: 'Rejected', ta: 'நிராகரிக்கப்பட்டது', hi: 'अस्वीकृत' },

  // Account management
  ad_users_title: { en: 'Account Management', ta: 'கணக்கு மேலாண்மை', hi: 'खाता प्रबंधन' },
  ad_col_name: { en: 'Name', ta: 'பெயர்', hi: 'नाम' },
  ad_col_email: { en: 'Email', ta: 'மின்னஞ்சல்', hi: 'ईमेल' },
  ad_col_role: { en: 'Role', ta: 'பங்கு', hi: 'भूमिका' },
  ad_col_status: { en: 'Status', ta: 'நிலை', hi: 'स्थिति' },
  ad_col_action: { en: 'Action', ta: 'செயல்', hi: 'कार्रवाई' },
  ad_suspend: { en: 'Suspend', ta: 'இடைநிறுத்து', hi: 'निलंबित करें' },
  ad_activate: { en: 'Activate', ta: 'செயல்படுத்து', hi: 'सक्रिय करें' },
  ad_role_patient: { en: 'Patient', ta: 'நோயாளி', hi: 'मरीज़' },
  ad_role_doctor: { en: 'Doctor', ta: 'மருத்துவர்', hi: 'डॉक्टर' },
  ad_role_admin: { en: 'Admin', ta: 'நிர்வாகி', hi: 'एडमिन' },
  ad_role_hospital_admin: { en: 'Hospital admin', ta: 'மருத்துவமனை நிர்வாகி', hi: 'अस्पताल एडमिन' },
  ad_ustatus_active: { en: 'Active', ta: 'செயலில்', hi: 'सक्रिय' },
  ad_ustatus_suspended: { en: 'Suspended', ta: 'இடைநிறுத்தப்பட்டது', hi: 'निलंबित' },
  ad_ustatus_pending_verification: { en: 'Pending verification', ta: 'சரிபார்ப்பு நிலுவையில்', hi: 'सत्यापन बाकी' },

  // Hospitals
  ad_hospitals_title: { en: 'Hospital Registrations', ta: 'மருத்துவமனைப் பதிவுகள்', hi: 'अस्पताल पंजीकरण' },
  ad_approve_hospital: { en: 'Approve Hospital', ta: 'மருத்துவமனையை அங்கீகரி', hi: 'अस्पताल स्वीकार करें' },

  // Security events
  ad_security_title: { en: 'Security Events & Audit Metadata', ta: 'பாதுகாப்பு நிகழ்வுகள் & தணிக்கை விவரங்கள்', hi: 'सुरक्षा घटनाएँ और ऑडिट विवरण' },
  ad_col_time: { en: 'Time', ta: 'நேரம்', hi: 'समय' },
  ad_col_actor_role: { en: 'Actor Role', ta: 'செய்தவரின் பங்கு', hi: 'करने वाले की भूमिका' },
  ad_col_event: { en: 'Event', ta: 'நிகழ்வு', hi: 'घटना' },
  ad_col_outcome: { en: 'Outcome', ta: 'முடிவு', hi: 'परिणाम' },
  ad_outcome_success: { en: 'Success', ta: 'வெற்றி', hi: 'सफल' },
  ad_outcome_denied: { en: 'Denied', ta: 'மறுக்கப்பட்டது', hi: 'रोका गया' },
  ad_outcome_error: { en: 'Error', ta: 'பிழை', hi: 'त्रुटि' },
};
