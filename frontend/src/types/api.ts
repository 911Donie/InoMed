export type UserRole = 'patient' | 'doctor' | 'admin' | 'hospital_admin';

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  phone_number?: string | null;
  role: UserRole;
  status: string;
  mfa_enabled: boolean;
  preferred_language: 'en' | 'ta' | 'hi';
  is_demo: boolean;
  last_login_at?: string | null;
  created_at: string;
  patient_id?: string | null;
  doctor_id?: string | null;
  doctor_verification_status?: string | null;
  hospital_id?: string | null;
}

export interface TokenResponse {
  access_token?: string | null;
  refresh_token?: string | null;
  token_type: string;
  expires_in?: number | null;
  mfa_required: boolean;
  mfa_token?: string | null;
  user?: UserProfile | null;
}

export interface PrescriptionItem {
  id: string;
  medication_name: string;
  dosage: string;
  frequency: string;
  duration_days: number;
  route: string;
  special_instructions?: string | null;
  purpose?: string | null;
  food_timing?: string | null;
  timing_slots?: string[] | null;
  side_effects?: string | null;
  precautions?: string | null;
}

export interface Prescription {
  id: string;
  prescription_group_id: string;
  parent_prescription_id?: string | null;
  patient_id: string;
  creator_doctor_id: string;
  creator_doctor_name?: string | null;
  authorised_editor_doctor_id?: string | null;
  version_number: number;
  status: string;
  diagnosis_reference?: string | null;
  instructions?: string | null;
  amendment_reason?: string | null;
  digital_signature_status: string;
  signature_hash?: string | null;
  valid_until?: string | null;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
  items: PrescriptionItem[];
}

export interface MedicalRecordVersion {
  id: string;
  medical_record_id: string;
  version_number: number;
  editor_doctor_id: string;
  title: string;
  summary: string;
  clinical_content: Record<string, unknown>;
  amendment_reason?: string | null;
  created_at: string;
}

export interface MedicalRecord {
  id: string;
  patient_id: string;
  creator_doctor_id: string;
  creator_doctor_name?: string | null;
  authorised_editor_doctor_id?: string | null;
  record_type: string;
  title: string;
  summary: string;
  clinical_content: Record<string, unknown>;
  version_number: number;
  status: string;
  digital_signature_status: string;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
  versions: MedicalRecordVersion[];
}

export interface VitalMeasurement {
  id: string;
  systolic_bp?: number | null;
  diastolic_bp?: number | null;
  heart_rate_bpm?: number | null;
  blood_glucose_mg_dl?: number | null;
  total_cholesterol_mg_dl?: number | null;
  weight_kg?: number | null;
  height_cm?: number | null;
  bmi?: number | null;
  spo2_percent?: number | null;
  temperature_c?: number | null;
  source: string;
  measured_at: string;
}

export interface PatientEHR {
  patient: {
    id: string;
    user_id: string;
    full_name: string;
    email?: string;
    phone_number?: string;
    medical_record_number: string;
    date_of_birth?: string | null;
    biological_sex: string;
    blood_group: string;
    address?: string | null;
    district?: string | null;
    emergency_contact_name?: string | null;
    emergency_contact_phone?: string | null;
    emergency_contact_relation?: string | null;
    family_history_notes?: string | null;
    lifestyle_factors: Record<string, unknown>;
    is_demo: boolean;
  };
  allergies: Array<{ id: string; allergen: string; reaction: string; severity: string; recorded_at: string; is_active?: boolean }>;
  diagnoses: Array<{
    id: string;
    icd10_code?: string;
    condition_name: string;
    severity: string;
    clinical_status: string;
    diagnosed_date: string;
    doctor_name?: string;
    notes?: string;
  }>;
  medications: Array<{
    id: string;
    medication_name: string;
    dosage: string;
    frequency: string;
    start_date: string;
    is_current: boolean;
  }>;
  consultations: Array<{
    id: string;
    doctor_id: string;
    doctor_name?: string;
    chief_complaint: string;
    clinical_notes: string;
    assessment?: string;
    treatment_plan?: string;
    follow_up_date?: string;
    consultation_date: string;
  }>;
  medical_records: MedicalRecord[];
  prescriptions: Prescription[];
  laboratory_results: Array<{
    id: string;
    test_name: string;
    test_category: string;
    result_value?: number | null;
    result_text: string;
    unit?: string | null;
    reference_range_text?: string | null;
    is_abnormal: boolean;
    lab_name?: string | null;
    collected_at: string;
  }>;
  vital_measurements: VitalMeasurement[];
  vaccinations: Array<{
    id: string;
    vaccine_name: string;
    dose_number: number;
    administered_date: string;
    next_due_date?: string | null;
    administered_by?: string | null;
  }>;
  documents: Array<{
    id: string;
    title: string;
    category: string;
    document_origin: string;
    mime_type: string;
    file_size_bytes: number;
    report_date?: string | null;
    is_encrypted: boolean;
    malware_scan_status: string;
    created_at: string;
  }>;
  admissions: Array<{
    id: string;
    ward_bed?: string | null;
    admission_reason: string;
    status: string;
    admitted_at: string;
    discharged_at?: string | null;
    discharge_summary?: string | null;
  }>;
  correction_requests: Array<{
    id: string;
    medical_record_id: string;
    requested_changes: string;
    status: string;
    reviewer_response?: string | null;
    created_at: string;
  }>;
  timeline: Array<{
    id: string;
    event_type: string;
    date: string;
    title: string;
    subtitle: string;
    details: string;
  }>;
}

