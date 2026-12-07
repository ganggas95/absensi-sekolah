import { FormEvent, useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Pencil,
  Plus,
  Save,
  Trash2,
  Upload,
  UserRound,
  X,
} from "lucide-react";
import AdminLayout from "../../components/AdminLayout";
import ModalDialog from "../../components/ModalDialog";
import Toast from "../../components/Toast";
import { api } from "../../services/api";
import { logoUrlFromApi } from "../../lib/schoolLogo";
import type { SchoolHeadmaster, SchoolProfile } from "../../types";

type ProfileForm = {
  name: string;
  short_name: string;
  foundation_name: string;
  accreditation_status: string;
  accreditation_number: string;
  website: string;
  email: string;
  phone: string;
  report_place: string;
  address: string;
  city: string;
  npsn: string;
  vision: string;
  mission: string;
};

type HeadmasterForm = {
  name: string;
  nip: string;
  start_date: string;
  end_date: string;
  close_current: boolean;
};

type ToastState = { title: string; message: string; variant: "success" | "error" };

const emptyProfile: ProfileForm = {
  name: "",
  short_name: "",
  foundation_name: "",
  accreditation_status: "",
  accreditation_number: "",
  website: "",
  email: "",
  phone: "",
  report_place: "",
  address: "",
  city: "",
  npsn: "",
  vision: "",
  mission: "",
};

const emptyHeadmaster: HeadmasterForm = {
  name: "",
  nip: "",
  start_date: "",
  end_date: "",
  close_current: true,
};

function messageFromError(error: unknown, fallback: string) {
  const detail = (error as { response?: { data?: { detail?: unknown } } })?.response
    ?.data?.detail;
  if (typeof detail === "string") return detail;
  return fallback;
}

function todayIso() {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Makassar",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
}

function formatDate(value: string | null | undefined) {
  if (!value) return "-";
  const [year, month, day] = value.split("-");
  return `${day}/${month}/${year}`;
}

