import {useMemo} from "react";
import Link from "next/link";
import {useQuery} from "@tanstack/react-query";
import {CalendarDays} from "lucide-react";
import AdminLayout from "../../components/AdminLayout";
import {api} from "../../services/api";
import {clock, dayName} from "../../lib/ekskul";
import type {ExtracurricularSchedule} from "../../types";

export default function EkskulSchedulePage() {
    const schedules = useQuery<ExtracurricularSchedule[]>({
        queryKey: ["ekskul-schedules", "mine"],
        queryFn: async () => (await api.get("/extracurriculars/schedules")).data,
    });
    const grouped = useMemo(() => {
        const map = new Map<number, ExtracurricularSchedule[]>();
        for (const schedule of schedules.data || []) {
            map.set(schedule.day_of_week, [...(map.get(schedule.day_of_week) || []), schedule]);
        }
        return map;
    }, [schedules.data]);

    return <AdminLayout access="ekskul" title="Jadwal Ekskul"
                        description="Jadwal kegiatan yang Anda bina. Perubahan jadwal dilakukan oleh admin.">
        <div className="ekskul-page">
            <section className="panel ekskul-hero">
                <div>
                    <p className="eyebrow">JADWAL MINGGUAN</p>
                    <h3>Kegiatan yang Anda bina</h3>
                    <p className="muted">Gunakan jadwal ini untuk membuka pertemuan dan mencatat absensi.</p>
                </div>
                <Link className="button-with-icon neutral-link" href="/ekskul/attendance">
                    <CalendarDays size={16}/> Buka absensi
                </Link>
            </section>
            {schedules.isError && <p className="error">Jadwal gagal dimuat.</p>}
            {schedules.isPending && <div className="empty-state"><strong>Memuat jadwal...</strong></div>}
            {!schedules.isPending && !schedules.data?.length &&
                <div className="panel empty-state"><strong>Belum ada jadwal</strong>
                    <span>Admin belum menambahkan jadwal mingguan untuk kegiatan Anda.</span></div>}
            {schedules.data?.length ? <section className="ekskul-week-grid">
                {Array.from({length: 7}, (_, day) => day).map((day) => <div className="ekskul-day-column" key={day}>
                    <h3>{dayName(day)}</h3>
                    {!grouped.get(day)?.length && <p className="ekskul-day-empty">Tidak ada kegiatan</p>}
                    {grouped.get(day)?.map((schedule) => <article className={`ekskul-slot ${schedule.is_active ? "" : "is-inactive"}`}
                                                                   key={schedule.id}>
                        <span className="ekskul-slot-time">{clock(schedule.start_time)}–{clock(schedule.end_time)}</span>
                        <strong>{schedule.extracurricular_name}</strong>
                        <small>{schedule.academic_year_name}</small>
                        {schedule.location && <small>{schedule.location}</small>}
                        {!schedule.is_active && <small>Nonaktif</small>}
                    </article>)}
                </div>)}
            </section> : null}
        </div>
    </AdminLayout>;
}
