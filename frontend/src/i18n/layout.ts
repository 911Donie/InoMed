import { Dictionary } from './types';

/** Layout screen strings. Keys are prefixed to avoid clashes with other screens. */
export const layoutStrings: Dictionary = {
  // App.tsx loading states
  ly_loading_app: { en: 'Loading MediBridge...', ta: 'மெடிபிரிட்ஜ் ஏற்றப்படுகிறது...', hi: 'मेडीब्रिज लोड हो रहा है...' },
  ly_loading: { en: 'Loading...', ta: 'ஏற்றப்படுகிறது...', hi: 'लोड हो रहा है...' },

  // PortalLayout
  ly_toggle_nav: { en: 'Toggle navigation menu', ta: 'மெனுவைத் திற / மூடு', hi: 'मेन्यू खोलें / बंद करें' },
  ly_portal_nav: { en: 'Portal navigation', ta: 'தள வழிசெலுத்தல்', hi: 'पोर्टल नेविगेशन' },

  // User roles (every value of UserRole)
  ly_role_patient: { en: 'Patient', ta: 'நோயாளி', hi: 'मरीज़' },
  ly_role_doctor: { en: 'Doctor', ta: 'மருத்துவர்', hi: 'डॉक्टर' },
  ly_role_hospital_admin: { en: 'Hospital Admin', ta: 'மருத்துவமனை நிர்வாகி', hi: 'अस्पताल एडमिन' },
  ly_role_admin: { en: 'System Admin', ta: 'சிஸ்டம் நிர்வாகி', hi: 'सिस्टम एडमिन' },
};
