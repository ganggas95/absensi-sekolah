import {FormEvent, useEffect, useMemo, useState} from "react";
import {useMutation, useQuery, useQueryClient} from "@tanstack/react-query";
import {CalendarDays, Pencil, Plus, Trash2} from "lucide-react";
import AdminLayout from "../../components/AdminLayout";
import ModalDialog from "../../components/ModalDialog";
import {api} from "../../services/api";
import {clock, dayName, EKSKUL_DAYS, errorDetail} from "../../lib/ekskul";
import type {AcademicYear, ExtracurricularSchedule} from "../../types";

type ActivityOption = {
    id: string;
    name: string;
    academic_year_id: string;
    is_active: boolean;
};

type ScheduleForm = {
    extracurricular_id: string;
    day_of_week: string;
    start_time: string;
    end_time: string;
    location: string;
    is_active: boolean;
};

const emptyForm: ScheduleForm = {
    extracurricular_id: "",
    day_of_week: "0",
    start_time: "15:00",
    end_time: "16:00",
    location: "",
    is_active: true,
};

export default function ExtracurricularSchedulesPage() {
    const queryClient = useQueryClient();
    const [yearId, setYearId] = useState("");
    const [modalOpen, setModalOpen] = useState(false);
    const [editing, setEditing] = useState<ExtracurricularSchedule | null>(null);
    const [form, setForm] = useState<ScheduleForm>(emptyForm);
    const [error, setError] = useState("");

    const years = useQuery<AcademicYear[]>({
        queryKey: ["ekskul-schedule-years"],
        queryFn: async () => (await api.get("/management/academic-years")).data,
    });
    useEffect(() => {
        if (yearId || !years.data?.length) return;
        setYearId(years.data.find((year) => year.is_active)?.id || years.data[0].id);
    }, [yearId, years.data]);

    const activities = useQuery<ActivityOption[]>({
        queryKey: ["ekskul-schedule-activities", yearId],
        queryFn: async () => (await api.get("/management/extracurriculars", {
            params: {academic_year_id: yearId},
        })).data,
        enabled: Boolean(yearId),
    });
    const schedules = useQuery<ExtracurricularSchedule[]>({
        queryKey: ["ekskul-schedules", yearId],
        queryFn: async () => (await api.get("/extracurriculars/schedules", {
            params: {academic_year_id: yearId},
        })).data,
        enabled: Boolean(yearId),
    });

    const grouped = useMemo(() => {
        const map = new Map<number, ExtracurricularSchedule[]>();
        for (const schedule of schedules.data || []) {
            map.set(schedule.day_of_week, [...(map.get(schedule.day_of_week) || []), schedule]);
        }
        Array.from(map.values()).forEach((items) => {
            items.sort((left, right) => left.start_time.localeCompare(right.start_time)
                || left.extracurricular_name.localeCompare(right.extracurricular_name));
        });
        return map;
    }, [schedules.data]);

    const save = useMutation({
        mutationFn: async () => {
            const payload = {
                extracurricular_id: form.extracurricular_id,
                day_of_week: Number(form.day_of_week),
                start_time: form.start_time,
                end_time: form.end_time,
                location: form.location.trim() || null,
                is_active: form.is_active,
            };
            if (editing) {
                const {extracurricular_id, ...update} = payload;
                return (await api.put(`/extracurriculars/schedules/${editing.id}`, update)).data;
            }
            return (await api.post("/extracurriculars/schedules", payload)).data;
        },
        onSuccess: async () => {
            await queryClient.invalidateQueries({queryKey: ["ekskul-schedules", yearId]});
            setModalOpen(false);
            setEditing(null);
        },
        onError: (mutationError) =>
            setError(errorDetail(mutationError, "Jadwal gagal disimpan. Periksa kembali isian.")),
    });
    const remove = useMutation({
        mutationFn: async (scheduleId: string) =>
            api.delete(`/extracurriculars/schedules/${scheduleId}`),
        onSuccess: async () => {
            await queryClient.invalidateQueries({queryKey: ["ekskul-schedules", yearId]});
        },
        onError: (mutationError) => setError(errorDetail(mutationError, "Jadwal gagal dihapus.")),
    });

    function openCreate() {
        setEditing(null);
        setForm({
            ...emptyForm,
            extracurricular_id: activities.data?.find((activity) => activity.is_active)?.id
                || activities.data?.[0]?.id || "",
        });
        setError("");
        setModalOpen(true);
    }

    function openEdit(schedule: ExtracurricularSchedule) {
        setEditing(schedule);
        setForm({
            extracurricular_id: schedule.extracurricular_id,
            day_of_week: String(schedule.day_of_week),
            start_time: clock(schedule.start_time),
            end_time: clock(schedule.end_time),
            location: schedule.location || "",
            is_active: schedule.is_active,
        });
        setError("");
        setModalOpen(true);
    }

    function submit(event: FormEvent) {
        event.preventDefault();
        if (!form.extracurricular_id || form.start_time >= form.end_time) {
            setError("Pilih kegiatan dan pastikan jam selesai setelah jam mulai.");
            return;
        }
        setError("");
        save.mutate();
    }

    return <AdminLayout adminOnly title="Jadwal Ekskul"
                        description="Atur jadwal mingguan ekstrakurikuler seperti grid jadwal mapel.">
        <div className="ekskul-page">
            <section className="panel ekskul-toolbar-panel">
                <div>
                    <p className="eyebrow">JADWAL MINGGUAN</p>
                    <h3>Slot ekstrakurikuler</h3>
                </div>
                <div className="ekskul-toolbar-actions">
                    <label>
                        <span>Tahun ajaran</span>
                        <select aria-label="Tahun ajaran jadwal" value={yearId}
                                onChange={(event) => setYearId(event.target.value)}>
                            {years.data?.map((year) => <option key={year.id} value={year.id}>{year.year_name}</option>)}
                        </select>
                    </label>
                    <button type="button" className="button-with-icon" onClick={openCreate}
                            disabled={!activities.data?.length}>
                        <Plus size={16}/> Tambah slot
                    </button>
                </div>
            </section>

            {schedules.isError && <p className="error">Jadwal gagal dimuat. Silakan coba lagi.</p>}
            {!schedules.isPending && !schedules.data?.length &&
                <div className="panel empty-state"><CalendarDays size={26}/><strong>Belum ada jadwal</strong>
                    <span>Tambahkan slot mingguan untuk kegiatan pada tahun ajaran ini.</span></div>}
            {schedules.data?.length ? <section className="ekskul-week-grid" aria-label="Grid jadwal mingguan ekstrakurikuler">
                {EKSKUL_DAYS.map((label, day) => <div className="ekskul-day-column" key={label}>
                    <h3>{label}</h3>
                    {!grouped.get(day)?.length && <p className="ekskul-day-empty">Tidak ada jadwal</p>}
                    {grouped.get(day)?.map((schedule) => <article className={`ekskul-slot ${schedule.is_active ? "" : "is-inactive"}`}
                                                                  key={schedule.id}>
                        <span className="ekskul-slot-time">{clock(schedule.start_time)}–{clock(schedule.end_time)}</span>
                        <strong>{schedule.extracurricular_name}</strong>
                        {schedule.location && <small>{schedule.location}</small>}
                        {!schedule.is_active && <small>Nonaktif</small>}
                        <div className="ekskul-slot-actions">
                            <button type="button" className="button-with-icon" aria-label={`Edit jadwal ${schedule.extracurricular_name} ${label}`}
                                    onClick={() => openEdit(schedule)}><Pencil size={14}/> Edit</button>
                            <button type="button" className="button-with-icon danger-button"
                                    aria-label={`Hapus jadwal ${schedule.extracurricular_name} ${label}`}
                                    disabled={remove.isPending}
                                    onClick={() => {
                                        if (window.confirm("Hapus slot jadwal ini? Riwayat pertemuan tetap tersimpan."))
                                            remove.mutate(schedule.id);
                                    }}><Trash2 size={14}/> Hapus</button>
                        </div>
                    </article>)}
                </div>)}
            </section> : null}
            {error && !modalOpen && <p className="error" role="alert">{error}</p>}
        </div>

        <ModalDialog open={modalOpen} title={editing ? "Edit slot jadwal" : "Tambah slot jadwal"} onClose={() => {
            if (!save.isPending) setModalOpen(false);
        }}>
            <form className="grid" onSubmit={submit}>
                <label><span>Ekstrakurikuler</span>
                    <select autoFocus required disabled={Boolean(editing)} value={form.extracurricular_id}
                            onChange={(event) => setForm({...form, extracurricular_id: event.target.value})}>
                        <option value="">Pilih kegiatan</option>
                        {activities.data?.map((activity) => <option key={activity.id} value={activity.id}>
                            {activity.name}{activity.is_active ? "" : " (nonaktif)"}
                        </option>)}
                    </select>
                </label>
                <div className="two-columns grid">
                    <label><span>Hari</span>
                        <select value={form.day_of_week}
                                onChange={(event) => setForm({...form, day_of_week: event.target.value})}>
                            {EKSKUL_DAYS.map((day, index) => <option key={day} value={index}>{day}</option>)}
                        </select>
                    </label>
                    <label><span>Lokasi (opsional)</span>
                        <input placeholder="Contoh: Lapangan" value={form.location}
                               onChange={(event) => setForm({...form, location: event.target.value})}/>
                    </label>
                    <label><span>Mulai</span>
                        <input type="time" required value={form.start_time}
                               onChange={(event) => setForm({...form, start_time: event.target.value})}/>
                    </label>
                    <label><span>Selesai</span>
                        <input type="time" required value={form.end_time}
                               onChange={(event) => setForm({...form, end_time: event.target.value})}/>
                    </label>
                </div>
                <label className="check-label"><input type="checkbox" checked={form.is_active}
                                                       onChange={(event) => setForm({...form, is_active: event.target.checked})}/> Jadwal aktif</label>
                <p className="muted">Jadwal tidak boleh bertabrakan dengan jadwal mengajar pembina atau jadwal ekskul lain yang ia bina.</p>
                {error && <p className="error" role="alert">{error}</p>}
                <div className="modal-actions">
                    <button type="button" onClick={() => setModalOpen(false)} disabled={save.isPending}>Batal</button>
                    <button type="submit" disabled={save.isPending}>{save.isPending ? "Menyimpan..." : "Simpan jadwal"}</button>
                </div>
            </form>
        </ModalDialog>
    </AdminLayout>;
}
