import {FormEvent, useEffect, useState} from "react";
import {Plus, Search, Trash2, Users} from "lucide-react";
import {useMutation, useQuery, useQueryClient} from "@tanstack/react-query";
import ModalDialog from "../ModalDialog";
import {api} from "../../services/api";
import {errorDetail} from "../../lib/ekskul";
import type {
    ExtracurricularParticipant,
    ExtracurricularStudentCandidate,
    Rombel,
} from "../../types";

type Props = {
    activityId: string;
    activityName: string;
    showRombelFilter?: boolean;
};

export default function ExtracurricularParticipantsPanel({
    activityId,
    activityName,
    showRombelFilter = false,
}: Props) {
    const queryClient = useQueryClient();
    const [participantSearch, setParticipantSearch] = useState("");
    const [addOpen, setAddOpen] = useState(false);
    const [studentSearch, setStudentSearch] = useState("");
    const [studentRombel, setStudentRombel] = useState("");
    const [selectedStudents, setSelectedStudents] = useState<string[]>([]);
    const [message, setMessage] = useState("");
    const [messageError, setMessageError] = useState(false);
    const [modalError, setModalError] = useState("");

    useEffect(() => {
        setParticipantSearch("");
        setMessage("");
        setMessageError(false);
        setAddOpen(false);
        setSelectedStudents([]);
        setModalError("");
    }, [activityId]);

    const participants = useQuery<ExtracurricularParticipant[]>({
        queryKey: ["ekskul-participants", activityId, participantSearch],
        queryFn: async () => (await api.get(`/extracurriculars/${activityId}/participants`, {
            params: {q: participantSearch.trim() || undefined},
        })).data,
    });
    const rombels = useQuery<Rombel[]>({
        queryKey: ["ekskul-rombels"],
        queryFn: async () => (await api.get("/management/rombels")).data,
        enabled: addOpen && showRombelFilter,
    });
    const candidates = useQuery<ExtracurricularStudentCandidate[]>({
        queryKey: ["ekskul-student-candidates", activityId, studentSearch, studentRombel],
        queryFn: async () => (await api.get(`/extracurriculars/${activityId}/student-candidates`, {
            params: {
                q: studentSearch.trim() || undefined,
                rombel_id: studentRombel || undefined,
                limit: 100,
            },
        })).data,
        enabled: addOpen,
    });

    const refresh = async () => {
        await queryClient.invalidateQueries({queryKey: ["ekskul-participants", activityId]});
        await queryClient.invalidateQueries({queryKey: ["ekskul-student-candidates", activityId]});
        await queryClient.invalidateQueries({queryKey: ["ekskul-mine"]});
    };
    const addParticipants = useMutation({
        mutationFn: async () =>
            (await api.post(`/extracurriculars/${activityId}/participants`, {student_ids: selectedStudents})).data,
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
            api.delete(`/extracurriculars/${activityId}/participants/${studentId}`),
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
            (await api.post(`/extracurriculars/${activityId}/participants`, {student_ids: [studentId]})).data,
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

    return <>
        <section className="panel">
            <div className="panel-heading">
                <div><p className="eyebrow">PESERTA</p><h3>Siswa yang mengikuti</h3></div>
                <button type="button" className="button-with-icon" onClick={openAddStudents}>
                    <Plus size={16}/> Tambah peserta
                </button>
            </div>
            <p className="muted ekskul-participant-hint">
                Peserta baru berlaku untuk pertemuan yang dibuka setelah ditambahkan. Riwayat absensi dan nilai yang sudah ada tidak berubah.
            </p>
            {message && <p className={messageError ? "error" : "success"} role="status">{message}</p>}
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

        <ModalDialog open={addOpen} title={`Tambah peserta ${activityName}`} onClose={() => {
            if (!addParticipants.isPending) setAddOpen(false);
        }} wide>
            <form className="ekskul-modal-form" onSubmit={submitAddStudents}>
                <div className={showRombelFilter ? "two-columns grid" : "grid"}>
                    <label><span>Cari siswa</span>
                        <input autoFocus type="search" placeholder="Nama, NIS, atau NISN" value={studentSearch}
                               onChange={(event) => setStudentSearch(event.target.value)}/>
                    </label>
                    {showRombelFilter && <label><span>Rombel</span>
                        <select value={studentRombel} onChange={(event) => setStudentRombel(event.target.value)}>
                            <option value="">Semua rombel</option>
                            {rombels.data?.map((rombel) => <option key={rombel.id} value={rombel.id}>{rombel.name}</option>)}
                        </select>
                    </label>}
                </div>
                <div className="ekskul-candidates">
                    {candidates.isPending && <p className="muted">Memuat siswa...</p>}
                    {candidates.isError && <p className="error">Daftar siswa gagal dimuat.</p>}
                    {candidates.data && candidates.data.length === 0 && <p className="muted">Tidak ada siswa aktif yang dapat ditambahkan.</p>}
                    {candidates.data?.map((student) => <label className="ekskul-candidate" key={student.student_id}>
                        <input type="checkbox" checked={selectedStudents.includes(student.student_id)}
                               onChange={(event) => setSelectedStudents((current) =>
                                   event.target.checked
                                       ? [...current, student.student_id]
                                       : current.filter((item) => item !== student.student_id))}/>
                        <span><strong>{student.full_name}</strong>
                            <small>{student.rombel_name || "Tanpa rombel"}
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
    </>;
}
