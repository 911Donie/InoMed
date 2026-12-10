import React, { useState } from 'react';
import { Route, Routes } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Activity, BedDouble, Building2, Calendar, Stethoscope } from 'lucide-react';
import { PortalLayout, NavItem } from '../layouts/PortalLayout';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { api } from '../services/api';
import { Alert, Badge, Button, Card, Input, StatCard } from '../components/ui/Primitives';
import { drName } from '../features/common';

export const HospitalPortal: React.FC = () => {
  const { t } = useAccessibility();
  const qc = useQueryClient();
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
    { to: '/hospital/doctors', label: 'Hospital Doctors', icon: <Stethoscope className="h-4 w-4" /> },
    { to: '/hospital/admissions', label: t('admissions'), icon: <BedDouble className="h-4 w-4" /> },
    { to: '/hospital/appointments', label: t('appointments'), icon: <Calendar className="h-4 w-4" /> },
  ];

  return (
    <PortalLayout portalTitle="Hospital Portal" navItems={navItems}>
      <div className="mb-4">
        <Alert tone="info" title={overview?.hospital?.name || 'Hospital Institution Portal'}>
          {overview?.access_policy_notice || 'Hospital access is restricted to patients with an active admission or explicit hospital consent.'}
        </Alert>
      </div>

      <Routes>
        <Route
          index
          element={
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatCard label="Departments" value={overview?.metrics?.departments_count ?? 0} icon={<Building2 className="h-5 w-5" />} />
              <StatCard label="Doctors" value={overview?.metrics?.doctors_count ?? 0} icon={<Stethoscope className="h-5 w-5" />} />
              <StatCard label="Active Admissions" value={overview?.metrics?.active_admissions ?? 0} icon={<BedDouble className="h-5 w-5" />} />
              <StatCard label="Coordinated Appointments" value={overview?.metrics?.total_appointments ?? 0} icon={<Calendar className="h-5 w-5" />} />
            </div>
          }
        />

        <Route
          path="departments"
          element={
            <div className="grid gap-6 lg:grid-cols-3">
              <Card className="lg:col-span-2">
                <h2 className="mb-3 text-base font-bold text-slate-900">Hospital Departments</h2>
                <div className="space-y-2.5">
                  {departments.map((d) => (
                    <div key={d.id} className="rounded-lg border border-slate-200 p-3 text-sm">
                      <p className="font-bold text-slate-900">{d.name}</p>
                      <p className="text-xs text-slate-600">{d.description}</p>
                      {d.head_doctor_name && <p className="mt-1 text-xs text-teal-700">Lead: {d.head_doctor_name}</p>}
                    </div>
                  ))}
                </div>
              </Card>
              <Card>
                <h3 className="mb-3 text-sm font-bold text-slate-900">Add Department</h3>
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
                  <Input label="Department Name" required value={deptName} onChange={(e) => setDeptName(e.target.value)} />
                  <Input label="Description" value={deptDesc} onChange={(e) => setDeptDesc(e.target.value)} />
                  <Button type="submit" className="w-full">Create Department</Button>
                </form>
              </Card>
            </div>
          }
        />

        <Route
          path="doctors"
          element={
            <Card>
              <h2 className="mb-3 text-base font-bold text-slate-900">Institutional Doctors & Verification</h2>
              <div className="space-y-2.5">
                {doctors.map((d) => (
                  <div key={d.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 p-3 text-sm">
                    <div>
                      <p className="font-bold">{d.full_name} — {d.specialisation}</p>
                      <p className="text-xs text-slate-600">License: {d.medical_license_number} • {d.email}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge tone={d.verification_status === 'approved' ? 'green' : 'amber'}>{d.verification_status}</Badge>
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
                          Verify Doctor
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
              <h2 className="mb-3 text-base font-bold text-slate-900">Patient Admissions & Discharge Workflows</h2>
              <div className="space-y-3">
                {admissions.length === 0 && <p className="text-sm text-slate-500">No active inpatient admissions recorded.</p>}
                {admissions.map((a) => (
                  <div key={a.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 p-3 text-sm">
                    <div>
                      <p className="font-bold">{a.patient_name} ({a.mrn})</p>
                      <p className="text-xs text-slate-600">{a.ward_bed || 'General Ward'} • {a.admission_reason}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge tone={a.status === 'admitted' ? 'blue' : 'green'}>{a.status}</Badge>
                      {a.status === 'admitted' && (
                        <Button
                          size="sm"
                          onClick={async () => {
                            const summary = window.prompt('Enter discharge summary:');
                            if (!summary) return;
                            await api.post(`/hospital/admissions/${a.id}/discharge`, { discharge_summary: summary });
                            qc.invalidateQueries({ queryKey: ['hosp-admissions'] });
                          }}
                        >
                          Discharge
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
              <h2 className="mb-3 text-base font-bold text-slate-900">Hospital Appointment Coordination</h2>
              <div className="space-y-2.5">
                {appointments.map((a) => (
                  <div key={a.id} className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-xs">
                    <div>
                      <p className="font-bold text-slate-900">{a.patient_name} with {drName(a.doctor_name)}</p>
                      <p className="text-slate-500">{new Date(a.scheduled_start).toLocaleString()} • {a.appointment_type}</p>
                    </div>
                    <Badge tone="blue">{a.status}</Badge>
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

