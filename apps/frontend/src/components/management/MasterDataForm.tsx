import type {FormEvent} from "react";
import {Save, X} from "lucide-react";
import ModalDialog from "../ModalDialog";
import StudentPhotoPicker from "../StudentPhotoPicker";
import type {AcademicYear, Rombel, Subject, User} from "../../types";

export type MasterDataResource = "academic-years" | "users" | "teachers" | "subjects" | "extracurriculars" | "rombels" | "students";
export type MasterDataRow = {id: string; [key: string]: any};
export type MasterDataOptions = {
    years?: AcademicYear[];
    users?: User[];
    subjects?: Subject[];
    rombels?: Rombel[];
};

type Props = {
    resource: MasterDataResource;
    title: string;
    open: boolean;
    editing: MasterDataRow | null;
    form: Record<string, any>;
    photoFile: File | null;
    options: MasterDataOptions;
    saving: boolean;
    onClose: () => void;
    onSubmit: (event: FormEvent) => void;
    onChange: (key: string, value: any) => void;
    onPhotoChange: (file: File | null) => void;
};

export default function MasterDataForm({
    resource, title, open, editing, form, photoFile, options, saving, onClose, onSubmit, onChange, onPhotoChange
}: Props) {
    const value = (key: string) => String(form[key] ?? "");
    return <ModalDialog open={open} title={`${editing ? "Edit" : "Tambah"} ${title}`} onClose={onClose}>
        <form className="flex flex-col gap-y-2" onSubmit={onSubmit}>
            {resource === "academic-years" && <>
                <input autoFocus placeholder="Contoh: 2025/2026" value={value("year_name")}
                       onChange={(event) => onChange("year_name", event.target.value)} required/>
                <label className="check-label">
                    <input type="checkbox" checked={Boolean(form.is_active)}
                           onChange={(event) => onChange("is_active", event.target.checked)}/> Tahun aktif
                </label>
            </>}
            {resource === "users" && <>
                <input autoFocus placeholder="Username" value={value("username")}
                       onChange={(event) => onChange("username", event.target.value)} required/>
                <input placeholder="Nama lengkap" value={value("full_name")}
                       onChange={(event) => onChange("full_name", event.target.value)} required/>
                <input type="password" placeholder={editing ? "Password baru (opsional)" : "Password"}
                       value={value("password")} onChange={(event) => onChange("password", event.target.value)}
                       required={!editing} minLength={6}/>
                <select aria-label="Role akun" value={value("role") || "GURU"} onChange={(event) => onChange("role", event.target.value)}>
                    <option value="GURU">Guru</option>
                    <option value="GURU_EKSKUL">Guru Ekskul</option>
                    <option value="ADMIN">Admin</option>
                </select>
            </>}
            {resource === "teachers" && <>
                <select autoFocus value={value("user_id")} onChange={(event) => onChange("user_id", event.target.value)} required>
                    <option value="">Pilih akun Guru</option>
                    {options.users?.filter((user) => (user.role === "GURU" || user.role === "GURU_EKSKUL") && user.is_active).map((user) =>
                        <option key={user.id} value={user.id}>{user.full_name} ({user.username})</option>)}
                </select>
                <input placeholder="NIP (opsional)" value={value("nip")}
                       onChange={(event) => onChange("nip", event.target.value)}/>
                <input placeholder="Nomor telepon" value={value("phone")}
                       onChange={(event) => onChange("phone", event.target.value)}/>
                <select multiple className="multi-select"
                        value={Array.isArray(form.subject_ids) ? form.subject_ids : []}
                        onChange={(event) => onChange("subject_ids", Array.from(event.target.selectedOptions).map((option) => option.value))}>
                    <option disabled value="">Pilih Mata Pelajaran</option>
                    {options.subjects?.map((subject) =>
                        <option key={subject.id} value={subject.id}>{subject.code} — {subject.name}</option>)}
                </select>
            </>}
            {resource === "subjects" && <>
                <input autoFocus placeholder="Kode, contoh: MTK" value={value("code")}
                       onChange={(event) => onChange("code", event.target.value)} required/>
                <input placeholder="Nama Mata Pelajaran" value={value("name")}
                       onChange={(event) => onChange("name", event.target.value)} required/>
                <select aria-label="Kategori mapel" value={value("category") || "WAJIB"}
                        onChange={(event) => onChange("category", event.target.value)}>
                    <option value="WAJIB">Wajib</option>
                    <option value="PILIHAN">Pilihan</option>
                    <option value="MULOK">Mulok</option>
                </select>
                <input aria-label="Urutan mapel" type="number" min={0} placeholder="Urutan e-Rapor (1 = teratas)"
                       value={value("sort_order")}
                       onChange={(event) => onChange("sort_order", event.target.value)}/>
                <small className="muted">1 = paling atas; mapel baru tanpa urutan tampil di akhir.</small>
                <input aria-label="KKM default" type="number" min={0} max={100} step="0.01"
                       placeholder="KKM default (opsional)" value={value("default_kkm")}
                       onChange={(event) => onChange("default_kkm", event.target.value)}/>
                <input aria-label="Panjang interval default" type="number" min={0.01} max={100} step="0.01"
                       inputMode="decimal" placeholder="Panjang interval default (opsional)"
                       value={value("default_interval_length")}
                       onChange={(event) => onChange("default_interval_length", event.target.value)}/>
            </>}
            {resource === "extracurriculars" && <>
                <input autoFocus placeholder="Nama ekstrakurikuler" value={value("name")}
                       onChange={(event) => onChange("name", event.target.value)} required/>
                <select aria-label="Tahun ajaran ekstrakurikuler" value={value("academic_year_id")}
                        onChange={(event) => onChange("academic_year_id", event.target.value)} required>
                    <option value="">Pilih Tahun Ajaran</option>
                    {options.years?.map((year) => <option key={year.id} value={year.id}>{year.year_name}</option>)}
                </select>
                <input aria-label="Urutan ekstrakurikuler" type="number" min={0} placeholder="Urutan tampil"
                       value={value("sort_order")}
                       onChange={(event) => onChange("sort_order", event.target.value)}/>
                <label className="check-label">
                    <input type="checkbox" checked={Boolean(form.is_active)}
                           onChange={(event) => onChange("is_active", event.target.checked)}/> Aktif
                </label>
            </>}
            {resource === "rombels" && <>
                <input autoFocus placeholder="Nama rombel" value={value("name")}
                       onChange={(event) => onChange("name", event.target.value)} required/>
                <input aria-label="Tingkat kelas" placeholder="Tingkat kelas, contoh: VII (Tujuh)"
                       value={value("class_level")}
                       onChange={(event) => onChange("class_level", event.target.value)}/>
                <select value={value("academic_year_id")}
                        onChange={(event) => onChange("academic_year_id", event.target.value)}>
                    <option value="">Pilih Tahun Ajaran</option>
                    {options.years?.map((year) => <option key={year.id} value={year.id}>{year.year_name}</option>)}
                </select>
                <select value={value("homeroom_teacher_id")}
                        onChange={(event) => onChange("homeroom_teacher_id", event.target.value)}>
                    <option value="">Pilih Wali Kelas</option>
                    {options.users?.filter((user) => user.role === "GURU" && user.is_active).map((user) =>
                        <option key={user.id} value={user.id}>{user.full_name}</option>)}
                </select>
            </>}
            {resource === "students" && <>
                <StudentPhotoPicker photoUrl={form.photo_url} file={photoFile}
                    alt={`Pratinjau foto ${value("full_name") || "siswa"}`}
                    fallback={<span className="student-photo-upload-placeholder">Belum ada foto</span>}
                    onFileChange={onPhotoChange}/>
                <input autoFocus placeholder="NIS (opsional)" value={value("nis")}
                       onChange={(event) => onChange("nis", event.target.value)}/>
                <input placeholder="NISN (opsional)" value={value("nisn")}
                       onChange={(event) => onChange("nisn", event.target.value)}/>
                <input placeholder="Nama lengkap" value={value("full_name")}
                       onChange={(event) => onChange("full_name", event.target.value)} required/>
                <input placeholder="Nama orang tua/wali (opsional)" value={value("parent_name")}
                       onChange={(event) => onChange("parent_name", event.target.value)}/>
                <select value={value("gender")} onChange={(event) => onChange("gender", event.target.value)}>
                    <option value="">Jenis Kelamin</option><option value="L">Laki-laki</option><option value="P">Perempuan</option>
                </select>
                <select value={value("rombel_id")} onChange={(event) => onChange("rombel_id", event.target.value)}>
                    <option value="">Pilih Rombel</option>
                    {options.rombels?.map((rombel) => <option key={rombel.id} value={rombel.id}>{rombel.name}</option>)}
                </select>
                <input placeholder="Telepon orang tua" value={value("parent_phone")}
                       onChange={(event) => onChange("parent_phone", event.target.value)}/>
            </>}
            <div className="modal-actions flex flex-wrap items-center justify-end !gap-2">
                <button className="button-with-icon min-h-11" type="button" onClick={onClose}>
                    <X size={16} aria-hidden="true"/>Batal
                </button>
                <button className="button-with-icon min-h-11" disabled={saving}>
                    <Save size={16} aria-hidden="true"/>{saving ? "Menyimpan..." : "Simpan"}
                </button>
            </div>
        </form>
    </ModalDialog>;
}
