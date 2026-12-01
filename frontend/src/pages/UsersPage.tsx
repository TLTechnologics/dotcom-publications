import React, { useState, useEffect } from 'react';
import { User } from '../types';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { Select } from '../components/ui/Select';
import { Badge } from '../components/ui/Badge';
import { Modal } from '../components/ui/Modal';
import { ConfirmDialog } from '../components/ui/ConfirmDialog';
import { api } from '../services/api';
import { useToast } from '../context/ToastContext';
import {
  Users,
  UserPlus,
  Search,
  ShieldCheck,
  Edit2,
  Trash2,
  Lock,
  Mail,
  User as UserIcon,
  CheckCircle2,
  XCircle,
  KeyRound
} from 'lucide-react';

interface UsersPageProps {
  currentUser?: User | null;
  onRefreshCounts?: () => void;
}

export const UsersPage: React.FC<UsersPageProps> = ({ currentUser, onRefreshCounts }) => {
  const toast = useToast();
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');

  // Create / Edit Modal State
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingUser, setEditingUser] = useState<User | null>(null);
  const [formData, setFormData] = useState({
    username: '',
    email: '',
    full_name: '',
    password: '',
    is_active: true,
  });
  const [formLoading, setFormLoading] = useState(false);
  const [formError, setFormError] = useState('');

  // Delete State
  const [userToDelete, setUserToDelete] = useState<User | null>(null);
  const [deleteLoading, setDeleteLoading] = useState(false);

  useEffect(() => {
    loadUsers();
  }, [search]);

  const latest = React.useRef(0);
  const loadUsers = async () => {
    const request = ++latest.current;
    setLoading(true);
    try {
      const data = await api.getUsers(search.trim() || undefined);
      if (request !== latest.current) return;
      setUsers(data);
    } catch (err: any) {
      if (request !== latest.current) return;
      toast.error('Failed to load administrator accounts', err.message);
    } finally {
      if (request === latest.current) setLoading(false);
    }
  };

  const handleOpenCreate = () => {
    setEditingUser(null);
    setFormData({
      username: '',
      email: '',
      full_name: '',
      password: '',
      is_active: true,
    });
    setFormError('');
    setIsModalOpen(true);
  };

  const handleOpenEdit = (user: User) => {
    setEditingUser(user);
    setFormData({
      username: user.username,
      email: user.email,
      full_name: user.full_name,
      password: '', // Blank unless changing
      is_active: user.is_active,
    });
    setFormError('');
    setIsModalOpen(true);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError('');

    if (!formData.username.trim() || !formData.email.trim() || !formData.full_name.trim()) {
      setFormError('Please fill in all required account fields.');
      return;
    }

    if (!editingUser && (!formData.password || formData.password.length < 6)) {
      setFormError('New admin password must be at least 6 characters.');
      return;
    }

    setFormLoading(true);
    try {
      if (editingUser) {
        await api.updateUser(editingUser.id, {
          username: formData.username.trim(),
          email: formData.email.trim(),
          full_name: formData.full_name.trim(),
          is_active: formData.is_active,
          ...(formData.password ? { password: formData.password } : {}),
        });
        toast.success('Account updated', `Administrator ${formData.username} updated.`);
      } else {
        await api.createUser({
          username: formData.username.trim(),
          email: formData.email.trim(),
          full_name: formData.full_name.trim(),
          role: 'admin',
          password: formData.password,
          is_active: formData.is_active,
        });
        toast.success('Account created', `New admin ${formData.username} registered.`);
      }
      setIsModalOpen(false);
      loadUsers();
      onRefreshCounts?.();
    } catch (err: any) {
      setFormError(err.message || 'Operation failed.');
    } finally {
      setFormLoading(false);
    }
  };

  const handleDeleteConfirm = async () => {
    if (!userToDelete) return;
    setDeleteLoading(true);
    try {
      await api.deleteUser(userToDelete.id);
      toast.success('Account deleted', `Administrator '${userToDelete.username}' removed.`);
      setUserToDelete(null);
      loadUsers();
      onRefreshCounts?.();
    } catch (err: any) {
      toast.error('Could not delete account', err.message);
    } finally {
      setDeleteLoading(false);
    }
  };

  const getRoleBadge = () => {
    return (
      <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-[#651C32] text-[#F6E7A8] border border-[#F6E7A8]/40">
        Admin
      </span>
    );
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-serif font-bold text-[#292326] tracking-tight">
            Admin accounts and access
          </h2>
          <p className="text-xs text-[#82777A]">
            Manage staff credentials, assigned operational roles, and system permissions
          </p>
        </div>
        <Button
          variant="primary"
          onClick={handleOpenCreate}
          icon={<UserPlus className="w-4 h-4" />}
        >
          Add admin
        </Button>
      </div>

      {/* Search Bar */}
      <div className="p-4 bg-white rounded-lg border border-[#EAE3DE] shadow-none flex flex-col sm:flex-row items-center gap-3">
        <div className="flex-1 w-full">
          <Input
            placeholder="Search administrators by username, full name, or email..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            icon={<Search className="w-4 h-4" />}
          />
        </div>
      </div>

      {/* Table (Desktop) & Cards (Mobile) */}
      <div className="bg-white rounded-lg border border-[#EAE3DE] shadow-none overflow-hidden">
        {/* Desktop Table View */}
        <div className="hidden md:block overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse min-w-[700px]">
            <thead>
              <tr className="bg-[#FAF8F3] border-b border-[#EAE3DE] text-[#82777A] font-semibold uppercase tracking-wider text-[10px]">
                <th className="py-3.5 px-4">Administrator</th>
                <th className="py-3.5 px-4">Assigned role</th>
                <th className="py-3.5 px-4">Status</th>
                <th className="py-3.5 px-4">Last login</th>
                <th className="py-3.5 px-4">Created</th>
                <th className="py-3.5 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EAE3DE]/60">
              {loading ? (
                <tr>
                  <td colSpan={6} className="py-12 text-center text-[#82777A]">
                    Loading administrator accounts...
                  </td>
                </tr>
              ) : users.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-12 text-center text-[#82777A]">
                    No administrators found matching your query.
                  </td>
                </tr>
              ) : (
                users.map((u) => {
                  const isCurrent = currentUser?.id === u.id;
                  return (
                    <tr key={u.id} className="hover:bg-[#FAF8F3] transition-colors">
                      <td className="py-3.5 px-4">
                        <div className="flex items-center gap-3">
                          <div className="w-8 h-8 rounded-full bg-[#651C32] text-white flex items-center justify-center font-bold text-[10px] shrink-0">
                            {u.full_name
                              .split(' ')
                              .map((n) => n[0])
                              .slice(0, 2)
                              .join('')
                              .toUpperCase()}
                          </div>
                          <div>
                            <div className="flex items-center gap-1.5">
                              <span className="font-semibold text-[#292326] block">
                                {u.full_name}
                              </span>
                              {isCurrent && (
                                <span className="text-[9px] px-1.5 py-0.5 rounded bg-[#FFF6D9] text-[#651C32] font-bold">
                                  You
                                </span>
                              )}
                            </div>
                            <span className="text-[11px] text-[#82777A] block">
                              @{u.username} • {u.email}
                            </span>
                          </div>
                        </div>
                      </td>
                      <td className="py-3.5 px-4">{getRoleBadge()}</td>
                      <td className="py-3.5 px-4">
                        {u.is_active ? (
                          <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#477A58]">
                            <CheckCircle2 className="w-3.5 h-3.5" /> Active
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-rose-600">
                            <XCircle className="w-3.5 h-3.5" /> Suspended
                          </span>
                        )}
                      </td>
                      <td className="py-3.5 px-4 text-[11px] text-[#82777A]">
                        {u.last_login
                          ? new Date(u.last_login).toLocaleDateString([], {
                              day: 'numeric',
                              month: 'short',
                              hour: '2-digit',
                              minute: '2-digit',
                            })
                          : 'Never'}
                      </td>
                      <td className="py-3.5 px-4 text-[11px] text-[#82777A]">
                        {new Date(u.created_at).toLocaleDateString([], {
                          day: 'numeric',
                          month: 'short',
                          year: 'numeric',
                        })}
                      </td>
                      <td className="py-3.5 px-4 text-right">
                        <div className="flex items-center justify-end gap-1.5">
                          <button
                            onClick={() => handleOpenEdit(u)}
                            className="p-1.5 rounded-lg text-[#82777A] hover:text-[#651C32] hover:bg-[#FFF6D9] transition-colors"
                            title="Edit admin"
                          >
                            <Edit2 className="w-4 h-4" />
                          </button>
                          {!isCurrent && (
                            <button
                              onClick={() => setUserToDelete(u)}
                              className="p-1.5 rounded-lg text-[#82777A] hover:text-rose-600 hover:bg-rose-50 transition-colors"
                              title="Delete admin"
                            >
                              <Trash2 className="w-4 h-4" />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {/* Mobile Card List View (<md) */}
        <div className="block md:hidden divide-y divide-[#EAE3DE]">
          {loading ? (
            <div className="p-8 text-center text-xs text-[#82777A]">
              Loading administrator accounts...
            </div>
          ) : users.length === 0 ? (
            <div className="p-8 text-center text-xs text-[#82777A]">
              No administrators found matching your query.
            </div>
          ) : (
            users.map((u) => {
              const isCurrent = currentUser?.id === u.id;
              return (
                <div key={u.id} className="p-4 space-y-3">
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <div className="w-10 h-10 rounded-full bg-[#651C32] text-white flex items-center justify-center font-bold text-xs shrink-0">
                        {u.full_name
                          .split(' ')
                          .map((n) => n[0])
                          .slice(0, 2)
                          .join('')
                          .toUpperCase()}
                      </div>
                      <div>
                        <div className="flex items-center gap-1.5 flex-wrap">
                          <span className="font-semibold text-sm text-[#292326]">
                            {u.full_name}
                          </span>
                          {isCurrent && (
                            <span className="text-[9px] px-1.5 py-0.5 rounded bg-[#FFF6D9] text-[#651C32] font-bold">
                              You
                            </span>
                          )}
                        </div>
                        <span className="text-xs text-[#82777A] block">
                          @{u.username} • {u.email}
                        </span>
                      </div>
                    </div>

                    <div className="flex items-center gap-1">
                      <button
                        onClick={() => handleOpenEdit(u)}
                        className="min-w-[40px] min-h-[40px] flex items-center justify-center rounded-md text-[#82777A] hover:text-[#651C32] hover:bg-[#FFF6D9] transition-colors"
                        title="Edit admin"
                        aria-label="Edit administrator"
                      >
                        <Edit2 className="w-4 h-4" />
                      </button>
                      {!isCurrent && (
                        <button
                          onClick={() => setUserToDelete(u)}
                          className="min-w-[40px] min-h-[40px] flex items-center justify-center rounded-md text-[#82777A] hover:text-rose-600 hover:bg-rose-50 transition-colors"
                          title="Delete admin"
                          aria-label="Delete administrator"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      )}
                    </div>
                  </div>

                  <div className="flex items-center justify-between gap-2 pt-1 text-xs">
                    <div>{getRoleBadge()}</div>
                    <div>
                      {u.is_active ? (
                        <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#477A58]">
                          <CheckCircle2 className="w-3.5 h-3.5" /> Active
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-rose-600">
                          <XCircle className="w-3.5 h-3.5" /> Suspended
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>

      {/* Create / Edit Modal */}
      <Modal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        title={editingUser ? `Edit account: ${editingUser.username}` : 'Add New Administrator'}
        size="md"
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          {formError && (
            <div className="p-3 rounded-md bg-rose-50 border border-rose-200 text-xs text-rose-700 font-medium">
              {formError}
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-[#292326] mb-1">Full name *</label>
            <Input
              required
              placeholder="e.g. Dr. Arthur Pendelton"
              value={formData.full_name}
              onChange={(e) => setFormData({ ...formData, full_name: e.target.value })}
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-[#292326] mb-1">Username *</label>
              <Input
                required
                placeholder="arthur_p"
                value={formData.username}
                onChange={(e) => setFormData({ ...formData, username: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#292326] mb-1">Email address *</label>
              <Input
                type="email"
                required
                placeholder="arthur@dotcompublications.com"
                value={formData.email}
                onChange={(e) => setFormData({ ...formData, email: e.target.value })}
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#292326] mb-1">
              {editingUser ? 'Password (Leave blank to keep current)' : 'Password *'}
            </label>
            <Input
              type="password"
              required={!editingUser}
              placeholder={editingUser ? '••••••••' : 'Minimum 6 characters'}
              value={formData.password}
              onChange={(e) => setFormData({ ...formData, password: e.target.value })}
            />
          </div>

          <div className="pt-2">
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={formData.is_active}
                onChange={(e) => setFormData({ ...formData, is_active: e.target.checked })}
                className="rounded border-[#EAE3DE] text-[#651C32] focus:ring-[#651C32]"
              />
              <span className="text-xs font-semibold text-[#292326]">
                Account is active and authorized to sign in
              </span>
            </label>
          </div>

          <div className="pt-4 border-t border-[#EAE3DE] flex items-center justify-end gap-2.5">
            <Button variant="secondary" onClick={() => setIsModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" disabled={formLoading}>
              {formLoading ? 'Saving...' : editingUser ? 'Update account' : 'Create account'}
            </Button>
          </div>
        </form>
      </Modal>

      {/* Delete Confirmation */}
      <ConfirmDialog
        isOpen={!!userToDelete}
        onClose={() => setUserToDelete(null)}
        title="Delete admin account"
        message={`Are you sure you want to permanently delete administrator '${userToDelete?.username}' (${userToDelete?.full_name})? This action will revoke all access immediately.`}
        confirmText="Delete permanently"
        cancelText="Keep account"
        onConfirm={handleDeleteConfirm}
        loading={deleteLoading}
      />
    </div>
  );
};
