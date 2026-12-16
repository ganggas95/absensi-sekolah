import {FormEvent, useEffect, useMemo, useState} from "react";
import {useRouter} from "next/router";
import {useMutation, useQuery, useQueryClient} from "@tanstack/react-query";
import {CalendarDays, CheckSquare, Plus, Save, SlidersHorizontal, Trash2} from "lucide-react";
import AdminLayout from "../../components/AdminLayout";
import ModalDialog from "../../components/ModalDialog";
import {api} from "../../services/api";
import {
    ATTENDANCE_OPTIONS,
    clock,
    dayName,
    displayDate,
    errorDetail,
    localDateValue,
} from "../../lib/ekskul";
import type {
    AttendanceStatus,
    ExtracurricularMeeting,
    ExtracurricularMeetingSummary,
    ExtracurricularSchedule,
    ExtracurricularWorkspaceItem,
} from "../../types";

type Draft = {
    status: AttendanceStatus | "";
    note: string;
};

type DraftMap = Record<string, Draft>;

function weekdayOf(value: string) {
    const [year, month, day] = value.split("-").map(Number);
    if (!year || !month || !day) return 0;
    return (new Date(year, month - 1, day).getDay() + 6) % 7;
}

export default function EkskulAttendancePage() {
    const router = useRouter();
    const queryClient = useQueryClient();
    const [activityId, setActivityId] = useState("");
    const [meetingDate, setMeetingDate] = useState(localDateValue());
    const [slotId, setSlotId] = useState("");
    const [startTime, setStartTime] = useState("15:00");
    const [endTime, setEndTime] = useState("16:00");
    const [meetingId, setMeetingId] = useState("");
    const [draft, setDraft] = useState<DraftMap>({});
    const [message, setMessage] = useState("");
    const [messageError, setMessageError] = useState(false);
    const [filterOpen, setFilterOpen] = useState(false);
    const [draftFrom, setDraftFrom] = useState("");
    const [draftTo, setDraftTo] = useState("");
    const [appliedFrom, setAppliedFrom] = useState("");
    const [appliedTo, setAppliedTo] = useState("");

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

    const schedules = useQuery<ExtracurricularSchedule[]>({
        queryKey: ["ekskul-schedules", activityId],
        queryFn: async () => (await api.get("/extracurriculars/schedules", {
            params: {extracurricular_id: activityId},
        })).data,
        enabled: Boolean(activityId),
    });
    const daySlots = useMemo(() => (schedules.data || []).filter((schedule) =>
        schedule.is_active && schedule.day_of_week === weekdayOf(meetingDate)), [meetingDate, schedules.data]);
    const slotKey = daySlots.map((slot) => slot.id).join(",");
    useEffect(() => {
        if (!daySlots.some((slot) => slot.id === slotId)) {
            setSlotId(daySlots[0]?.id || "");
        }
        // Hanya pilihan yang tersedia untuk tanggal terpilih yang menjadi acuan.
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [slotKey]);

    const meetings = useQuery<ExtracurricularMeetingSummary[]>({
        queryKey: ["ekskul-meetings", activityId, appliedFrom, appliedTo],
        queryFn: async () => (await api.get("/extracurriculars/" + activityId + "/meetings", {
            params: {
                date_from: appliedFrom || undefined,
                date_to: appliedTo || undefined,
            },
        })).data,
        enabled: Boolean(activityId),
    });
    const meetingDetail = useQuery<ExtracurricularMeeting>({
        queryKey: ["ekskul-meeting", meetingId],
        queryFn: async () => (await api.get(`/extracurriculars/meetings/${meetingId}`)).data,
        enabled: Boolean(meetingId),
        refetchOnWindowFocus: false,
    });
    useEffect(() => {
        if (!meetingDetail.data) return;
        setDraft(Object.fromEntries(meetingDetail.data.attendance.map((row) => [
            row.student_id,
            {status: row.status || "", note: row.note || ""},
        ])));
    }, [meetingDetail.data]);

    const createMeeting = useMutation({
        mutationFn: async () => {
            const payload: Record<string, unknown> = {meeting_date: meetingDate};
            if (slotId) payload.schedule_id = slotId;
            else {
                payload.start_time = startTime;
                payload.end_time = endTime;
            }
            return (await api.post(`/extracurriculars/${activityId}/meetings`, payload)).data as ExtracurricularMeeting;
        },
        onSuccess: async (meeting) => {
            setMessage("Pertemuan dibuka. Pilih status kehadiran setiap peserta lalu simpan.");
            setMessageError(false);
            setMeetingId(meeting.id);
            queryClient.setQueryData(["ekskul-meeting", meeting.id], meeting);
            await queryClient.invalidateQueries({queryKey: ["ekskul-meetings", activityId]});
        },
        onError: (error) => {
            setMessage(errorDetail(error, "Pertemuan gagal dibuka."));
            setMessageError(true);
        },
    });
    const saveAttendance = useMutation({
        mutationFn: async () => {
            const entries = Object.entries(draft).map(([studentId, value]) => ({
                student_id: studentId,
                status: value.status || null,
                note: value.note.trim() || null,
            }));
            return (await api.put(`/extracurriculars/meetings/${meetingId}/attendance`, {entries})).data as ExtracurricularMeeting;
        },
        onSuccess: async (meeting) => {
            setMessage("Absensi tersimpan.");
            setMessageError(false);
            queryClient.setQueryData(["ekskul-meeting", meetingId], meeting);
            await queryClient.invalidateQueries({queryKey: ["ekskul-meetings", activityId]});
        },
        onError: (error) => {
            setMessage(errorDetail(error, "Absensi gagal disimpan."));
            setMessageError(true);
        },
    });
    const deleteMeeting = useMutation({
        mutationFn: async () => api.delete(`/extracurriculars/meetings/${meetingId}`),
        onSuccess: async () => {
            setMeetingId("");
            setMessage("Pertemuan kosong dihapus.");
            setMessageError(false);
            await queryClient.invalidateQueries({queryKey: ["ekskul-meetings", activityId]});
        },
        onError: (error) => {
            setMessage(errorDetail(error, "Pertemuan gagal dihapus."));
            setMessageError(true);
        },
    });

    function changeActivity(value: string) {
        setActivityId(value);
        setMeetingId("");
        setDraft({});
        setMessage("");
        setMessageError(false);
        setSlotId("");
    }

    function submitMeeting(event: FormEvent) {
        event.preventDefault();
        setMessage("");
        setMessageError(false);
        if (meetingDate > localDateValue()) {
            setMessage("Absensi tidak dapat dibuat untuk tanggal yang akan datang.");
            setMessageError(true);
            return;
        }
        if (!slotId && startTime >= endTime) {
            setMessage("Waktu selesai harus setelah waktu mulai.");
            setMessageError(true);
            return;
        }
        createMeeting.mutate();
    }

    function markAllPresent() {
        setDraft((current) => Object.fromEntries(
            Object.entries(current).map(([studentId, value]) => [studentId, {...value, status: "HADIR" as const}]),
        ));
    }

    const detail = meetingDetail.data;
    const activeCount = activity?.active_participant_count || 0;

    return <AdminLayout access="ekskul" title="Absensi Ekskul"
                        description="Buka pertemuan dan catat kehadiran siswa yang mengikuti kegiatan.">
        <div className="ekskul-page">
            <section className="panel ekskul-toolbar-panel">
                <div>
                    <p className="eyebrow">KEGIATAN</p>
                    <h3>Pilih kegiatan dan tanggal pertemuan</h3>
                </div>
                <label>
                    <span>Ekstrakurikuler</span>
                    <select aria-label="Pilih ekstrakurikuler" value={activityId}
                            onChange={(event) => changeActivity(event.target.value)}>
                        {activities.data?.map((item) => <option key={item.id} value={item.id}>
                            {item.name} · {item.academic_year_name}{item.is_active ? "" : " (nonaktif)"}
                        </option>)}
                    </select>
                </label>
            </section>

            {activities.isPending && <div className="empty-state"><strong>Memuat kegiatan...</strong></div>}
            {!activities.isPending && !activity && <div className="panel empty-state">
                <strong>Belum ada kegiatan yang ditugaskan</strong>
                <span>Hubungi admin untuk melengkapi profil guru dan menetapkan Anda sebagai pembina.</span>
            </div>}
            {activity && <>
                {message && <p className={messageError ? "error" : "success"} role="status">{message}</p>}
                <section className="panel">
                    <div className="panel-heading">
                        <div><p className="eyebrow">PERTEMUAN BARU</p><h3>{activity.name}</h3></div>
                        <span className="muted">{activeCount} peserta aktif</span>
                    </div>
                    {!activity.is_active && <p className="error">Kegiatan ini nonaktif. Pertemuan lama tetap dapat dikoreksi, tetapi pertemuan baru tidak dapat dibuat.</p>}
                    <form className="ekskul-meeting-form" onSubmit={submitMeeting}>
                        <label><span>Tanggal</span>
                            <input type="date" required max={localDateValue()} value={meetingDate}
                                   onChange={(event) => setMeetingDate(event.target.value)}/>
                        </label>
                        <label><span>Jadwal</span>
                            <select aria-label="Jadwal pertemuan" value={slotId}
                                    onChange={(event) => setSlotId(event.target.value)}>
                                <option value="">Pertemuan tambahan (di luar jadwal)</option>
                                {daySlots.map((slot) => <option key={slot.id} value={slot.id}>
                                    {dayName(slot.day_of_week)} {clock(slot.start_time)}–{clock(slot.end_time)}
                                    {slot.location ? ` · ${slot.location}` : ""}
                                </option>)}
                            </select>
                        </label>
                        {!slotId && <>
                            <label><span>Mulai</span>
                                <input type="time" required value={startTime}
                                       onChange={(event) => setStartTime(event.target.value)}/>
                            </label>
                            <label><span>Selesai</span>
                                <input type="time" required value={endTime}
                                       onChange={(event) => setEndTime(event.target.value)}/>
                            </label>
                        </>}
                        <button type="submit" className="button-with-icon" disabled={createMeeting.isPending || !activity.is_active || activeCount === 0}>
                            <Plus size={16}/> {createMeeting.isPending ? "Membuka..." : "Buka pertemuan"}
                        </button>
                    </form>
                    <p className="muted">Pertemuan tambahan berguna untuk kegiatan pengganti atau perubahan jadwal.</p>
                </section>

                {detail && <section className="panel ekskul-meeting-panel">
                    <div className="panel-heading">
                        <div>
                            <p className="eyebrow">ABSENSI PERTEMUAN</p>
                            <h3>{displayDate(detail.meeting_date)} · {clock(detail.start_time)}–{clock(detail.end_time)}</h3>
                        </div>
                        <span className={`ekskul-status ${detail.recorded_students === detail.total_students ? "ekskul-status-active" : ""}`}>
                            {detail.recorded_students}/{detail.total_students} terisi
                        </span>
                    </div>
                    <div className="ekskul-meeting-actions">
                        <button type="button" className="button-with-icon neutral-link" onClick={markAllPresent}>
                            <CheckSquare size={15}/> Tandai semua hadir
                        </button>
                        {detail.recorded_students === 0 && <button type="button" className="button-with-icon danger-button"
                            disabled={deleteMeeting.isPending}
                            onClick={() => {
                                if (window.confirm("Hapus pertemuan kosong ini?")) deleteMeeting.mutate();
                            }}><Trash2 size={15}/> Hapus pertemuan</button>}
                    </div>
                    {detail.attendance.length === 0 ? <p className="muted">Pertemuan ini tidak memiliki peserta.</p> : <div className="ekskul-attendance-list">
                        {detail.attendance.map((row) => <article className="ekskul-attendance-row" key={row.student_id}>
                            <div className="ekskul-student">
                                <strong>{row.full_name}</strong>
                                <span>{row.rombel_name || "Tanpa rombel"}{row.nisn ? ` · NISN ${row.nisn}` : ""}</span>
                            </div>
                            <label><span className="sr-only">Status kehadiran {row.full_name}</span>
                                <select aria-label={`Status kehadiran ${row.full_name}`}
                                        value={draft[row.student_id]?.status || ""}
                                        onChange={(event) => setDraft((current) => ({
                                            ...current,
                                            [row.student_id]: {
                                                status: event.target.value as Draft["status"],
                                                note: current[row.student_id]?.note || "",
                                            },
                                        }))}>
                                    {ATTENDANCE_OPTIONS.map((option) => <option key={option.label} value={option.value}>
                                        {option.label}
                                    </option>)}
                                </select>
                            </label>
                            <label className="ekskul-note-field"><span>Catatan</span>
                                <input aria-label={`Catatan kehadiran ${row.full_name}`} maxLength={255}
                                       placeholder="Opsional" value={draft[row.student_id]?.note || ""}
                                       onChange={(event) => setDraft((current) => ({
                                           ...current,
                                           [row.student_id]: {
                                               status: current[row.student_id]?.status || "",
                                               note: event.target.value,
                                           },
                                       }))}/>
                            </label>
                        </article>)}
                    </div>}
                    <div className="ekskul-save-row">
                        <button type="button" className="button-with-icon" disabled={saveAttendance.isPending}
                                onClick={() => saveAttendance.mutate()}>
                            <Save size={16}/> {saveAttendance.isPending ? "Menyimpan..." : "Simpan absensi"}
                        </button>
                    </div>
                </section>}

                <section className="panel">
                    <div className="panel-heading">
                        <div><p className="eyebrow">RIWAYAT</p><h3>Pertemuan yang tercatat</h3></div>
                        <button type="button" className="button-with-icon neutral-link" onClick={() => {
                            setDraftFrom(appliedFrom);
                            setDraftTo(appliedTo);
                            setFilterOpen(true);
                        }}><SlidersHorizontal size={15}/> Filter tanggal</button>
                    </div>
                    {appliedFrom || appliedTo ? <p className="muted">
                        Penyaring: {appliedFrom || "awal"} s.d. {appliedTo || "sekarang"}
                    </p> : null}
                    {meetings.data?.length ? <div className="ekskul-history">
                        {meetings.data.map((meeting) => <button type="button" className="ekskul-history-item"
                            key={meeting.id} onClick={() => setMeetingId(meeting.id)}>
                            <CalendarDays size={17}/>
                            <span><strong>{displayDate(meeting.meeting_date)}</strong>
                                <small>{clock(meeting.start_time)}–{clock(meeting.end_time)} ·
                                    {" "}{meeting.recorded_students}/{meeting.total_students} terisi</small></span>
                        </button>)}
                    </div> : <div className="empty-state compact"><strong>Belum ada pertemuan</strong>
                        <span>Buka pertemuan di atas untuk mulai mencatat absensi.</span></div>}
                </section>
            </>}
        </div>

        <ModalDialog open={filterOpen} title="Filter riwayat pertemuan" onClose={() => setFilterOpen(false)}>
            <form className="grid" onSubmit={(event) => {
                event.preventDefault();
                setAppliedFrom(draftFrom);
                setAppliedTo(draftTo);
                setFilterOpen(false);
            }}>
                <div className="two-columns grid">
                    <label><span>Dari tanggal</span>
                        <input type="date" value={draftFrom} onChange={(event) => setDraftFrom(event.target.value)}/>
                    </label>
                    <label><span>Sampai tanggal</span>
                        <input type="date" value={draftTo} onChange={(event) => setDraftTo(event.target.value)}/>
                    </label>
                </div>
                <div className="modal-actions">
                    <button type="button" onClick={() => {
                        setDraftFrom("");
                        setDraftTo("");
                        setAppliedFrom("");
                        setAppliedTo("");
                        setFilterOpen(false);
                    }}>Reset</button>
                    <button type="submit">Terapkan</button>
                </div>
            </form>
        </ModalDialog>
    </AdminLayout>;
}
