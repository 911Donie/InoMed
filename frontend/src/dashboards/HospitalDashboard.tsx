import React, { useState } from 'react';
import { Route, Routes } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Activity, BedDouble, Building2, Calendar, Stethoscope } from 'lucide-react';
import { Radar as RadarIcon } from 'lucide-react';
import { Radar } from '../features/careloop/Radar';
import { PortalLayout, NavItem } from '../layouts/PortalLayout';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { api } from '../services/api';
import { Alert, Badge, Button, Card, Input, StatCard } from '../components/ui/Primitives';
import { drName } from '../features/common';

export const HospitalPortal: React.FC = () => {
  const { t, language } = useAccessibility();
  const qc = useQueryClient();
  const locale = language === 'ta' ? 'ta-IN' : language === 'hi' ? 'hi-IN' : 'en-IN';
  const label = (prefix: string, v: string) => {
    const k = prefix + v;
    const s = t(k);
    return s === k ? v : s;
  };
  const [deptName, setDeptName] = useState('');
  const [deptDesc, setDeptDesc] = useState('');

  const { data: overview } = useQuery<any>({
    queryKey: ['hosp-overview'],
    queryFn: async () => (await api.get('/hospital/overview')).data,
  });

  const { data: departments = [] } = useQuery<any[]>({
    queryKey: ['hosp-depts'],
    queryFn: async () => (await api.get('/hospital/departments')).data,
  });

  const { data: doctors = [] } = useQuery<any[]>({
    queryKey: ['hosp-doctors'],
    queryFn: async () => (await api.get('/hospital/doctors')).data,
  });

  const { data: admissions = [] } = useQuery<any[]>({
    queryKey: ['hosp-admissions'],
    queryFn: async () => (await api.get('/hospital/admissions')).data,
  });

  const { data: appointments = [] } = useQuery<any[]>({
    queryKey: ['hosp-appointments'],
    queryFn: async () => (await api.get('/appointments')).data,
  });

  const navItems: NavItem[] = [
    { to: '/hospital', label: t('overview'), icon: <Activity className="h-4 w-4" />, end: true },
    { to: '/hospital/departments', label: t('departments'), icon: <Building2 className="h-4 w-4" /> },
    { to: '/hospital/doctors', label: t('hs_nav_doctors'), icon: <Stethoscope className="h-4 w-4" /> },
    { to: '/hospital/admissions', label: t('admissions'), icon: <BedDouble className="h-4 w-4" /> },
    { to: '/hospital/appointments', label: t('appointments'), icon: <Calendar className="h-4 w-4" /> },
    { to: '/hospital/radar', label: t('cl_nav_radar'), icon: <RadarIcon className="h-4 w-4" /> },
  ];

  return (
    <PortalLayout portalTitle={t('hs_portal_title')} navItems={navItems}>
      <div className="mb-4">
        <Alert tone="info" title={overview?.hospital?.name || t('hs_default_title')}>
          {(language === 'en' && overview?.access_policy_notice) || t('hs_access_notice')}
        </Alert>
      </div>

      <Routes>
        <Route path="radar" element={<Radar />} />
        <Route
          index
          element={
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatCard label={t('departments')} value={overview?.metrics?.departments_count ?? 0} icon={<Building2 className="h-5 w-5" />} />
              <StatCard label={t('hs_stat_doctors')} value={overview?.metrics?.doctors_count ?? 0} icon={<Stethoscope className="h-5 w-5" />} />
              <StatCard label={t('hs_stat_active_admissions')} value={overview?.metrics?.active_admissions ?? 0} icon={<BedDouble className="h-5 w-5" />} />
              <StatCard label={t('hs_stat_appointments')} value={overview?.metrics?.total_appointments ?? 0} icon={<Calendar className="h-5 w-5" />} />
            </div>
          }
        />

        <Route
          path="departments"
          element={
            <div className="grid gap-6 lg:grid-cols-3">
              <Card className="lg:col-span-2">
                <h2 className="mb-3 text-base font-semibold text-slate-900">{t('hs_departments_title')}</h2>
                <div className="space-y-2.5">
                  {departments.map((d) => (
                    <div key={d.id} className="rounded-lg border border-slate-200 p-3 text-sm">
                      <p className="font-semibold text-slate-900">{d.name}</p>
                      <p className="text-xs text-slate-600">{d.description}</p>
                      {d.head_doctor_name && <p className="mt-1 text-xs text-teal-700">{t('hs_dept_lead', { name: d.head_doctor_name })}</p>}
                    </div>
                  ))}
                </div>
              </Card>
              <Card>
                <h3 className="mb-3 text-sm font-semibold text-slate-900">{t('hs_add_department')}</h3>
                <form
                  className="space-y-2.5"
                  onSubmit={async (e) => {
                    e.preventDefault();
                    await api.post('/hospital/departments', { name: deptName, description: deptDesc });
                    setDeptName('');
                    setDeptDesc('');
                    qc.invalidateQueries({ queryKey: ['hosp-depts'] });
                    qc.invalidateQueries({ queryKey: ['hosp-overview'] });
                  }}
                >
                  <Input label={t('hs_department_name')} required value={deptName} onChange={(e) => setDeptName(e.target.value)} />
                  <Input label={t('hs_description')} value={deptDesc} onChange={(e) => setDeptDesc(e.target.value)} />
                  <Button type="submit" className="w-full">{t('hs_create_department')}</Button>
                </form>
              </Card>
            </div>
          }
        />

        <Route
          path="doctors"
          element={
            <Card>
              <h2 className="mb-3 text-base font-semibold text-slate-900">{t('hs_doctors_title')}</h2>
              <div className="space-y-2.5">
                {doctors.map((d) => (
                  <div key={d.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 p-3 text-sm">
                    <div>
                      <p className="font-semibold">{d.full_name} — {d.specialisation}</p>
                      <p className="text-xs text-slate-600">{t('hs_license')}: {d.medical_license_number} • {d.email}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge tone={d.verification_status === 'approved' ? 'green' : 'amber'}>{label('hs_vstatus_', d.verification_status)}</Badge>
                      {d.verification_status === 'pending' && (
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={async () => {
                            await api.post(`/hospital/doctors/${d.id}/verify`, {
                              decision: 'approved',
                              review_notes: 'Verified by Hospital Administrator',
                            });
                            qc.invalidateQueries({ queryKey: ['hosp-doctors'] });
                          }}
                        >
                          {t('hs_verify_doctor')}
                        </Button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          }
        />

        <Route
          path="admissions"
          element={
            <Card>
              <h2 className="mb-3 text-base font-semibold text-slate-900">{t('hs_admissions_title')}</h2>
              <div className="space-y-3">
                {admissions.length === 0 && <p className="text-sm text-slate-500">{t('hs_no_admissions')}</p>}
                {admissions.map((a) => (
                  <div key={a.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 p-3 text-sm">
                    <div>
                      <p className="font-semibold">{a.patient_name} ({a.mrn})</p>
                      <p className="text-xs text-slate-600">{a.ward_bed || t('hs_general_ward')} • {a.admission_reason}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge tone={a.status === 'admitted' ? 'blue' : 'green'}>{label('hs_adm_', a.status)}</Badge>
                      {a.status === 'admitted' && (
                        <Button
                          size="sm"
                          onClick={async () => {
                            const summary = window.prompt(t('hs_discharge_prompt'));
                            if (!summary) return;
                            await api.post(`/hospital/admissions/${a.id}/discharge`, { discharge_summary: summary });
                            qc.invalidateQueries({ queryKey: ['hosp-admissions'] });
                          }}
                        >
                          {t('hs_discharge')}
                        </Button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          }
        />

        <Route
          path="appointments"
          element={
            <Card>
              <h2 className="mb-3 text-base font-semibold text-slate-900">{t('hs_appointments_title')}</h2>
              <div className="space-y-2.5">
                {appointments.map((a) => (
                  <div key={a.id} className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-xs">
                    <div>
                      <p className="font-semibold text-slate-900">{t('hs_patient_with_doctor', { patient: a.patient_name, doctor: drName(a.doctor_name) })}</p>
                      <p className="text-slate-500">{new Date(a.scheduled_start).toLocaleString(locale)} • {label('hs_atype_', a.appointment_type)}</p>
                    </div>
                    <Badge tone="blue">{label('hs_appt_', a.status)}</Badge>
                  </div>
                ))}
              </div>
            </Card>
          }
        />
      </Routes>
    </PortalLayout>
  );
};

