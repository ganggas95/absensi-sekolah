import {useEffect, useMemo, useState} from "react";
import {useRouter} from "next/router";
import {useMutation, useQuery, useQueryClient} from "@tanstack/react-query";
import {CheckSquare, LockKeyhole, Save} from "lucide-react";
import Link from "next/link";
import AdminLayout from "../../components/AdminLayout";
import {api} from "../../services/api";
import {errorDetail} from "../../lib/ekskul";
import type {
    ExtracurricularGrades,
    ExtracurricularWorkspaceItem,
    Semester,
} from "../../types";

type GradeDraft = Record<string, {score: string; description: string}>;

export default function EkskulGradesPage() {
    const router = useRouter();
    const queryClient = useQueryClient();
    const [activityId, setActivityId] = useState("");
    const [semester, setSemester] = useState<Semester>("GANJIL");
    const [draft, setDraft] = useState<GradeDraft>({});
    const [message, setMessage] = useState("");
    const [isError, setIsError] = useState(false);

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

    const grades = useQuery<ExtracurricularGrades>({
        queryKey: ["ekskul-grades", activityId, semester],
        queryFn: async () => (await api.get(`/extracurriculars/${activityId}/grades`, {
            params: {semester},
        })).data,
        enabled: Boolean(activityId),
        refetchOnWindowFocus: false,
    });
    useEffect(() => {
        if (!grades.data) return;
        setDraft(Object.fromEntries(grades.data.items.map((row) => [
            row.student_id,
            {score: row.score || "", description: row.description || ""},
        ])));
    }, [grades.data]);

    const save = useMutation({
        mutationFn: async () => {
            const items = (grades.data?.items || []).filter((row) => !row.locked).map((row) => ({
                student_id: row.student_id,
                score: (draft[row.student_id]?.score || "").trim() || null,
                description: (draft[row.student_id]?.description || "").trim() || null,
            }));
            return (await api.put(`/extracurriculars/${activityId}/grades`, {items}, {
                params: {semester},
            })).data as ExtracurricularGrades;
        },
        onSuccess: async (result) => {
            queryClient.setQueryData(["ekskul-grades", activityId, semester], result);
            setMessage("Nilai ekstrakurikuler tersimpan.");
            setIsError(false);
        },
        onError: (error) => {
            setMessage(errorDetail(error, "Nilai gagal disimpan."));
            setIsError(true);
        },
    });

    const unlocked = useMemo(
        () => (grades.data?.items || []).filter((row) => !row.locked).length,
        [grades.data],
    );
    const locked = useMemo(
        () => (grades.data?.items || []).filter((row) => row.locked).length,
        [grades.data],
    );

    function changeActivity(value: string) {
        setActivityId(value);
        setMessage("");
        setDraft({});
    }

    return <AdminLayout access="ekskul" title="Nilai Ekskul"
                        description="Isi nilai dan keterangan untuk siswa yang mengikuti kegiatan Anda.">
        <div className="ekskul-page">
            <section className="panel ekskul-toolbar-panel">
                <div>
                    <p className="eyebrow">BUKU NILAI</p>
                    <h3>Pilih kegiatan dan semester</h3>
                </div>
                <div className="ekskul-toolbar-actions">
                    <label><span>Ekstrakurikuler</span>
                        <select aria-label="Pilih ekstrakurikuler" value={activityId}
                                onChange={(event) => changeActivity(event.target.value)}>
                            {activities.data?.map((item) => <option key={item.id} value={item.id}>
                                {item.name} · {item.academic_year_name}{item.is_active ? "" : " (nonaktif)"}
                            </option>)}
                        </select>
                    </label>
                    <label><span>Semester</span>
                        <select aria-label="Pilih semester" value={semester}
                                onChange={(event) => {
                                    setSemester(event.target.value as Semester);
                                    setMessage("");
                                }}>
                            <option value="GANJIL">Ganjil</option>
                            <option value="GENAP">Genap</option>
                        </select>
                    </label>
                </div>
            </section>

            {activities.isPending && <div className="empty-state"><strong>Memuat kegiatan...</strong></div>}
            {!activities.isPending && !activity && <div className="panel empty-state">
                <strong>Belum ada kegiatan yang ditugaskan</strong>
                <span>Hubungi admin untuk melengkapi profil guru dan menetapkan Anda sebagai pembina.</span>
            </div>}
            {activity && <>
                <section className="panel ekskul-grade-hint">
                    <div><CheckSquare size={17}/> <span>Nilai yang disimpan dapat ditarik admin ke rapor siswa.</span></div>
                    {locked > 0 && <div><LockKeyhole size={17}/> <span>{locked} nilai terkunci karena rapor sudah final.</span></div>}
                </section>
                {message && <p className={isError ? "error" : "success"} role="status">{message}</p>}
                {grades.isError && <p className="error">Nilai gagal dimuat.</p>}
                {grades.isPending && activityId && <div className="empty-state"><strong>Memuat nilai...</strong></div>}
                {grades.data && !grades.data.items.length &&
                    <div className="panel empty-state"><strong>Belum ada peserta</strong>
                        <span>Admin terlebih dahulu menambahkan siswa ke kegiatan ini.</span></div>}
                {grades.data && grades.data.items.length > 0 && <section className="panel">
                    <div className="panel-heading">
                        <div><p className="eyebrow">PESERTA</p><h3>Nilai {semester === "GANJIL" ? "semester ganjil" : "semester genap"}</h3></div>
                        <Link className="button-with-icon neutral-link"
                              href={{pathname: "/ekskul/attendance", query: {activity: activity.id}}}>
                            <CheckSquare size={15}/> Buka absensi
                        </Link>
                    </div>
                    <div className="ekskul-grade-list">
                        {grades.data.items.map((row) => {
                            const value = draft[row.student_id] || {score: "", description: ""};
                            return <article className={`ekskul-grade-row ${row.locked ? "is-locked" : ""}`}
                                             key={row.student_id}>
                                <div className="ekskul-student">
                                    <strong>{row.full_name}</strong>
                                    <span>{row.rombel_name || "Tanpa rombel"}{row.is_active ? "" : " · Nonaktif"}
                                        {row.locked ? " · Rapor final" : ""}</span>
                                </div>
                                <label><span>Nilai</span>
                                    <input aria-label={`Nilai ${row.full_name}`} maxLength={30} placeholder="A/B"
                                           disabled={row.locked} value={value.score}
                                           onChange={(event) => setDraft((current) => ({
                                               ...current,
                                               [row.student_id]: {...value, score: event.target.value},
                                           }))}/>
                                </label>
                                <label className="ekskul-grade-description"><span>Keterangan</span>
                                    <input aria-label={`Keterangan nilai ${row.full_name}`} maxLength={255}
                                           placeholder="Aktif dan berprestasi" disabled={row.locked}
                                           value={value.description}
                                           onChange={(event) => setDraft((current) => ({
                                               ...current,
                                               [row.student_id]: {...value, description: event.target.value},
                                           }))}/>
                                </label>
                            </article>;
                        })}
                    </div>
                    <div className="ekskul-save-row">
                        <button type="button" className="button-with-icon"
                                disabled={save.isPending || unlocked === 0}
                                onClick={() => {
                                    setIsError(false);
                                    setMessage("");
                                    save.mutate();
                                }}>
                            <Save size={16}/> {save.isPending ? "Menyimpan..." : "Simpan nilai"}
                        </button>
                    </div>
                </section>}
            </>}
        </div>
    </AdminLayout>;
}