export default function SchoolProfilePage() {
  const queryClient = useQueryClient();
  const profileQuery = useQuery<SchoolProfile>({
    queryKey: ["school-profile", "admin"],
    queryFn: async () => (await api.get("/school-profile")).data,
  });
  const [form, setForm] = useState<ProfileForm>(emptyProfile);
  const [headmasterOpen, setHeadmasterOpen] = useState(false);
  const [editingHeadmaster, setEditingHeadmaster] = useState<SchoolHeadmaster | null>(
    null,
  );
  const [headmasterForm, setHeadmasterForm] =
    useState<HeadmasterForm>(emptyHeadmaster);
  const [toast, setToast] = useState<ToastState | null>(null);

  useEffect(() => {
    if (!profileQuery.data) return;
    setForm({
      name: profileQuery.data.name || "",
      short_name: profileQuery.data.short_name || "",
      foundation_name: profileQuery.data.foundation_name || "",
      accreditation_status: profileQuery.data.accreditation_status || "",
      accreditation_number: profileQuery.data.accreditation_number || "",
      website: profileQuery.data.website || "",
      email: profileQuery.data.email || "",
      phone: profileQuery.data.phone || "",
      report_place: profileQuery.data.report_place || "",
      address: profileQuery.data.address || "",
      city: profileQuery.data.city || "",
      npsn: profileQuery.data.npsn || "",
      vision: profileQuery.data.vision || "",
      mission: profileQuery.data.mission || "",
    });
  }, [profileQuery.data]);

  function refreshProfile() {
    queryClient.invalidateQueries({ queryKey: ["school-profile"] });
  }

  const saveProfile = useMutation({
    mutationFn: async (payload: ProfileForm) =>
      (await api.put("/school-profile", payload)).data,
    onSuccess: () => {
      refreshProfile();
      setToast({ title: "Profil disimpan", message: "Identitas sekolah diperbarui.", variant: "success" });
    },
    onError: (error) =>
      setToast({
        title: "Gagal menyimpan",
        message: messageFromError(error, "Profil sekolah gagal disimpan."),
        variant: "error",
      }),
  });

  const uploadLogo = useMutation({
    mutationFn: async (file: File) => {
      const data = new FormData();
      data.append("logo", file);
      return (await api.post("/school-profile/logo", data, {
        headers: { "Content-Type": "multipart/form-data" },
      })).data;
    },
    onSuccess: () => {
      refreshProfile();
      setToast({ title: "Logo diperbarui", message: "Logo sekolah berhasil diunggah.", variant: "success" });
    },
    onError: (error) =>
      setToast({
        title: "Logo gagal diunggah",
        message: messageFromError(error, "Gunakan PNG/JPEG/WebP maksimal 2 MB."),
        variant: "error",
      }),
  });

  const removeLogo = useMutation({
    mutationFn: async () => api.delete("/school-profile/logo"),
    onSuccess: () => {
      refreshProfile();
      setToast({ title: "Logo dihapus", message: "Logo bawaan akan digunakan.", variant: "success" });
    },
    onError: (error) =>
      setToast({
        title: "Gagal menghapus logo",
        message: messageFromError(error, "Logo gagal dihapus."),
        variant: "error",
      }),
  });

  const saveHeadmaster = useMutation({
    mutationFn: async ({ id, payload }: { id?: string; payload: Record<string, unknown> }) => {
      if (id) return (await api.put(`/school-profile/headmasters/${id}`, payload)).data;
      return (await api.post("/school-profile/headmasters", payload)).data;
    },
    onSuccess: () => {
      refreshProfile();
      setHeadmasterOpen(false);
      setEditingHeadmaster(null);
      setHeadmasterForm(emptyHeadmaster);
      setToast({ title: "Riwayat disimpan", message: "Data kepala sekolah diperbarui.", variant: "success" });
    },
    onError: (error) =>
      setToast({
        title: "Gagal menyimpan",
        message: messageFromError(error, "Data kepala sekolah gagal disimpan."),
        variant: "error",
      }),
  });

  const deleteHeadmaster = useMutation({
    mutationFn: async (id: string) => api.delete(`/school-profile/headmasters/${id}`),
    onSuccess: () => {
      refreshProfile();
      setToast({ title: "Riwayat dihapus", message: "Data kepala sekolah dihapus.", variant: "success" });
    },
    onError: (error) =>
      setToast({
        title: "Gagal menghapus",
        message: messageFromError(error, "Data kepala sekolah gagal dihapus."),
        variant: "error",
      }),
  });

  function submitProfile(event: FormEvent) {
    event.preventDefault();
    saveProfile.mutate(form);
  }

  function openCreateHeadmaster() {
    setEditingHeadmaster(null);
    setHeadmasterForm({ ...emptyHeadmaster, start_date: todayIso() });
    setHeadmasterOpen(true);
  }

  function openEditHeadmaster(item: SchoolHeadmaster) {
    setEditingHeadmaster(item);
    setHeadmasterForm({
      name: item.name,
      nip: item.nip || "",
      start_date: item.start_date,
      end_date: item.end_date || "",
      close_current: false,
    });
    setHeadmasterOpen(true);
  }

  function submitHeadmaster(event: FormEvent) {
    event.preventDefault();
    const payload: Record<string, unknown> = {
      name: headmasterForm.name,
      nip: headmasterForm.nip || null,
      start_date: headmasterForm.start_date,
      end_date: headmasterForm.end_date || null,
    };
    if (!editingHeadmaster) payload.close_current = headmasterForm.close_current;
    saveHeadmaster.mutate({ id: editingHeadmaster?.id, payload });
  }

  const profile = profileQuery.data;
  const logoUrl = logoUrlFromApi(profile?.logo_url);
  const busy = saveProfile.isPending || uploadLogo.isPending || removeLogo.isPending;

  return (
    <AdminLayout
      adminOnly
      title="Konfigurasi Sekolah"
      description="Kelola identitas sekolah, logo, visi/misi, dan riwayat kepala sekolah."
    >
      {toast && (
        <Toast
          title={toast.title}
          message={toast.message}
          variant={toast.variant}
          onClose={() => setToast(null)}
        />
      )}
      {profileQuery.isError && (
        <p className="error" role="alert">Konfigurasi sekolah gagal dimuat.</p>
      )}
      {profileQuery.isPending && <p className="muted">Memuat konfigurasi sekolah...</p>}

      {profile && (
        <div className="school-profile-page">
          <section className="panel">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">IDENTITAS SEKOLAH</p>
                <h3>Profil utama</h3>
              </div>
            </div>
            <form className="resource-form-grid" onSubmit={submitProfile}>
              <label>
                <span>Nama sekolah</span>
                <input
                  aria-label="Nama sekolah"
                  value={form.name}
                  onChange={(event) => setForm({ ...form, name: event.target.value })}
                  required
                />
              </label>
              <label>
                <span>Nama pendek</span>
                <input
                  aria-label="Nama pendek"
                  value={form.short_name}
                  onChange={(event) => setForm({ ...form, short_name: event.target.value })}
                  placeholder="SMPI"
                />
              </label>
              <label>
                <span>Nama yayasan</span>
                <input
                  aria-label="Nama yayasan"
                  value={form.foundation_name}
                  onChange={(event) => setForm({ ...form, foundation_name: event.target.value })}
                  placeholder="Yayasan ..."
                />
              </label>
              <label>
                <span>Status akreditasi</span>
                <input
                  aria-label="Status akreditasi"
                  value={form.accreditation_status}
                  onChange={(event) => setForm({ ...form, accreditation_status: event.target.value })}
                  placeholder="-"
                />
              </label>
              <label>
                <span>Nomor akreditasi</span>
                <input
                  aria-label="Nomor akreditasi"
                  value={form.accreditation_number}
                  onChange={(event) => setForm({ ...form, accreditation_number: event.target.value })}
                  placeholder="-"
                />
              </label>
              <label>
                <span>Website</span>
                <input
                  aria-label="Website"
                  value={form.website}
                  onChange={(event) => setForm({ ...form, website: event.target.value })}
                  placeholder="-"
                />
              </label>
              <label>
                <span>E-mail</span>
                <input
                  aria-label="E-mail sekolah"
                  type="email"
                  value={form.email}
                  onChange={(event) => setForm({ ...form, email: event.target.value })}
                  placeholder="-"
                />
              </label>
              <label>
                <span>Telepon</span>
                <input
                  aria-label="Telepon sekolah"
                  value={form.phone}
                  onChange={(event) => setForm({ ...form, phone: event.target.value })}
                  placeholder="-"
                />
              </label>
              <label>
                <span>NPSN</span>
                <input
                  aria-label="NPSN"
                  inputMode="numeric"
                  value={form.npsn}
                  onChange={(event) => setForm({ ...form, npsn: event.target.value })}
                  placeholder="8 digit"
                />
              </label>
              <label>
                <span>Kota</span>
                <input
                  aria-label="Kota"
                  value={form.city}
                  onChange={(event) => setForm({ ...form, city: event.target.value })}
                  placeholder="Makassar"
                />
              </label>
              <label className="resource-form-wide">
                <span>Alamat</span>
                <textarea
                  aria-label="Alamat"
                  value={form.address}
                  onChange={(event) => setForm({ ...form, address: event.target.value })}
                  rows={3}
                />
              </label>
              <label className="resource-form-wide">
                <span>Visi</span>
                <textarea
                  aria-label="Visi"
                  value={form.vision}
                  onChange={(event) => setForm({ ...form, vision: event.target.value })}
                  rows={3}
                />
              </label>
              <label className="resource-form-wide">
                <span>Misi</span>
                <textarea
                  aria-label="Misi"
                  value={form.mission}
                  onChange={(event) => setForm({ ...form, mission: event.target.value })}
                  rows={5}
                />
              </label>
              <div className="toolbar resource-form-wide">
                <button type="submit" className="button-with-icon" disabled={busy}>
                  <Save size={16} aria-hidden="true" />
                  {saveProfile.isPending ? "Menyimpan..." : "Simpan Profil"}
                </button>
              </div>
            </form>
          </section>

          <section className="panel">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">TEMPAT RAPOR</p>
                <h3>Tempat penerbitan rapor</h3>
                <p className="muted">
                  Berlaku untuk seluruh rapor siswa. Tanggal rapor diisi otomatis saat finalisasi.
                </p>
              </div>
            </div>
            <form className="resource-form-grid" onSubmit={submitProfile}>
              <label className="resource-form-wide">
                <span>Tempat rapor</span>
                <input
                  aria-label="Tempat rapor"
                  value={form.report_place}
                  onChange={(event) => setForm({ ...form, report_place: event.target.value })}
                  placeholder="Contoh: Gitak Demung"
                />
              </label>
              <div className="toolbar resource-form-wide">
                <button type="submit" className="button-with-icon" disabled={busy}>
                  <Save size={16} aria-hidden="true" />
                  {saveProfile.isPending ? "Menyimpan..." : "Simpan Tempat Rapor"}
                </button>
              </div>
            </form>
          </section>

          <section className="panel">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">LOGO</p>
                <h3>Logo sekolah</h3>
              </div>
            </div>
            <div className="school-logo-row">
              <img className="school-logo-preview" src={logoUrl} alt={`Logo ${profile.name}`} />
              <div className="school-logo-actions">
                <label className="button-with-icon school-file-button">
                  <Upload size={16} aria-hidden="true" />
                  Unggah logo
                  <input
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    aria-label="Unggah logo sekolah"
                    onChange={(event) => {
                      const file = event.target.files?.[0];
                      if (file) uploadLogo.mutate(file);
                      event.target.value = "";
                    }}
                  />
                </label>
                {profile.logo_url && (
                  <button
                    type="button"
                    className="button-with-icon"
                    disabled={busy}
                    onClick={() => removeLogo.mutate()}
                  >
                    <Trash2 size={16} aria-hidden="true" />
                    Hapus logo
                  </button>
                )}
                <p className="muted school-logo-note">
                  PNG/JPEG/WebP, maksimal 2 MB. Logo dipakai di sidebar, login, kartu, dan PDF rapor.
                </p>
              </div>
            </div>
          </section>

          <section className="panel">
            <div className="panel-heading school-panel-heading">
              <div>
                <p className="eyebrow">KEPALA SEKOLAH</p>
                <h3>Riwayat kepala sekolah</h3>
              </div>
              <button type="button" className="button-with-icon" onClick={openCreateHeadmaster}>
                <Plus size={16} aria-hidden="true" />
                Tambah
              </button>
            </div>
            {profile.current_headmaster ? (
              <div className="school-current-headmaster">
                <UserRound size={20} aria-hidden="true" />
                <div>
                  <strong>{profile.current_headmaster.name}</strong>
                  <span>
                    NIP {profile.current_headmaster.nip || "-"} · mulai {formatDate(profile.current_headmaster.start_date)}
                  </span>
                </div>
              </div>
            ) : (
              <p className="muted">Belum ada kepala sekolah aktif.</p>
            )}
            <div className="school-history-table-wrap">
              <table className="reports-table">
                <thead>
                  <tr>
                    <th>Nama</th>
                    <th>NIP</th>
                    <th>Mulai</th>
                    <th>Selesai</th>
                    <th>Aksi</th>
                  </tr>
                </thead>
                <tbody>
                  {profile.headmasters.map((item) => (
                    <tr key={item.id}>
                      <td data-label="Nama">{item.name}</td>
                      <td data-label="NIP">{item.nip || "-"}</td>
                      <td data-label="Mulai">{formatDate(item.start_date)}</td>
                      <td data-label="Selesai">
                        {item.end_date ? formatDate(item.end_date) : "Aktif"}
                      </td>
                      <td data-label="Aksi" className="action-cell">
                        <button type="button" className="button-with-icon" onClick={() => openEditHeadmaster(item)}>
                          <Pencil size={14} aria-hidden="true" />Edit
                        </button>
                        <button
                          type="button"
                          className="button-with-icon"
                          onClick={() => {
                            if (window.confirm(`Hapus riwayat ${item.name}?`)) {
                              deleteHeadmaster.mutate(item.id);
                            }
                          }}
                        >
                          <Trash2 size={14} aria-hidden="true" />Hapus
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {!profile.headmasters.length && (
                <p className="muted">Belum ada riwayat kepala sekolah.</p>
              )}
            </div>
          </section>

          <section className="panel school-preview-panel">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">PRATINJAU PUBLIK</p>
                <h3>Profil yang tampil di login</h3>
              </div>
            </div>
            <div className="school-public-preview">
              <img src={logoUrl} alt={`Logo ${profile.name}`} />
              <div>
                <strong>{profile.name}</strong>
                <span>{profile.address || "Alamat belum diisi"}{profile.city ? `, ${profile.city}` : ""}</span>
                <span>NPSN: {profile.npsn || "-"}</span>
                <p><strong>Visi:</strong> {profile.vision || "-"}</p>
                <p><strong>Misi:</strong> {profile.mission || "-"}</p>
              </div>
            </div>
          </section>
        </div>
      )}

      <ModalDialog
        open={headmasterOpen}
        title={editingHeadmaster ? "Edit Kepala Sekolah" : "Tambah Kepala Sekolah"}
        onClose={() => setHeadmasterOpen(false)}
      >
        <form className="resource-form-grid" onSubmit={submitHeadmaster}>
          <label>
            <span>Nama</span>
            <input
              aria-label="Nama kepala sekolah"
              value={headmasterForm.name}
              onChange={(event) => setHeadmasterForm({ ...headmasterForm, name: event.target.value })}
              required
            />
          </label>
          <label>
            <span>NIP (opsional)</span>
            <input
              aria-label="NIP kepala sekolah"
              value={headmasterForm.nip}
              onChange={(event) => setHeadmasterForm({ ...headmasterForm, nip: event.target.value })}
            />
          </label>
          <label>
            <span>Tanggal mulai</span>
            <input
              aria-label="Tanggal mulai kepala sekolah"
              type="date"
              value={headmasterForm.start_date}
              onChange={(event) => setHeadmasterForm({ ...headmasterForm, start_date: event.target.value })}
              required
            />
          </label>
          <label>
            <span>Tanggal selesai (opsional)</span>
            <input
              aria-label="Tanggal selesai kepala sekolah"
              type="date"
              value={headmasterForm.end_date}
              onChange={(event) => setHeadmasterForm({ ...headmasterForm, end_date: event.target.value })}
            />
          </label>
          {!editingHeadmaster && (
            <label className="check-label resource-form-wide">
              <input
                type="checkbox"
                checked={headmasterForm.close_current}
                onChange={(event) => setHeadmasterForm({ ...headmasterForm, close_current: event.target.checked })}
              />
              Tutup otomatis periode kepala sekolah sebelumnya
            </label>
          )}
          <div className="modal-actions resource-form-wide">
            <button type="button" className="button-with-icon" onClick={() => setHeadmasterOpen(false)}>
              <X size={16} aria-hidden="true" />Batal
            </button>
            <button type="submit" className="button-with-icon" disabled={saveHeadmaster.isPending}>
              <Save size={16} aria-hidden="true" />
              {saveHeadmaster.isPending ? "Menyimpan..." : "Simpan"}
            </button>
          </div>
        </form>
      </ModalDialog>
    </AdminLayout>
  );
}
