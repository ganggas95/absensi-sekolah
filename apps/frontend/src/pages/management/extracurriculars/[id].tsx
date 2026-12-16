import {FormEvent, useEffect, useMemo, useState} from "react";
import Link from "next/link";
import {useRouter} from "next/router";
import {useMutation, useQuery, useQueryClient} from "@tanstack/react-query";
import {ArrowLeft, Plus, Search, Trash2, UserPlus, Users} from "lucide-react";
import AdminLayout from "../../../components/AdminLayout";
import ModalDialog from "../../../components/ModalDialog";
import {api} from "../../../services/api";
import {errorDetail} from "../../../lib/ekskul";
import type {
    ExtracurricularAdvisor,
    ExtracurricularParticipant,
    ExtracurricularWorkspaceItem,
    Rombel,
    Student,
    Teacher,
} from "../../../types";

export default function ExtracurricularSetupPage() {
    const router = useRouter();
    const id = typeof router.query.id === "string" ? router.query.id : "";
    const queryClient = useQueryClient();
    const [message, setMessage] = useState("");
    const [messageError, setMessageError] = useState(false);
    const [teacherId, setTeacherId] = useState("");
    const [participantSearch, setParticipantSearch] = useState("");
    const [addOpen, setAddOpen] = useState(false);
    const [studentSearch, setStudentSearch] = useState("");
    const [studentRombel, setStudentRombel] = useState("");
    const [selectedStudents, setSelectedStudents] = useState<string[]>([]);
    const [modalError, setModalError] = useState("");

    const activities = useQuery<ExtracurricularWorkspaceItem[]>({
        queryKey: ["ekskul-mine"],
        queryFn: async () => (await api.get("/extracurriculars/mine")).data,
        enabled: Boolean(id),
    });
    const activity = activities.data?.find((item) => item.id === id);

    const advisors = useQuery<ExtracurricularAdvisor[]>({
        queryKey: ["ekskul-advisors", id],
        queryFn: async () => (await api.get(`/extracurriculars/${id}/advisors`)).data,
        enabled: Boolean(id),
    });
    const teachers = useQuery<Teacher[]>({
        queryKey: ["ekskul-teacher-options"],
        queryFn: async () => (await api.get("/management/teachers", {params: {is_active: true}})).data,
        enabled: Boolean(id),
    });
    const participants = useQuery<ExtracurricularParticipant[]>({
        queryKey: ["ekskul-participants", id, participantSearch],
        queryFn: async () => (await api.get(`/extracurriculars/${id}/participants`, {
            params: {q: participantSearch.trim() || undefined},
        })).data,
        enabled: Boolean(id),
    });
    const rombels = useQuery<Rombel[]>({
        queryKey: ["ekskul-rombels"],
        queryFn: async () => (await api.get("/management/rombels")).data,
        enabled: addOpen,
    });
    const candidates = useQuery<Student[]>({
        queryKey: ["ekskul-student-candidates", studentSearch, studentRombel],
        queryFn: async () => (await api.get("/management/students", {
            params: {
                is_active: true,
                q: studentSearch.trim() || undefined,
                rombel_id: studentRombel || undefined,
            },
        })).data,
        enabled: addOpen,
    });

    useEffect(() => {
        if (!teacherId && teachers.data?.length && !advisors.data?.length) {
            setTeacherId(teachers.data[0].id);
        }
    }, [advisors.data, teacherId, teachers.data]);

    const refresh = async () => {
        await queryClient.invalidateQueries({queryKey: ["ekskul-advisors", id]});
        await queryClient.invalidateQueries({queryKey: ["ekskul-participants", id]});
        await queryClient.invalidateQueries({queryKey: ["ekskul-mine"]});
    };

    const addAdvisor = useMutation({
        mutationFn: async () =>
            (await api.post(`/extracurriculars/${id}/advisors`, {teacher_id: teacherId})).data,
        onSuccess: async () => {
            setMessage("Pembina berhasil ditambahkan.");
            setMessageError(false);
            setTeacherId("");
            await refresh();
        },
        onError: (error) => {
            setMessage(errorDetail(error, "Pembina gagal ditambahkan."));
            setMessageError(true);
        },
    });
    const removeAdvisor = useMutation({
        mutationFn: async (teacher: string) =>
            api.delete(`/extracurriculars/${id}/advisors/${teacher}`),
        onSuccess: async () => {
            setMessage("Pembina berhasil dilepas.");
            setMessageError(false);
            await refresh();
        },
        onError: (error) => {
            setMessage(errorDetail(error, "Pembina gagal dilepas."));
            setMessageError(true);
        },
    });
    const addParticipants = useMutation({
        mutationFn: async () =>
            (await api.post(`/extracurriculars/${id}/participants`, {student_ids: selectedStudents})).data,
        onSuccess: async () => {
            setAddOpen(false);
            setSelectedStudents([]);
            setModalError("");
            setMessage("Peserta berhasil ditambahkan.");
            setMessageError(false);
            await refresh();
        },
        onError: (error) => setModalError(errorDetail(error, "Peserta gagal ditambahkan.")),
    });
    const removeParticipant = useMutation({
        mutationFn: async (studentId: string) =>
            api.delete(`/extracurriculars/${id}/participants/${studentId}`),
        onSuccess: async () => {
            setMessage("Peserta dinonaktifkan. Riwayat absensi dan nilainya tetap tersimpan.");
            setMessageError(false);
            await refresh();
        },
        onError: (error) => {
            setMessage(errorDetail(error, "Peserta gagal dinonaktifkan."));
            setMessageError(true);
        },
    });
    const reactivateParticipant = useMutation({
        mutationFn: async (studentId: string) =>
            (await api.post(`/extracurriculars/${id}/participants`, {student_ids: [studentId]})).data,
        onSuccess: async () => {
            setMessage("Peserta diaktifkan kembali.");
            setMessageError(false);
            await refresh();
        },
        onError: (error) => {
            setMessage(errorDetail(error, "Peserta gagal diaktifkan kembali."));
            setMessageError(true);
        },
    });

    const participantIds = useMemo(
        () => new Set((participants.data || []).map((item) => item.student_id)),
        [participants.data],
    );
    const availableTeachers = (teachers.data || []).filter(
        (teacher) => !(advisors.data || []).some((advisor) => advisor.teacher_id === teacher.id),
    );
    const availableStudents = (candidates.data || []).filter(
        (student) => !participantIds.has(student.id),
    );

    function openAddStudents() {
        setStudentSearch("");
        setStudentRombel("");
        setSelectedStudents([]);
        setModalError("");
        setMessage("");
        setMessageError(false);
        setAddOpen(true);
    }

    function submitAddStudents(event: FormEvent) {
        event.preventDefault();
        if (selectedStudents.length) addParticipants.mutate();
    }

    if (activities.isPending) {
        return <AdminLayout adminOnly title="Kelola Ekstrakurikuler">
            <div className="empty-state"><strong>Memuat kegiatan...</strong></div>
        </AdminLayout>;
    }
    if (!activity) {
        return <AdminLayout adminOnly title="Kelola Ekstrakurikuler">
            <div className="panel empty-state">
                <strong>Kegiatan tidak ditemukan.</strong>
                <span>Kembali ke daftar ekstrakurikuler untuk memilih kegiatan lain.</span>
                <Link className="button-with-icon" href="/management/extracurriculars">Kembali</Link>
            </div>
        </AdminLayout>;
    }

    return <AdminLayout adminOnly title="Kelola Ekstrakurikuler"
                        description="Tetapkan guru pembina dan siswa peserta untuk kegiatan ini.">
        <div className="ekskul-page">
            <Link className="text-link ekskul-back" href="/management/extracurriculars">
                <ArrowLeft size={15}/> Kembali ke daftar
            </Link>
            <section className="panel ekskul-hero">
                <div>
                    <p className="eyebrow">TAHUN AJARAN {activity.academic_year_name}</p>
                    <h3>{activity.name}</h3>
                    <p className="muted">
                        {activity.participant_count} peserta terdaftar · {activity.active_participant_count} aktif ·{" "}
                        {activity.schedule_count} jadwal aktif
                    </p>
                </div>
                <span className={`ekskul-status ${activity.is_active ? "ekskul-status-active" : ""}`}>
                    {activity.is_active ? "Kegiatan aktif" : "Kegiatan nonaktif"}
                </span>
            </section>
            {message && <p className={messageError ? "error" : "success"} role="status">{message}</p>}

            <div className="ekskul-detail-grid">
                <section className="panel">
                    <div className="panel-heading">
                        <div><p className="eyebrow">PEMBINA</p><h3>Guru Ekskul</h3></div>
                    </div>
                    <p className="muted">Akun Guru maupun Guru Ekskul dapat ditugaskan sebagai pembina.</p>
                    <form className="ekskul-inline-form" onSubmit={(event) => {
                        event.preventDefault();
                        if (teacherId) addAdvisor.mutate();
                    }}>
                        <label>
                            <span>Pilih guru</span>
                            <select aria-label="Pilih guru pembina" value={teacherId}
                                    onChange={(event) => setTeacherId(event.target.value)}>
                                <option value="">Pilih guru</option>
                                {availableTeachers.map((teacher) => <option key={teacher.id} value={teacher.id}>
                                    {teacher.full_name} ({teacher.username})
                                </option>)}
                            </select>
                        </label>
                        <button className="button-with-icon" type="submit" disabled={!teacherId || addAdvisor.isPending}>
                            <UserPlus size={16}/> Tambah pembina
                        </button>
                    </form>
                    {advisors.data?.length ? <div className="ekskul-list">
                        {advisors.data.map((advisor) => <article className="ekskul-list-item" key={advisor.teacher_id}>
                            <div>
                                <strong>{advisor.full_name}</strong>
                                <span>@{advisor.username}{advisor.nip ? ` · NIP ${advisor.nip}` : ""}</span>
                            </div>
                            <button type="button" className="button-with-icon danger-button"
                                    aria-label={`Lepas pembina ${advisor.full_name}`}
                                    disabled={removeAdvisor.isPending}
                                    onClick={() => {
                                        if (window.confirm(`Lepas ${advisor.full_name} sebagai pembina?`))
                                            removeAdvisor.mutate(advisor.teacher_id);
                                    }}>
                                <Trash2 size={15}/> Lepas
                            </button>
                        </article>)}
                    </div> : <div className="empty-state compact"><strong>Belum ada pembina</strong>
                        <span>Tambahkan minimal satu guru agar absensi dan nilai dapat diisi.</span></div>}
                </section>

                <section className="panel">
                    <div className="panel-heading">
                        <div><p className="eyebrow">PESERTA</p><h3>Siswa yang mengikuti</h3></div>
                        <button type="button" className="button-with-icon" onClick={openAddStudents}>
                            <Plus size={16}/> Tambah peserta
                        </button>
                    </div>
                    <label className="management-search ekskul-search">
                        <Search size={16} aria-hidden="true"/>
                        <input type="search" aria-label="Cari peserta" placeholder="Cari nama, NIS, atau NISN..."
                               value={participantSearch}
                               onChange={(event) => setParticipantSearch(event.target.value)}/>
                    </label>
                    {participants.isError ? <p className="error">Peserta gagal dimuat.</p> : null}
                    {participants.data?.length ? <div className="ekskul-list">
                        {participants.data.map((participant) => <article
                            className={`ekskul-list-item ${participant.is_active ? "" : "is-inactive"}`}
                            key={participant.student_id}>
                            <div>
                                <strong>{participant.full_name}</strong>
                                <span>
                                    {participant.rombel_name || "Tanpa rombel"}
                                    {participant.nisn ? ` · NISN ${participant.nisn}` : ""}
                                    {!participant.is_active ? " · Nonaktif" : ""}
                                </span>
                            </div>
                            {participant.is_active ? <button type="button" className="button-with-icon danger-button"
                                                            aria-label={`Nonaktifkan peserta ${participant.full_name}`}
                                                            disabled={removeParticipant.isPending}
                                                            onClick={() => {
                                                                if (window.confirm(`Nonaktifkan ${participant.full_name} dari kegiatan ini?`))
                                                                    removeParticipant.mutate(participant.student_id);
                                                            }}>
                                <Trash2 size={15}/> Nonaktifkan
                            </button> : <button type="button" className="button-with-icon"
                                                disabled={reactivateParticipant.isPending}
                                                onClick={() => reactivateParticipant.mutate(participant.student_id)}>
                                <Users size={15}/> Aktifkan
                            </button>}
                        </article>)}
                    </div> : <div className="empty-state compact"><strong>Belum ada peserta</strong>
                        <span>Tambahkan siswa yang mengikuti kegiatan ini.</span></div>}
                </section>
            </div>
        </div>

        <ModalDialog open={addOpen} title={`Tambah peserta ${activity.name}`} onClose={() => {
            if (!addParticipants.isPending) setAddOpen(false);
        }} wide>
            <form className="ekskul-modal-form" onSubmit={submitAddStudents}>
                <div className="two-columns grid">
                    <label><span>Cari siswa</span>
                        <input autoFocus type="search" placeholder="Nama, NIS, atau NISN" value={studentSearch}
                               onChange={(event) => setStudentSearch(event.target.value)}/>
                    </label>
                    <label><span>Rombel</span>
                        <select value={studentRombel} onChange={(event) => setStudentRombel(event.target.value)}>
                            <option value="">Semua rombel</option>
                            {rombels.data?.map((rombel) => <option key={rombel.id} value={rombel.id}>{rombel.name}</option>)}
                        </select>
                    </label>
                </div>
                <div className="ekskul-candidates">
                    {candidates.isPending && <p className="muted">Memuat siswa...</p>}
                    {candidates.data && availableStudents.length === 0 && <p className="muted">Tidak ada siswa aktif yang dapat ditambahkan.</p>}
                    {availableStudents.map((student) => <label className="ekskul-candidate" key={student.id}>
                        <input type="checkbox" checked={selectedStudents.includes(student.id)}
                               onChange={(event) => setSelectedStudents((current) =>
                                   event.target.checked
                                       ? [...current, student.id]
                                       : current.filter((item) => item !== student.id))}/>
                        <span><strong>{student.full_name}</strong>
                            <small>{student.rombel_id ? rombels.data?.find((rombel) => rombel.id === student.rombel_id)?.name || "Siswa" : "Tanpa rombel"}
                                {student.nisn ? ` · NISN ${student.nisn}` : ""}</small></span>
                    </label>)}
                </div>
                {modalError && <p className="error" role="alert">{modalError}</p>}
                <div className="modal-actions">
                    <button type="button" onClick={() => setAddOpen(false)} disabled={addParticipants.isPending}>Batal</button>
                    <button type="submit" disabled={!selectedStudents.length || addParticipants.isPending}>
                        {addParticipants.isPending ? "Menyimpan..." : `Tambahkan ${selectedStudents.length ? `(${selectedStudents.length})` : ""}`}
                    </button>
                </div>
            </form>
        </ModalDialog>
    </AdminLayout>;
}
