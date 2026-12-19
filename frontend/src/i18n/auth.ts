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
  au_hospital_phone: { en: 'Hospital Phone', ta: 'மருத்துவமனை தொலைபேசி', hi: 'अस्पताल फ़ोन' },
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

  // Initial admin setup & getting started panel
  au_admin_setup_title: { en: 'Website Admin Setup', ta: 'இணையதள நிர்வாகி அமைப்பு', hi: 'वेबसाइट एडमिन सेटअप' },
  au_admin_setup_badge: { en: 'FIRST RUN', ta: 'முதல் முறை', hi: 'पहली बार' },
  au_admin_setup_desc: {
    en: 'No administrator account exists yet. Create the website admin first to review and approve registered doctors and hospitals.',
    ta: 'இன்னும் நிர்வாகி கணக்கு இல்லை. பதிவுசெய்யப்பட்ட மருத்துவர்கள் மற்றும் மருத்துவமனைகளை அங்கீகரிக்க முதலில் நிர்வாகி கணக்கை உருவாக்கவும்.',
    hi: 'अभी कोई एडमिन खाता नहीं है। पंजीकृत डॉक्टरों और अस्पतालों को मंज़ूरी देने के लिए पहले वेबसाइट एडमिन खाता बनाएँ।',
  },
  au_admin_setup_btn: { en: 'Create Admin Account', ta: 'நிர்வாகி கணக்கை உருவாக்கு', hi: 'एडमिन खाता बनाएँ' },
  au_admin_created: {
    en: 'Website administrator created. Sign in to review doctor and hospital registrations.',
    ta: 'இணையதள நிர்வாகி உருவாக்கப்பட்டார். மருத்துவர் மற்றும் மருத்துவமனைப் பதிவுகளை அங்கீகரிக்க உள்நுழையவும்.',
    hi: 'वेबसाइट एडमिन बन गया। डॉक्टर और अस्पताल पंजीकरण की समीक्षा के लिए साइन इन करें।',
  },
  au_get_started_title: { en: 'How MediBridge Starts', ta: 'மெடிபிரிட்ஜ் தொடங்கும் முறை', hi: 'मेडीब्रिज की शुरुआत कैसे होती है' },
  au_get_started_1: {
    en: 'Doctors & hospitals register and await approval from the website admin.',
    ta: 'மருத்துவர்கள் & மருத்துவமனைகள் பதிவு செய்து நிர்வாகியின் அங்கீகாரத்திற்காகக் காத்திருப்பார்கள்.',
    hi: 'डॉक्टर और अस्पताल पंजीकरण करते हैं और वेबसाइट एडमिन की मंज़ूरी की प्रतीक्षा करते हैं।',
  },
  au_get_started_2: {
    en: 'Once approved, doctors appear in the verified directory for patients.',
    ta: 'அங்கீகரிக்கப்பட்டதும், நோயாளிகள் பார்க்கும் பட்டியலில் மருத்துவர்கள் இடம்பெறுவார்கள்.',
    hi: 'मंज़ूरी मिलते ही डॉक्टर मरीज़ों की सत्यापित सूची में दिखने लगते हैं।',
  },
  au_get_started_3: {
    en: 'Patients register, book their first consultation, and build their EHR together.',
    ta: 'நோயாளிகள் பதிவு செய்து, முதல் ஆலோசனையை முன்பதிவு செய்து, மருத்துவப் பதிவைத் தொடங்கலாம்.',
    hi: 'मरीज़ पंजीकरण करके पहला परामर्श बुक करते हैं और साथ मिलकर अपना स्वास्थ्य रिकॉर्ड शुरू करते हैं।',
  },
  au_no_verified_doctors: {
    en: 'No verified doctors are available yet. A doctor must register and be approved by the website admin first.',
    ta: 'இன்னும் அங்கீகரிக்கப்பட்ட மருத்துவர்கள் இல்லை. முதலில் மருத்துவர் பதிவு செய்து நிர்வாகி அங்கீகரிக்க வேண்டும்.',
    hi: 'अभी कोई सत्यापित डॉक्टर उपलब्ध नहीं है। पहले डॉक्टर को पंजीकरण कर वेबसाइट एडमिन से मंज़ूरी लेनी होगी।',
  },
  au_no_patients_yet: {
    en: 'No assigned patients yet. Patients appear here once they book an appointment with you or grant consent.',
    ta: 'இன்னும் ஒதுக்கப்பட்ட நோயாளிகள் இல்லை. நோயாளி முன்பதிவு செய்தாலோ சம்மதம் அளித்தாலோ இங்கே தோன்றுவார்.',
    hi: 'अभी कोई मरीज़ जुड़ा नहीं है। जब कोई मरीज़ आपसे अपॉइंटमेंट बुक करेगा या सहमति देगा, तो वह यहाँ दिखेगा।',
  },
  au_saved_creds_title: { en: 'Saved Credentials', ta: 'சேமிக்கப்பட்ட கணக்குகள்', hi: 'सहेजे गए लॉगिन विवरण' },
  au_saved_creds_badge: { en: 'DEV ONLY', ta: 'சோதனை மட்டும்', hi: 'केवल डेव' },
  au_saved_creds_desc: {
    en: 'Registered accounts are listed below. Click any account to fill the sign-in form.',
    ta: 'பதிவுசெய்யப்பட்ட கணக்குகள் கீழே உள்ளன. உள்நுழைவுப் படிவத்தை நிரப்ப ஒன்றைத் தட்டவும்.',
    hi: 'पंजीकृत खाते नीचे दिए गए हैं। साइन-इन फ़ॉर्म भरने के लिए किसी भी खाते पर क्लिक करें।',
  },
  au_saved_creds_empty: {
    en: 'No accounts registered yet.',
    ta: 'இன்னும் எந்தக் கணக்கும் பதிவுசெய்யப்படவில்லை.',
    hi: 'अभी कोई खाता पंजीकृत नहीं है।',
  },
  au_saved_pw_unrecorded: {
    en: 'Password not captured yet (enter once on sign-in to save)',
    ta: 'கடவுச்சொல் இன்னும் சேமிக்கப்படவில்லை (ஒருமுறை உள்நுழைந்து சேமிக்கவும்)',
    hi: 'पासवर्ड अभी सहेजा नहीं गया है (सहेजने के लिए एक बार साइन इन करें)',
  },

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