export interface RiskIndicator {
  indicator: string;
  observed_measurement: string;
  measurement_date: string;
  reference_range: string;
  historical_trend: string;
  reason_for_alert: string;
  recommended_next_step: string;
  clinician_review_required: boolean;
}


// ---------------- MediBridge modules ----------------

export type Localised<T = string> = Partial<Record<'en' | 'ta' | 'hi', T>>;
export type TriageLevel = 'routine' | 'attention' | 'urgent' | 'emergency';

export interface SymptomLog {
  id: string;
  patient_id: string;
  symptom: string;
  severity: number;
  onset_date?: string | null;
  temperature_c?: number | null;
  notes?: string | null;
  triage_level: TriageLevel;
  triage_reasons: string[];
  doctors_notified: number;
  status: 'open' | 'acknowledged' | 'resolved';
  doctor_response?: string | null;
  reviewed_by?: string | null;
  reviewed_at?: string | null;
  created_at: string;
  // present on POST response
  advice?: Localised;
  no_care_team?: boolean;
  // present on doctor alert list
  patient_name?: string;
  medical_record_number?: string;
}

export interface PreventionGuide {
  id: string;
  slug: string;
  category: 'infectious' | 'seasonal' | 'chronic' | 'lifestyle';
  disease_name: Localised;
  summary: Localised;
  prevention_steps: Localised<string[]>;
  warning_signs: Localised<string[]>;
  keywords: string[];
  source_citation: string;
  status: 'pending_review' | 'approved' | 'archived';
  author_name?: string | null;
  approved_by_name?: string | null;
  approved_at?: string | null;
  review_notes?: string | null;
  updated_at: string;
}

export interface DoseSlot {
  slot: 'morning' | 'afternoon' | 'evening' | 'night';
  status: 'pending' | 'taken' | 'skipped';
}

export interface MedicationScheduleItem {
  prescription_item_id: string;
  prescription_id: string;
  medication_name: string;
  dosage: string;
  frequency: string;
  route: string;
  purpose?: string | null;
  food_timing?: string | null;
  side_effects?: string | null;
  precautions?: string | null;
  special_instructions?: string | null;
  prescribed_by?: string | null;
  start_date: string;
  end_date: string;
  days_left: number;
  slots: DoseSlot[];
}

export interface MedicationSchedule {
  date: string;
  items: MedicationScheduleItem[];
  doses_total: number;
  doses_taken: number;
}

export interface Adherence {
  patient_id: string;
  days: number;
  overall_percent: number | null;
  items: { prescription_item_id: string; medication_name: string; dosage: string; expected: number; taken: number; skipped: number; percent: number | null }[];
}

export interface AppointmentRow {
  id: string;
  patient_id: string;
  patient_name: string;
  doctor_id: string;
  doctor_name: string;
  doctor_specialisation?: string | null;
  scheduled_start: string;
  scheduled_end: string;
  appointment_type: 'in_person' | 'teleconsultation' | 'rural_clinic';
  reason: string;
  status: string;
  is_follow_up: boolean;
  teleconsultation_link?: string | null;
  meeting_provider?: string | null;
  meeting_link_pending?: boolean;
  priority?: 'routine' | 'soon' | 'urgent';
  is_demo: boolean;
}

export interface FollowUpSuggestion {
  patient_id: string;
  based_on_symptom: { id: string; symptom: string; triage_level: TriageLevel } | null;
  suggested_mode: 'in_person' | 'teleconsultation';
  suggested_priority: 'routine' | 'soon' | 'urgent';
  within_days: number;
  rationale: string;
  google_meet_auto: boolean;
}
