import {FormEvent, useEffect, useState} from "react";
import Link from "next/link";
import {useRouter} from "next/router";
import {useMutation, useQuery, useQueryClient} from "@tanstack/react-query";
import {ArrowLeft, Trash2, UserPlus} from "lucide-react";
import AdminLayout from "../../../components/AdminLayout";
import ExtracurricularParticipantsPanel from "../../../components/ekskul/ExtracurricularParticipantsPanel";
import {api} from "../../../services/api";
import {errorDetail} from "../../../lib/ekskul";
import type {
    ExtracurricularAdvisor,
    ExtracurricularWorkspaceItem,
    Teacher,
} from "../../../types";

export default function ExtracurricularSetupPage() {
    const router = useRouter();
    const id = typeof router.query.id === "string" ? router.query.id : "";
    const queryClient = useQueryClient();
    const [message, setMessage] = useState("");
    const [messageError, setMessageError] = useState(false);
    const [teacherId, setTeacherId] = useState("");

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

    useEffect(() => {
        if (!teacherId && teachers.data?.length && !advisors.data?.length) {
            setTeacherId(teachers.data[0].id);
        }
    }, [advisors.data, teacherId, teachers.data]);

    const refresh = async () => {
        await queryClient.invalidateQueries({queryKey: ["ekskul-advisors", id]});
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

    const availableTeachers = (teachers.data || []).filter(
        (teacher) => !(advisors.data || []).some((advisor) => advisor.teacher_id === teacher.id),
    );

    function submitAdvisor(event: FormEvent) {
        event.preventDefault();
        if (teacherId) addAdvisor.mutate();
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
                    <form className="ekskul-inline-form" onSubmit={submitAdvisor}>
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

                <ExtracurricularParticipantsPanel
                    activityId={activity.id}
                    activityName={activity.name}
                    showRombelFilter
                />
            </div>
        </div>
    </AdminLayout>;
}
