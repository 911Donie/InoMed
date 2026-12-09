import React, { useState } from 'react';
import { Route, Routes } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Activity, Building2, CheckSquare, ShieldAlert, Users } from 'lucide-react';
import { PortalLayout, NavItem } from '../layouts/PortalLayout';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { api } from '../services/api';
import { Alert, Badge, Button, Card, StatCard } from '../components/ui/Primitives';

export const AdminPortal: React.FC = () => {
  const { t } = useAccessibility();
  const qc = useQueryClient();
  const [feedback, setFeedback] = useState<string | null>(null);

  const { data: overview } = useQuery<any>({
    queryKey: ['admin-overview'],
    queryFn: async () => (await api.get('/admin/overview')).data,
  });

  const { data: usersData } = useQuery<any>({
    queryKey: ['admin-users'],
    queryFn: async () => (await api.get('/admin/users')).data,
  });

  const { data: verifications = [] } = useQuery<any[]>({
    queryKey: ['admin-verifications'],
    queryFn: async () => (await api.get('/admin/doctor-verifications')).data,
  });

  const { data: hospitals = [] } = useQuery<any[]>({
    queryKey: ['admin-hospitals'],
    queryFn: async () => (await api.get('/admin/hospitals')).data,
  });

  const { data: securityEvents = [] } = useQuery<any[]>({
    queryKey: ['admin-security-events'],
    queryFn: async () => (await api.get('/admin/security-events')).data,
  });

  const navItems: NavItem[] = [
    { to: '/admin', label: t('overview'), icon: <Activity className="h-4 w-4" />, end: true },
    { to: '/admin/verifications', label: t('verifications'), icon: <CheckSquare className="h-4 w-4" /> },
    { to: '/admin/users', label: t('userManagement'), icon: <Users className="h-4 w-4" /> },
    { to: '/admin/hospitals', label: t('hospitals'), icon: <Building2 className="h-4 w-4" /> },
    { to: '/admin/security', label: t('securityAudit'), icon: <ShieldAlert className="h-4 w-4" /> },
  ];

  return (
    <PortalLayout portalTitle="System Admin Portal" navItems={navItems}>
      <div className="mb-4">
        <Alert tone="info" title="Clinical Privacy Isolation Active">
          {overview?.clinical_access_notice || 'System administrators do not have unrestricted access to clinical records.'}
        </Alert>
      </div>

      {feedback && (
        <div className="mb-4 flex items-center justify-between rounded-lg border border-sky-200 bg-sky-50 px-4 py-2 text-sm">
          <span>{feedback}</span>
          <button onClick={() => setFeedback(null)} className="text-xs underline">Dismiss</button>
        </div>
      )}

      <Routes>
        <Route
          index
          element={
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatCard label="Total Accounts" value={overview?.total_users ?? 0} icon={<Users className="h-5 w-5" />} />
              <StatCard label="Pending Doctor Approvals" value={overview?.pending_doctor_verifications ?? 0} icon={<CheckSquare className="h-5 w-5" />} />
              <StatCard label="Pending Hospitals" value={overview?.pending_hospitals ?? 0} icon={<Building2 className="h-5 w-5" />} />
              <StatCard label="Access Denials Logged" value={overview?.security_denials_count ?? 0} icon={<ShieldAlert className="h-5 w-5" />} />
            </div>
          }
        />

        <Route
          path="verifications"
          element={
            <Card>
              <h2 className="mb-3 text-base font-bold text-slate-900">Doctor Credential Verification Queue</h2>
              <div className="space-y-3">
                {verifications.map((v) => (
                  <div key={v.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 p-3 text-sm">
                    <div>
                      <p className="font-bold text-slate-900">{v.doctor_name} — {v.specialisation}</p>
                      <p className="text-xs text-slate-600">
                        License: <span className="font-mono">{v.submitted_license_number}</span> ({v.submitted_authority}) • {v.qualifications}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge tone={v.status === 'approved' ? 'green' : v.status === 'rejected' ? 'red' : 'amber'}>{v.status}</Badge>
                      {v.status === 'pending' && (
                        <>
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={async () => {
                              await api.post(`/admin/doctor-verifications/${v.id}/review`, {
                                decision: 'approved',
                                review_notes: 'Credentials verified by system administrator.',
                              });
                              setFeedback(`Approved ${v.doctor_name}.`);
                              qc.invalidateQueries({ queryKey: ['admin-verifications'] });
                              qc.invalidateQueries({ queryKey: ['admin-overview'] });
                            }}
                          >
                            Approve
                          </Button>
                          <Button
                            size="sm"
                            variant="danger"
                            onClick={async () => {
                              await api.post(`/admin/doctor-verifications/${v.id}/review`, {
                                decision: 'rejected',
                                review_notes: 'License verification rejected.',
                              });
                              qc.invalidateQueries({ queryKey: ['admin-verifications'] });
                            }}
                          >
                            Reject
                          </Button>
                        </>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          }
        />

        <Route
          path="users"
          element={
            <Card>
              <h2 className="mb-3 text-base font-bold text-slate-900">Account Management</h2>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 text-slate-500">
                    <tr>
                      <th className="py-2">Name</th>
                      <th className="py-2">Email</th>
                      <th className="py-2">Role</th>
                      <th className="py-2">Status</th>
                      <th className="py-2">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(usersData?.items || []).map((u: any) => (
                      <tr key={u.id} className="border-b border-slate-100">
                        <td className="py-2 font-semibold">{u.full_name}</td>
                        <td className="py-2">{u.email}</td>
                        <td className="py-2"><Badge tone="blue">{u.role}</Badge></td>
                        <td className="py-2"><Badge tone={u.status === 'active' ? 'green' : 'red'}>{u.status}</Badge></td>
                        <td className="py-2">
                          <Button
                            size="sm"
                            variant={u.status === 'active' ? 'danger' : 'secondary'}
                            onClick={async () => {
                              const nextStatus = u.status === 'active' ? 'suspended' : 'active';
                              await api.patch(`/admin/users/${u.id}/status`, {
                                status: nextStatus,
                                reason: 'Admin security review action',
                              });
                              qc.invalidateQueries({ queryKey: ['admin-users'] });
                            }}
                          >
                            {u.status === 'active' ? 'Suspend' : 'Activate'}
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          }
        />

        <Route
          path="hospitals"
          element={
            <Card>
              <h2 className="mb-3 text-base font-bold text-slate-900">Hospital Registrations</h2>
              <div className="space-y-3">
                {hospitals.map((h) => (
                  <div key={h.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 p-3 text-sm">
                    <div>
                      <p className="font-bold">{h.name}</p>
                      <p className="text-xs text-slate-600">{h.registration_number} • {h.city}, {h.state}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge tone={h.verification_status === 'approved' ? 'green' : 'amber'}>{h.verification_status}</Badge>
                      {h.verification_status === 'pending' && (
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={async () => {
                            await api.post(`/admin/hospitals/${h.id}/verify`, { decision: 'approved' });
                            qc.invalidateQueries({ queryKey: ['admin-hospitals'] });
                          }}
                        >
                          Approve Hospital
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
          path="security"
          element={
            <Card>
              <h2 className="mb-3 text-base font-bold text-slate-900">Security Events & Audit Metadata</h2>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 text-slate-500">
                    <tr>
                      <th className="py-2">Time</th>
                      <th className="py-2">Actor Role</th>
                      <th className="py-2">Event</th>
                      <th className="py-2">Action</th>
                      <th className="py-2">Outcome</th>
                    </tr>
                  </thead>
                  <tbody>
                    {securityEvents.map((ev) => (
                      <tr key={ev.id} className="border-b border-slate-100">
                        <td className="py-2">{new Date(ev.created_at).toLocaleString()}</td>
                        <td className="py-2">{ev.actor_role}</td>
                        <td className="py-2 font-medium">{ev.event_type}</td>
                        <td className="py-2">{ev.action}</td>
                        <td className="py-2"><Badge tone={ev.outcome === 'success' ? 'green' : 'red'}>{ev.outcome}</Badge></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          }
        />
      </Routes>
    </PortalLayout>
  );
};

