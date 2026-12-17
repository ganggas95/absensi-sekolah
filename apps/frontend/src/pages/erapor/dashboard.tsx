import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Filter, LayoutDashboard } from "lucide-react";
import AdminLayout from "../../components/AdminLayout";
import ModalDialog from "../../components/ModalDialog";
import { api } from "../../services/api";
import type { AcademicDashboard, AcademicTerm, ERaporContext, SubjectOption } from "../../types";

function fmt(value: number | null) {
  return value === null ? "—" : value.toLocaleString("id-ID", { maximumFractionDigits: 2 });
}

export default function AcademicDashboardPage() {
  const [termId, setTermId] = useState("");
  const [rombelId, setRombelId] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [filterOpen, setFilterOpen] = useState(false);
  const [draftTerm, setDraftTerm] = useState("");
  const [draftRombel, setDraftRombel] = useState("");
  const [draftSubject, setDraftSubject] = useState("");

  const terms = useQuery<AcademicTerm[]>({
    queryKey: ["erapor", "terms"],
    queryFn: async () => (await api.get("/erapor/terms")).data,
  });
  const context = useQuery<ERaporContext>({
    queryKey: ["erapor", "context"],
    queryFn: async () => (await api.get("/erapor/context")).data,
  });

  useEffect(() => {
    if (termId || !terms.data?.length) return;
    setTermId(terms.data[0].id);
  }, [termId, terms.data]);

  const selectedTerm = terms.data?.find((term) => term.id === termId);
  const termRombels = useMemo(
    () => (context.data?.rombels || []).filter((rombel) => rombel.academic_year_id === selectedTerm?.academic_year_id),
    [context.data?.rombels, selectedTerm?.academic_year_id],
  );
  const draftTermData = terms.data?.find((term) => term.id === draftTerm);
  const draftRombels = useMemo(
    () => (context.data?.rombels || []).filter((rombel) => rombel.academic_year_id === draftTermData?.academic_year_id),
    [context.data?.rombels, draftTermData?.academic_year_id],
  );

  const filterSubjects = useQuery<SubjectOption[]>({
    queryKey: ["erapor", "filter-subjects", draftTermData?.academic_year_id, draftRombel],
    queryFn: async () =>
      (
        await api.get("/erapor/subjects", {
          params: {
            academic_year_id: draftTermData!.academic_year_id,
            rombel_id: draftRombel,
          },
        })
      ).data,
    enabled: Boolean(draftTermData?.academic_year_id && draftRombel),
  });

  const dashboard = useQuery<AcademicDashboard>({
    queryKey: ["erapor", "academic-dashboard", termId, rombelId, subjectId],
    queryFn: async () =>
      (
        await api.get("/erapor/dashboard/academic", {
          params: {
            term_id: termId,
            ...(rombelId ? { rombel_id: rombelId } : {}),
            ...(subjectId ? { subject_id: subjectId } : {}),
          },
        })
      ).data,
    enabled: Boolean(termId),
  });

  const data = dashboard.data;
  const goodStudents = (data?.students || []).filter((student) => student.is_good);
  const improvingStudents = (data?.students || []).filter((student) => student.needs_improvement);
  const atRisk = (data?.attendance || []).filter((student) => student.needs_attention);
  const incompleteStudents = (data?.students || []).filter((student) => student.incomplete_subjects > 0);
  const activeRombel = termRombels.find((rombel) => rombel.id === rombelId)?.name;
  const activeTerm = selectedTerm ? `${selectedTerm.academic_year_name} · ${selectedTerm.semester === "GANJIL" ? "Ganjil" : "Genap"}` : "—";

  function openFilters() {
    setDraftTerm(termId);
    setDraftRombel(rombelId);
    setDraftSubject(subjectId);
    setFilterOpen(true);
  }

  function applyFilters() {
    setTermId(draftTerm || termId);
    setRombelId(draftRombel);
    setSubjectId(draftSubject);
    setFilterOpen(false);
  }

  return (
    <AdminLayout
      title="Dasbor Akademik"
      description="Ringkasan UAS, capaian pengetahuan/keterampilan, dan kehadiran siswa untuk satu periode semester."
    >
      <div className="erapor-page academic-dashboard">
        <section className="panel dashboard-toolbar">
          <div>
            <p className="eyebrow">PERIODE AKTIF</p>
            <h3>{activeTerm}</h3>
            <p className="muted">
              {activeRombel ? `Kelas ${activeRombel}` : "Semua kelas yang dapat diakses"}
              {data ? ` · ambang baik ${data.good_threshold}, perlu peningkatan ${data.attention_threshold}` : ""}
            </p>
          </div>
          <button type="button" className="button-with-icon" onClick={openFilters} disabled={!terms.data?.length}>
            <Filter size={16} aria-hidden="true" /> Filter
          </button>
        </section>

        {!terms.isLoading && !terms.data?.length && (
          <section className="panel">
            <p className="error">Belum ada periode semester. Admin perlu mengisi tanggal semester lebih dulu.</p>
          </section>
        )}
        {dashboard.isLoading && <p className="muted">Memuat dasbor...</p>}
        {dashboard.isError && <p className="error">Dasbor gagal dimuat. Periksa hak akses atau pilihan filter.</p>}

        {data && (
          <>
            {!data.formula_active && (
              <section className="panel dashboard-note">
                <LayoutDashboard size={18} aria-hidden="true" />
                <p className="muted">
                  Komposisi nilai belum aktif untuk periode ini. Capaian siswa memakai nilai rapor yang tersimpan.
                </p>
              </section>
            )}

            <section className="panel">
              <div className="panel-heading">
                <div>
                  <p className="eyebrow">RINGKASAN UJIAN SEMESTER</p>
                  <h3>Kelengkapan dan sebaran UAS</h3>
                </div>
              </div>
              {data.uas_summary.length === 0 ? (
                <p className="muted">Belum ada mapel yang dapat diringkas untuk filter ini.</p>
              ) : (
                <div className="erapor-table-wrap">
                  <table className="erapor-grade-table dashboard-table">
                    <thead>
                      <tr><th>Kelas</th><th>Mapel</th><th>Terisi</th><th>Rata-rata P</th><th>Rata-rata K</th><th>Di bawah KKM</th></tr>
                    </thead>
                    <tbody>
                      {data.uas_summary.map((row) => (
                        <tr key={`${row.rombel_id}-${row.subject_id}`}>
                          <td data-label="Kelas">{row.rombel_name}</td>
                          <td data-label="Mapel">{row.subject_name}</td>
                          <td data-label="Terisi">
                            <div className="completion-cell">
                              <span>{row.entered_count}/{row.student_count} · {row.completion_percentage}%</span>
                              <span className="completion-bar"><span style={{ width: `${row.completion_percentage}%` }} /></span>
                            </div>
                          </td>
                          <td data-label="Rata-rata P">{fmt(row.average_knowledge)}</td>
                          <td data-label="Rata-rata K">{fmt(row.average_skills)}</td>
                          <td data-label="Di bawah KKM">{row.below_kkm_count} siswa <span className="muted">(KKM {fmt(row.kkm)})</span></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            <div className="dashboard-columns">
              <section className="panel">
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">CAPAIAN BAIK</p>
                    <h3>Siswa dengan nilai baik</h3>
                  </div>
                  <span className="muted">{goodStudents.length} siswa</span>
                </div>
                <p className="muted">Rata-rata Pengetahuan atau Keterampilan mencapai ambang baik ({data.good_threshold}).</p>
                {goodStudents.length === 0 ? <p className="muted">Belum ada siswa yang memenuhi ambang.</p> : (
                  <StudentList rows={goodStudents} tone="good" />
                )}
              </section>
              <section className="panel">
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">PERLU PENINGKATAN</p>
                    <h3>Siswa yang perlu didampingi</h3>
                  </div>
                  <span className="muted">{improvingStudents.length} siswa</span>
                </div>
                <p className="muted">Rata-rata Pengetahuan atau Keterampilan masih di bawah {data.attention_threshold}.</p>
                {improvingStudents.length === 0 ? <p className="muted">Tidak ada siswa di bawah ambang untuk filter ini.</p> : (
                  <StudentList rows={improvingStudents} tone="attention" />
                )}
              </section>
            </div>

            {incompleteStudents.length > 0 && (
              <section className="panel">
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">DATA BELUM LENGKAP</p>
                    <h3>{incompleteStudents.length} siswa belum lengkap</h3>
                  </div>
                </div>
                <p className="muted">
                  Nilai belum final untuk sebagian mapel sehingga tidak dihitung sebagai capaian final.
                  Lengkapi nilai harian, Mid/UAS, atau absensi periode ini.
                </p>
              </section>
            )}

            <section className="panel">
              <div className="panel-heading">
                <div>
                  <p className="eyebrow">KEHADIRAN YANG PERLU PERHATIAN</p>
                  <h3>Alpha, terlambat, dan indikasi bolos</h3>
                </div>
                <span className="muted">{atRisk.length} siswa</span>
              </div>
              <p className="muted">
                Ambang: {data.alpha_threshold} hari alpha, {data.late_threshold} sesi terlambat, atau {data.truancy_threshold} hari indikasi bolos dalam semester.
                Indikasi bolos berarti tercatat ALPA pada suatu sesi KBM dan hadir pada sesi lain di hari yang sama.
              </p>
              {atRisk.length === 0 ? (
                <p className="muted">Tidak ada siswa yang melewati ambang kehadiran, atau bagian ini hanya tersedia untuk admin dan wali kelas.</p>
              ) : (
                <div className="erapor-table-wrap">
                  <table className="erapor-grade-table dashboard-table">
                    <thead><tr><th>Siswa</th><th>Kelas</th><th>Hari alpha</th><th>Sesi terlambat</th><th>Indikasi bolos</th><th>Sesi tercatat</th></tr></thead>
                    <tbody>
                      {atRisk.map((student) => (
                        <tr key={student.student_id}>
                          <td data-label="Siswa">{student.student_name}</td>
                          <td data-label="Kelas">{student.rombel_name}</td>
                          <td data-label="Hari alpha">{student.alpha_days}</td>
                          <td data-label="Sesi terlambat">{student.late_sessions}</td>
                          <td data-label="Indikasi bolos">{student.truancy_days}</td>
                          <td data-label="Sesi tercatat">{student.recorded_sessions}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </>
        )}
      </div>

      <ModalDialog open={filterOpen} title="Filter dasbor" onClose={() => setFilterOpen(false)}>
        <div className="dashboard-filter-form">
          <label>
            <span>Periode semester</span>
            <select value={draftTerm} onChange={(event) => { setDraftTerm(event.target.value); setDraftRombel(""); setDraftSubject(""); }}>
              {(terms.data || []).map((term) => <option key={term.id} value={term.id}>{term.academic_year_name} · {term.semester === "GANJIL" ? "Ganjil" : "Genap"}</option>)}
            </select>
          </label>
          <label>
            <span>Kelas</span>
            <select value={draftRombel} onChange={(event) => { setDraftRombel(event.target.value); setDraftSubject(""); }}>
              <option value="">Semua kelas yang dapat diakses</option>
              {draftRombels.map((rombel) => <option key={rombel.id} value={rombel.id}>{rombel.name}</option>)}
            </select>
          </label>
          <label>
            <span>Mata pelajaran</span>
            <select
              value={draftSubject}
              onChange={(event) => setDraftSubject(event.target.value)}
              disabled={!draftRombel}
            >
              <option value="">{draftRombel ? "Semua mata pelajaran" : "Pilih kelas terlebih dahulu"}</option>
              {(filterSubjects.data || []).map((subject) => (
                <option key={subject.id} value={subject.id}>{subject.name}</option>
              ))}
            </select>
          </label>
          <p className="muted">Filter mapel mengikuti pilihan kelas. Untuk periode ini, daftar mapel tidak memengaruhi perhitungan indikasi bolos.</p>
          <div className="dashboard-filter-actions">
            <button type="button" onClick={() => { setDraftRombel(""); setDraftSubject(""); }}>Reset kelas</button>
            <button type="button" onClick={() => setFilterOpen(false)}>Batal</button>
            <button type="button" onClick={applyFilters}>Terapkan</button>
          </div>
        </div>
      </ModalDialog>
    </AdminLayout>
  );
}

function StudentList({
  rows,
  tone,
}: {
  rows: AcademicDashboard["students"];
  tone: "good" | "attention";
}) {
  return (
    <div className="student-insight-list">
      {rows.map((student) => (
        <div className="student-insight-row" key={student.student_id}>
          <div>
            <strong>{student.student_name}</strong>
            <span>{student.rombel_name} · {student.assessed_subjects} mapel dinilai</span>
          </div>
          <div className={`student-score-pair ${tone}`}>
            <span>P {fmt(student.average_knowledge)}</span>
            <span>K {fmt(student.average_skills)}</span>
          </div>
        </div>
      ))}
    </div>
  );
}
