import {useEffect, useState} from "react";
import {useRouter} from "next/router";
import {useQuery} from "@tanstack/react-query";
import AdminLayout from "../../components/AdminLayout";
import ExtracurricularParticipantsPanel from "../../components/ekskul/ExtracurricularParticipantsPanel";
import {api} from "../../services/api";
import type {ExtracurricularWorkspaceItem} from "../../types";

export default function EkskulParticipantsPage() {
    const router = useRouter();
    const [activityId, setActivityId] = useState("");
    const activities = useQuery<ExtracurricularWorkspaceItem[]>({
        queryKey: ["ekskul-mine"],
        queryFn: async () => (await api.get("/extracurriculars/mine")).data,
    });
    const activity = activities.data?.find((item) => item.id === activityId);

    useEffect(() => {
        if (activityId || !activities.data?.length) return;
        const wanted = typeof router.query.activity === "string" ? router.query.activity : "";
        setActivityId(activities.data.some((item) => item.id === wanted) ? wanted : activities.data[0].id);
    }, [activities.data, activityId, router.query.activity]);

    return <AdminLayout access="ekskul" title="Peserta Ekskul"
                        description="Tambah dan kelola siswa yang mengikuti kegiatan yang Anda bina.">
        <div className="ekskul-page">
            <section className="panel ekskul-toolbar-panel">
                <div>
                    <p className="eyebrow">PESERTA KEGIATAN</p>
                    <h3>Pilih ekstrakurikuler</h3>
                </div>
                <label>
                    <span>Ekstrakurikuler</span>
                    <select aria-label="Pilih ekstrakurikuler" value={activityId}
                            onChange={(event) => setActivityId(event.target.value)}>
                        {activities.data?.map((item) => <option key={item.id} value={item.id}>
                            {item.name} · {item.academic_year_name}{item.is_active ? "" : " (nonaktif)"}
                        </option>)}
                    </select>
                </label>
            </section>
            {activities.isError && <p className="error">Kegiatan gagal dimuat. Silakan coba lagi.</p>}
            {activities.isPending && <div className="empty-state"><strong>Memuat kegiatan...</strong></div>}
            {!activities.isPending && !activities.data?.length &&
                <div className="panel empty-state"><strong>Belum ada kegiatan yang ditugaskan</strong>
                    <span>Hubungi admin untuk ditambahkan sebagai pembina dan melengkapi profil guru.</span></div>}
            {activity && <ExtracurricularParticipantsPanel
                activityId={activity.id}
                activityName={activity.name}
            />}
        </div>
    </AdminLayout>;
}
