import { Dictionary } from './types';

/** Auth screen strings. Keys are prefixed to avoid clashes with other screens. */
export const authStrings: Dictionary = {
  // Mode tabs
  au_tab_signin: { en: 'Sign In', ta: 'உள்நுழை', hi: 'साइन इन' },
  au_tab_register: { en: 'Register Account', ta: 'கணக்கைப் பதிவு செய்', hi: 'खाता बनाएँ' },
  au_tab_reset: { en: 'Password Reset', ta: 'கடவுச்சொல் மீட்டமைப்பு', hi: 'पासवर्ड रीसेट' },

  // Feedback messages
  au_mfa_prompt: {
    en: 'Multi-factor authentication is enabled. Enter the 6-digit authenticator code.',
    ta: 'பல அடுக்கு சரிபார்ப்பு (MFA) இயக்கத்தில் உள்ளது. Authenticator செயலியில் உள்ள 6 இலக்கக் குறியீட்டை உள்ளிடவும்.',
    hi: 'मल्टी-फ़ैक्टर ऑथेंटिकेशन (MFA) चालू है। ऑथेंटिकेटर ऐप का 6 अंकों का कोड डालें।',
  },
  au_err_login: {
    en: 'Login failed. Verify your credentials.',
    ta: 'உள்நுழைய முடியவில்லை. உங்கள் மின்னஞ்சல், கடவுச்சொல்லைச் சரிபார்க்கவும்.',
    hi: 'लॉगिन नहीं हो सका। अपना ईमेल और पासवर्ड जाँचें।',
  },
  au_err_mfa: { en: 'Invalid MFA code.', ta: 'MFA குறியீடு தவறு.', hi: 'MFA कोड गलत है।' },
  au_register_success: {
    en: 'Registration successful. You may now sign in.',
    ta: 'பதிவு வெற்றிகரமாக முடிந்தது. இப்போது உள்நுழையலாம்.',
    hi: 'रजिस्ट्रेशन सफल रहा। अब आप साइन इन कर सकते हैं।',
  },
  au_err_register: { en: 'Registration failed.', ta: 'பதிவு செய்ய முடியவில்லை.', hi: 'रजिस्ट्रेशन नहीं हो सका।' },
  au_dev_token_issued: {
    en: 'Development reset token issued',
    ta: 'சோதனைக்கான மீட்டமைப்பு டோக்கன் வழங்கப்பட்டது',
    hi: 'डेवलपमेंट रीसेट टोकन जारी किया गया',
  },
  au_err_reset_request: {
    en: 'Could not request reset.',
    ta: 'மீட்டமைப்புக் கோரிக்கையை அனுப்ப முடியவில்லை.',
    hi: 'रीसेट का अनुरोध नहीं भेजा जा सका।',
  },
  au_password_updated: {
    en: 'Password updated. Please sign in.',
    ta: 'கடவுச்சொல் மாற்றப்பட்டது. மீண்டும் உள்நுழையவும்.',
    hi: 'पासवर्ड बदल गया। कृपया साइन इन करें।',
  },
  au_err_reset: { en: 'Reset failed.', ta: 'மீட்டமைக்க முடியவில்லை.', hi: 'रीसेट नहीं हो सका।' },

  // Sign-in form
  au_email_address: { en: 'Email Address', ta: 'மின்னஞ்சல் முகவரி', hi: 'ईमेल पता' },
  au_password: { en: 'Password', ta: 'கடவுச்சொல்', hi: 'पासवर्ड' },
  au_signing_in: { en: 'Signing in...', ta: 'உள்நுழைகிறது...', hi: 'साइन इन हो रहा है...' },
  au_secure_signin: { en: 'Secure Sign In', ta: 'பாதுகாப்பாக உள்நுழை', hi: 'सुरक्षित साइन इन' },

  // MFA step
  au_mfa_code_label: { en: 'Authenticator 6-Digit Code', ta: 'Authenticator 6 இலக்கக் குறியீடு', hi: 'ऑथेंटिकेटर का 6 अंकों का कोड' },
  au_verify_mfa: { en: 'Verify MFA & Continue', ta: 'MFA சரிபார்த்துத் தொடரவும்', hi: 'MFA जाँचें और आगे बढ़ें' },

  // Registration form
  au_account_type: { en: 'Account Type', ta: 'கணக்கு வகை', hi: 'खाते का प्रकार' },
  au_type_patient: { en: 'Patient', ta: 'நோயாளி', hi: 'मरीज़' },
  au_type_doctor: {
    en: 'Doctor (Requires Credential Verification)',
    ta: 'மருத்துவர் (சான்றிதழ் சரிபார்ப்பு தேவை)',
    hi: 'डॉक्टर (प्रमाणपत्र जाँच ज़रूरी)',
  },
  au_type_hospital: { en: 'Hospital / Community Clinic', ta: 'மருத்துவமனை / சமூக கிளினிக்', hi: 'अस्पताल / सामुदायिक क्लिनिक' },
  au_full_name: { en: 'Full Name', ta: 'முழுப் பெயர்', hi: 'पूरा नाम' },
  au_phone: { en: 'Phone Number', ta: 'தொலைபேசி எண்', hi: 'फ़ोन नंबर' },
  au_email: { en: 'Email', ta: 'மின்னஞ்சல்', hi: 'ईमेल' },
  au_password_min: { en: 'Password (min 8 chars)', ta: 'கடவுச்சொல் (குறைந்தது 8 எழுத்துகள்)', hi: 'पासवर्ड (कम से कम 8 अक्षर)' },
  au_license_no: { en: 'Medical License Number', ta: 'மருத்துவ உரிம எண்', hi: 'मेडिकल लाइसेंस नंबर' },
  au_licensing_authority: { en: 'Licensing Authority', ta: 'உரிமம் வழங்கிய அமைப்பு', hi: 'लाइसेंस देने वाली संस्था' },
  au_specialisation: { en: 'Specialisation', ta: 'சிறப்புத் துறை', hi: 'विशेषज्ञता' },
  au_qualifications: { en: 'Qualifications', ta: 'கல்வித் தகுதிகள்', hi: 'योग्यताएँ' },
  au_hospital_name: { en: 'Hospital Name', ta: 'மருத்துவமனைப் பெயர்', hi: 'अस्पताल का नाम' },
  au_registration_no: { en: 'Registration Number', ta: 'பதிவு எண்', hi: 'रजिस्ट्रेशन नंबर' },
  au_address: { en: 'Address', ta: 'முகவரி', hi: 'पता' },
  au_city: { en: 'City', ta: 'நகரம்', hi: 'शहर' },
  au_state: { en: 'State', ta: 'மாநிலம்', hi: 'राज्य' },
  au_create_account: { en: 'Create Account', ta: 'கணக்கை உருவாக்கு', hi: 'खाता बनाएँ' },

  // Password reset
  au_account_email: { en: 'Account Email', ta: 'கணக்கு மின்னஞ்சல்', hi: 'खाते का ईमेल' },
  au_request_token: { en: 'Request Token', ta: 'டோக்கனைக் கோரு', hi: 'टोकन मँगाएँ' },
  au_reset_token: {
    en: 'Single-Use Reset Token',
    ta: 'ஒருமுறை பயன்படும் மீட்டமைப்பு டோக்கன்',
    hi: 'एक बार चलने वाला रीसेट टोकन',
  },
  au_new_password: { en: 'New Password', ta: 'புதிய கடவுச்சொல்', hi: 'नया पासवर्ड' },
  au_confirm_reset: { en: 'Confirm Password Reset', ta: 'கடவுச்சொல் மீட்டமைப்பை உறுதிசெய்', hi: 'पासवर्ड रीसेट की पुष्टि करें' },

  // Demo accounts panel
  au_demo_title: { en: 'Synthetic Demo Accounts', ta: 'மாதிரி டெமோ கணக்குகள்', hi: 'नमूना डेमो खाते' },
  au_demo_only: { en: 'DEMO ONLY', ta: 'டெமோ மட்டும்', hi: 'केवल डेमो' },
  au_demo_intro: {
    en: 'Select any synthetic account below to explore role-isolated portals (password auto-filled for demonstration:',
    ta: 'ஒவ்வொரு பங்கிற்குமான தனித் தளத்தைப் பார்க்க, கீழே உள்ள ஏதேனும் ஒரு மாதிரிக் கணக்கைத் தேர்ந்தெடுக்கவும் (டெமோவுக்காகக் கடவுச்சொல் தானாக நிரப்பப்படும்:',
    hi: 'हर भूमिका का अलग पोर्टल देखने के लिए नीचे कोई भी नमूना खाता चुनें (डेमो के लिए पासवर्ड अपने-आप भर जाएगा:',
  },
  au_demo_patient: { en: 'Patient (DEMO)', ta: 'நோயாளி (டெமோ)', hi: 'मरीज़ (डेमो)' },
  au_demo_doctor_verified: { en: 'Verified Doctor (DEMO)', ta: 'சரிபார்க்கப்பட்ட மருத்துவர் (டெமோ)', hi: 'सत्यापित डॉक्टर (डेमो)' },
  au_demo_doctor_unverified: { en: 'Unverified Doctor (DEMO)', ta: 'சரிபார்க்கப்படாத மருத்துவர் (டெமோ)', hi: 'असत्यापित डॉक्टर (डेमो)' },
  au_demo_hospital_admin: { en: 'Hospital Admin (DEMO)', ta: 'மருத்துவமனை நிர்வாகி (டெமோ)', hi: 'अस्पताल एडमिन (डेमो)' },
  au_demo_system_admin: { en: 'System Admin (DEMO)', ta: 'சிஸ்டம் நிர்வாகி (டெமோ)', hi: 'सिस्टम एडमिन (डेमो)' },

  // Security panel
  au_security_title: { en: 'Core Security Guarantees', ta: 'முக்கிய பாதுகாப்பு உத்தரவாதங்கள்', hi: 'मुख्य सुरक्षा गारंटी' },
  au_security_hashing: {
    en: 'Argon2id hashing + TOTP MFA + append-only audit logs',
    ta: 'Argon2id ஹாஷிங் + TOTP MFA + மாற்ற முடியாத தணிக்கைப் பதிவுகள்',
    hi: 'Argon2id हैशिंग + TOTP MFA + न बदले जा सकने वाले ऑडिट लॉग',
  },
  au_security_records: {
    en: 'Immutable versioned prescriptions & records',
    ta: 'மாற்ற முடியாத, பதிப்பு வாரியான மருந்துச்சீட்டுகள் & பதிவுகள்',
    hi: 'न बदले जा सकने वाले, वर्ज़न-सहित पर्चे और रिकॉर्ड',
  },
  au_security_storage: {
    en: 'Encrypted private document storage with expiring URLs',
    ta: 'காலாவதியாகும் இணைப்புகளுடன் குறியாக்கப்பட்ட தனிப்பட்ட ஆவணச் சேமிப்பு',
    hi: 'एन्क्रिप्टेड निजी दस्तावेज़ स्टोरेज, समय-सीमा वाले लिंक के साथ',
  },
};
