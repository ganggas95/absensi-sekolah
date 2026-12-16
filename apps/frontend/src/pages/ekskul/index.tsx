import Link from "next/link";
import {useQuery} from "@tanstack/react-query";
import {CalendarDays, CheckSquare, ClipboardList, UserPlus} from "lucide-react";
import AdminLayout from "../../components/AdminLayout";
import {api} from "../../services/api";
import type {ExtracurricularWorkspaceItem} from "../../types";

export default function EkskulHomePage() {
    const activities = useQuery<ExtracurricularWorkspaceItem[]>({
        queryKey: ["ekskul-mine"],
        queryFn: async () => (await api.get("/extracurriculars/mine")).data,
    });
    const groups = new Map<string, ExtracurricularWorkspaceItem[]>();
    for (const activity of activities.data || []) {
        groups.set(activity.academic_year_name, [...(groups.get(activity.academic_year_name) || []), activity]);
    }

    return <AdminLayout access="ekskul" title="Ekstrakurikuler"
                        description="Pilih kegiatan yang Anda bina untuk mengelola peserta, absensi, dan nilai.">
        <div className="ekskul-page">
            <section className="panel ekskul-hero">
                <div>
                    <p className="eyebrow">RUANG KERJA GURU EKSKUL</p>
                    <h3>Kegiatan yang menjadi tanggung jawab Anda</h3>
                    <p className="muted">Absensi dan nilai hanya dapat diisi untuk kegiatan yang ditugaskan admin.</p>
                </div>
                <Link className="button-with-icon neutral-link" href="/ekskul/schedule">
                    <CalendarDays size={16}/> Lihat jadwal
                </Link>
            </section>
            {activities.isError && <p className="error">Kegiatan gagal dimuat. Silakan coba lagi.</p>}
            {activities.isPending && <div className="empty-state"><strong>Memuat kegiatan...</strong></div>}
            {!activities.isPending && !activities.data?.length &&
                <div className="panel empty-state"><strong>Belum ada kegiatan yang ditugaskan</strong>
                    <span>Hubungi admin untuk ditambahkan sebagai pembina dan melengkapi profil guru.</span></div>}
            {Array.from(groups.entries()).map(([year, items]) => <section className="ekskul-year-section" key={year}>
                <div className="ekskul-section-heading"><p className="eyebrow">TAHUN AJARAN</p><h3>{year}</h3></div>
                <div className="ekskul-card-grid">
                    {items.map((activity) => <article className={`panel ekskul-card ${activity.is_active ? "" : "is-inactive"}`}
                                                      key={activity.id}>
                        <div className="ekskul-card-heading">
                            <h4>{activity.name}</h4>
                            <span className={`ekskul-status ${activity.is_active ? "ekskul-status-active" : ""}`}>
                                {activity.is_active ? "Aktif" : "Nonaktif"}
                            </span>
                        </div>
                        <p className="muted">{activity.active_participant_count} peserta aktif · {activity.schedule_count} jadwal</p>
                        <div className="ekskul-card-actions">
                            <Link className="button-with-icon" href={{pathname: "/ekskul/attendance", query: {activity: activity.id}}}>
                                <CheckSquare size={15}/> Absensi
                            </Link>
                            <Link className="button-with-icon neutral-link" href={{pathname: "/ekskul/grades", query: {activity: activity.id}}}>
                                <ClipboardList size={15}/> Nilai
                            </Link>
                            <Link className="button-with-icon neutral-link" href={{pathname: "/ekskul/participants", query: {activity: activity.id}}}>
                                <UserPlus size={15}/> Peserta
                            </Link>
                        </div>
                    </article>)}
                </div>
            </section>)}
        </div>
    </AdminLayout>;
}
