import { FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  CheckCheck,
  Download,
  Eye,
  Pencil,
  Plus,
  Save,
  Settings2,
  SlidersHorizontal,
  Trash2,
} from "lucide-react";
import { useRouter } from "next/router";
import AdminLayout from "../../components/AdminLayout";
import ModalDialog from "../../components/ModalDialog";
import PaperSettingsModal from "../../components/erapor/PaperSettingsModal";
import ReportReviewModal from "../../components/erapor/ReportReviewModal";
import SubjectProgressCell from "../../components/erapor/SubjectProgressCell";
import Toast from "../../components/Toast";
import {
  PERSONALITY_OPTIONS,
  legacyPersonalityOption,
} from "../../lib/erapor-personality";
import { api } from "../../services/api";
import type {
  AcademicYear,
  BulkFinalizeResult,
  ERaporProfile,
  Extracurricular,
  GradingMode,
  RaporRoster,
  ReportCard,
  ReportPaperSettings,
  ReportPaperSettingsInput,
  Rombel,
  Semester,
  Student,
  SubjectOption,
} from "../../types";

type CardSubjectRow = {
  subject_id: string;
  name: string;
  kkm: string;
  intervalLength: string;
  knowledge: string;
  skills: string;
  finalInput: string;
  finalScore: number | null;
  predicate: string | null;
  description: string;
};

type CardForm = {
  grading_mode: GradingMode;
  homeroom_notes: string;
  sick_days: string;
  permission_days: string;
  absent_days: string;
  behavior_score: string;
  diligence_score: string;
  neatness_score: string;
  subjects: CardSubjectRow[];
  extracurriculars: Extracurricular[];
};

type ToastState = {
  title: string;
  message: string;
  variant: "success" | "error" | "warning";
};

const semesters: { value: Semester; label: string }[] = [
  { value: "GANJIL", label: "Semester Ganjil" },
  { value: "GENAP", label: "Semester Genap" },
];

function errorMessage(error: unknown, fallback: string) {
  const detail = (error as { response?: { data?: { detail?: unknown } } })?.response
    ?.data?.detail;
  if (typeof detail === "string") return detail;
  return fallback;
}

function toSubjectRow(subject: ReportCard["subjects"][number]): CardSubjectRow {
  return {
    subject_id: subject.subject_id,
    name: subject.subject_name,
    kkm: subject.kkm === null ? "" : String(subject.kkm),
    intervalLength:
      subject.interval_length === null ? "" : String(subject.interval_length),
    knowledge: subject.knowledge_score === null ? "" : String(subject.knowledge_score),
    skills: subject.skills_score === null ? "" : String(subject.skills_score),
    finalInput: subject.final_score === null ? "" : String(subject.final_score),
    finalScore: subject.final_score,
    predicate: subject.predicate,
    description: subject.description || "",
  };
}

function formFromCard(card: ReportCard): CardForm {
  return {
    grading_mode: card.grading_mode,
    homeroom_notes: card.homeroom_notes || "",
    sick_days: String(card.sick_days),
    permission_days: String(card.permission_days),
    absent_days: String(card.absent_days),
    behavior_score: card.behavior_score || "",
    diligence_score: card.diligence_score || "",
    neatness_score: card.neatness_score || "",
    subjects: card.subjects.map(toSubjectRow),
    extracurriculars: card.extracurriculars.map((item) => ({
      ...item,
    })),
  };
}

function emptyForm(mode: GradingMode = "K13"): CardForm {
  return {
    grading_mode: mode,
    homeroom_notes: "",
    sick_days: "0",
    permission_days: "0",
    absent_days: "0",
    behavior_score: "",
    diligence_score: "",
    neatness_score: "",
    subjects: [],
    extracurriculars: [],
  };
}

function numberOrNull(value: string) {
  const trimmed = value.trim();
  return trimmed ? Number(trimmed) : null;
}

function displayDate(value: string | null | undefined) {
  if (!value) return "-";
  const [year, month, day] = value.split("-");
  return `${day}/${month}/${year}`;
}

function displayFinal(row: CardSubjectRow, mode: string) {
  if (mode === "MERDEKA" || mode === "KKM") {
    return row.finalInput ? Number(row.finalInput) : null;
  }
  const values = [row.knowledge, row.skills]
    .map((value) => numberOrNull(value))
    .filter((value): value is number => value !== null);
  if (!values.length) return null;
  return Math.round((values.reduce((sum, value) => sum + value, 0) / values.length) * 100) / 100;
}

export default function ERaporCardsPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [academicYearId, setAcademicYearId] = useState("");
  const [semester, setSemester] = useState<Semester>("GANJIL");
  const [rombelId, setRombelId] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");
  const [filterOpen, setFilterOpen] = useState(false);
  const [draftFilters, setDraftFilters] = useState({
    academicYearId: "",
    semester: "GANJIL" as Semester,
    rombelId: "",
    status: "",
    search: "",
  });
  const [toast, setToast] = useState<ToastState | null>(null);
  const [form, setForm] = useState<CardForm>(() => emptyForm());
  const [addSubjectId, setAddSubjectId] = useState("");
  const [paperOpen, setPaperOpen] = useState(false);
  const [paperError, setPaperError] = useState<string | null>(null);
  const [reviewOpen, setReviewOpen] = useState(false);
  const [rankOpen, setRankOpen] = useState(false);
  const [rankInput, setRankInput] = useState("");
  const [rankError, setRankError] = useState("");
  const [rankResult, setRankResult] = useState<{
    cardId: string;
    override: string | null;
    rank: number | null;
  } | null>(null);
  const queryInitialised = useRef(false);

  const studentId = typeof router.query.student_id === "string" ? router.query.student_id : "";
  const editorOpen = Boolean(studentId);

  const years = useQuery<AcademicYear[]>({
    queryKey: ["academic-years"],
    queryFn: async () => (await api.get("/management/academic-years")).data,
  });
  const profile = useQuery<ERaporProfile>({
    queryKey: ["erapor", "profile", academicYearId],
    queryFn: async () =>
      (
        await api.get("/erapor/profile", {
          params: academicYearId ? { academic_year_id: academicYearId } : {},
        })
      ).data,
  });
  const rombels = useQuery<Rombel[]>({
    queryKey: ["erapor", "rombels", academicYearId],
    queryFn: async () =>
      (
        await api.get("/management/rombels", {
          params: { academic_year_id: academicYearId, limit: 100 },
        })
      ).data,
    enabled: Boolean(academicYearId),
  });
  const students = useQuery<Student[]>({
    queryKey: ["erapor", "students", rombelId],
    queryFn: async () =>
      (
        await api.get("/management/students", {
          params: { rombel_id: rombelId, limit: 100 },
        })
      ).data,
    enabled: Boolean(editorOpen && rombelId),
  });
  const roster = useQuery<RaporRoster>({
    queryKey: ["erapor", "rapor-roster", academicYearId, semester, rombelId],
    queryFn: async () =>
      (
        await api.get("/erapor/rapor/students", {
          params: {
            academic_year_id: academicYearId,
            semester,
            rombel_id: rombelId,
          },
        })
      ).data,
    enabled: Boolean(!editorOpen && academicYearId && semester && rombelId),
    staleTime: 30_000,
  });
  const subjectOptions = useQuery<SubjectOption[]>({
    queryKey: ["erapor", "subjects", academicYearId, rombelId, semester],
    queryFn: async () =>
      (
        await api.get("/erapor/subjects", {
          params: {
            academic_year_id: academicYearId,
            rombel_id: rombelId,
            semester,
          },
        })
      ).data,
    enabled: Boolean(editorOpen && academicYearId && rombelId),
  });
  const cardQuery = useQuery<ReportCard>({
    queryKey: ["erapor", "card", studentId, academicYearId, semester],
    queryFn: async () =>
      (
        await api.get(`/erapor/cards/${studentId}`, {
          params: { academic_year_id: academicYearId, semester },
        })
      ).data,
    enabled: Boolean(studentId && academicYearId && semester),
    retry: false,
  });
  const cardNotFound =
    cardQuery.isError && (cardQuery.error as { response?: { status?: number } })?.response?.status === 404;
  const selectedStudent = students.data?.find((student) => student.id === studentId);
  const localRank =
    cardQuery.data && rankResult?.cardId === cardQuery.data.id ? rankResult : null;
  const effectiveRank = localRank
    ? localRank.rank
    : cardQuery.data?.class_rank ?? null;
  const effectiveRankOverride = localRank
    ? localRank.override
    : cardQuery.data?.class_rank_override ?? null;
  const plannedExtracurriculars = useQuery<Extracurricular[]>({
    queryKey: [
      "erapor",
      "extracurricular-plan",
      studentId,
      academicYearId,
      semester,
    ],
    queryFn: async () =>
      (
        await api.get(`/erapor/cards/${studentId}/extracurriculars`, {
          params: { academic_year_id: academicYearId, semester },
        })
      ).data,
    enabled: Boolean(
      editorOpen && cardNotFound && studentId && academicYearId && semester,
    ),
    refetchOnWindowFocus: false,
  });

  useEffect(() => {
    if (!router.isReady || queryInitialised.current) return;
    queryInitialised.current = true;
    const year = router.query.academic_year_id;
    const term = router.query.semester;
    const rombel = router.query.rombel_id;
    if (typeof year === "string" && year) setAcademicYearId(year);
    if (term === "GANJIL" || term === "GENAP") setSemester(term);
    if (typeof rombel === "string" && rombel) setRombelId(rombel);
  }, [router.isReady, router.query]);

  useEffect(() => {
    if (academicYearId || !years.data?.length) return;
    const active = years.data.find((year) => year.is_active);
    setAcademicYearId(active?.id || years.data[0].id);
  }, [academicYearId, years.data]);

  useEffect(() => {
    if (!rombels.data?.length) {
      setRombelId("");
      return;
    }
    if (!rombels.data.some((rombel) => rombel.id === rombelId)) {
      setRombelId(rombels.data[0].id);
    }
  }, [rombels.data, rombelId]);

  useEffect(() => {
    if (cardQuery.data) setForm(formFromCard(cardQuery.data));
    else if (cardNotFound) setForm(emptyForm(profile.data?.grading_mode || "K13"));
  }, [cardQuery.data, cardNotFound]);

  useEffect(() => {
    setRankResult(null);
  }, [cardQuery.dataUpdatedAt]);

  useEffect(() => {
    if (!cardNotFound || !plannedExtracurriculars.data) return;
    setForm((current) => ({
      ...current,
      extracurriculars: plannedExtracurriculars.data.map((item) => ({...item})),
    }));
  }, [cardNotFound, plannedExtracurriculars.data]);

  const mode = form.grading_mode;
  const headmasterName =
    cardQuery.data?.headmaster_name || profile.data?.current_headmaster_name || null;
  const paper = profile.data?.paper;
  const paperLabel = paper
    ? `Kertas: ${
        paper.size === "CUSTOM"
          ? `Custom ${paper.custom_width_mm} × ${paper.custom_height_mm} mm`
          : paper.size
      } · Margin ${
        paper.margin === "NARROW"
          ? "Narrow"
          : paper.margin === "MODERATE"
            ? "Moderate"
            : "Normal"
      }`
    : "Kertas: -";

  const visibleStudents = useMemo(() => {
    const needle = search.trim().toLowerCase();
    return (roster.data?.items || []).filter((student) => {
      if (needle) {
        const haystack = `${student.student_name} ${student.nisn || ""}`.toLowerCase();
        if (!haystack.includes(needle)) return false;
      }
      if (statusFilter && student.card?.status !== statusFilter) return false;
      return true;
    });
  }, [roster.data, search, statusFilter]);

  const savePaper = useMutation({
    mutationFn: async (input: ReportPaperSettingsInput) =>
      (
        await api.put("/erapor/paper-settings", input, {
          params: academicYearId ? { academic_year_id: academicYearId } : {},
        })
      ).data as ReportPaperSettings,
    onSuccess: async (paper) => {
      queryClient.setQueryData<ERaporProfile>(
        ["erapor", "profile", academicYearId],
        (current) => (current ? { ...current, paper } : current),
      );
      await queryClient.invalidateQueries({ queryKey: ["erapor", "profile"] });
      setPaperOpen(false);
      setPaperError(null);
      setToast({
        title: "Pengaturan kertas disimpan",
        message: "Ukuran kertas dan margin rapor berhasil diperbarui.",
        variant: "success",
      });
    },
    onError: (error) =>
      setPaperError(
        errorMessage(error, "Pengaturan kertas gagal disimpan. Periksa kembali nilai."),
      ),
  });

  const save = useMutation({
    mutationFn: async () => {
      const payload = {
        rombel_id: rombelId,
        grading_mode: form.grading_mode,
        homeroom_notes: form.homeroom_notes || null,
        sick_days: Number(form.sick_days || 0),
        permission_days: Number(form.permission_days || 0),
        absent_days: Number(form.absent_days || 0),
        behavior_score: form.behavior_score || null,
        diligence_score: form.diligence_score || null,
        neatness_score: form.neatness_score || null,
        extracurriculars: form.extracurriculars
          .filter((item) => item.extracurricular_id)
          .map((item) => ({
            extracurricular_id: item.extracurricular_id,
            score: item.score || null,
            description: item.description || null,
          })),
        subjects: form.subjects.map((row) => ({
          subject_id: row.subject_id,
          ...(mode === "MERDEKA" || mode === "KKM"
            ? { final_score: numberOrNull(row.finalInput) }
            : {
                knowledge_score: numberOrNull(row.knowledge),
                skills_score: numberOrNull(row.skills),
              }),
          ...(mode === "KKM"
            ? {
                kkm: numberOrNull(row.kkm),
                interval_length: numberOrNull(row.intervalLength),
              }
            : {}),
          description: row.description.trim() || null,
        })),
      };
      return (
        await api.put(`/erapor/cards/${studentId}`, payload, {
          params: { academic_year_id: academicYearId, semester },
        })
      ).data as ReportCard;
    },
    onSuccess: async (card) => {
      queryClient.setQueryData(
        ["erapor", "card", studentId, academicYearId, semester],
        card,
      );
      await queryClient.invalidateQueries({ queryKey: ["erapor"] });
      setToast({
        title: "Rapor disimpan",
        message: "Data rapor berhasil disimpan.",
        variant: "success",
      });
    },
    onError: (error) =>
      setToast({
        title: "Gagal menyimpan",
        message: errorMessage(error, "Rapor gagal disimpan. Periksa kembali input."),
        variant: "error",
      }),
  });

  const updateRank = useMutation({
    mutationFn: async (classRank: string | null) =>
      (
        await api.put(
          `/erapor/cards/${studentId}/rank`,
          { class_rank: classRank },
          { params: { academic_year_id: academicYearId, semester } },
        )
      ).data as ReportCard,
    onSuccess: (card) => {
      setRankResult({
        cardId: card.id,
        override: card.class_rank_override ?? null,
        rank: card.class_rank ?? null,
      });
      setRankOpen(false);
      setRankError("");
      setToast({
        title: "Peringkat disimpan",
        message: "Peringkat siswa berhasil diperbarui.",
        variant: "success",
      });
    },
    onError: (error) =>
      setRankError(errorMessage(error, "Peringkat gagal disimpan. Periksa kembali input.")),
  });

  function openRankModal() {
    setRankInput(effectiveRankOverride ?? "");
    setRankError("");
    setRankOpen(true);
  }

  function changeRankInput(value: string) {
    let next = "";
    for (const char of value) {
      if (char >= "0" && char <= "9") {
        if (!next.includes("-")) next += char;
      } else if (char === "-") {
        if (next === "") next = "-";
      }
    }
    setRankInput(next);
    setRankError("");
  }

  function submitRank(event: FormEvent) {
    event.preventDefault();
    if (rankInput !== "" && rankInput !== "-" && !/^[0-9]+$/.test(rankInput)) {
      setRankError("Peringkat hanya boleh berisi angka, tanda '-', atau kosong.");
      return;
    }
    updateRank.mutate(rankInput === "" ? null : rankInput);
  }

  const finalize = useMutation({
    mutationFn: async () =>
      (
        await api.post(`/erapor/cards/${studentId}/finalize`, null, {
          params: { academic_year_id: academicYearId, semester },
        })
      ).data as ReportCard,
    onSuccess: async (card) => {
      queryClient.setQueryData(
        ["erapor", "card", studentId, academicYearId, semester],
        card,
      );
      await queryClient.invalidateQueries({ queryKey: ["erapor"] });
      setToast({
        title: "Rapor difinalisasi",
        message: "Rapor terkunci. Gunakan buka kembali untuk mengubah.",
        variant: "success",
      });
    },
    onError: (error) =>
      setToast({
        title: "Gagal finalisasi",
        message: errorMessage(error, "Rapor belum lengkap."),
        variant: "error",
      }),
  });

  const finalizeRombel = useMutation({
    mutationFn: async () =>
      (
        await api.post("/erapor/cards/finalize-bulk", {
          academic_year_id: academicYearId,
          semester,
          rombel_id: rombelId,
        })
      ).data as BulkFinalizeResult,
    onSuccess: async (result) => {
      await queryClient.invalidateQueries({ queryKey: ["erapor"] });
      const failureDetail = result.failures
        .slice(0, 3)
        .map((failure) => `${failure.student_name} (${failure.reason})`)
        .join("; ");
      const message = failureDetail
        ? `${result.message} ${failureDetail}${
            result.failures.length > 3 ? "; ..." : ""
          }`
        : result.message;
      const noWork =
        result.finalized_count === 0 && result.already_final_count === 0;
      setToast({
        title: result.failures.length
          ? result.finalized_count
            ? "Sebagian rapor difinalisasi"
            : "Finalisasi rombel belum lengkap"
          : noWork
            ? "Tidak ada rapor untuk difinalisasi"
            : "Finalisasi rombel selesai",
        message,
        variant:
          result.failures.length || noWork ? "warning" : "success",
      });
    },
    onError: (error) =>
      setToast({
        title: "Gagal finalisasi rombel",
        message: errorMessage(error, "Finalisasi rombel gagal. Coba lagi."),
        variant: "error",
      }),
  });

  const reopen = useMutation({
    mutationFn: async () =>
      (
        await api.post(`/erapor/cards/${studentId}/reopen`, null, {
          params: { academic_year_id: academicYearId, semester },
        })
      ).data as ReportCard,
    onSuccess: async (card) => {
      queryClient.setQueryData(
        ["erapor", "card", studentId, academicYearId, semester],
        card,
      );
      await queryClient.invalidateQueries({ queryKey: ["erapor"] });
      setToast({
        title: "Rapor dibuka",
        message: "Rapor dapat diedit kembali.",
        variant: "success",
      });
    },
    onError: (error) =>
      setToast({
        title: "Gagal membuka rapor",
        message: errorMessage(error, "Rapor gagal dibuka kembali."),
        variant: "error",
      }),
  });

  function confirmFinalizeRombel() {
    const rombelName =
      rombels.data?.find((rombel) => rombel.id === rombelId)?.name ||
      "rombel ini";
    if (
      !window.confirm(
        `Finalisasi semua rapor di ${rombelName}? Rapor yang belum lengkap akan dilewati dan rapor yang sudah final tidak berubah.`,
      )
    ) {
      return;
    }
    finalizeRombel.mutate();
  }

  async function downloadBatch() {
    try {
      const response = await api.post(
        "/erapor/batch-pdf",
        {
          academic_year_id: academicYearId,
          semester,
          rombel_id: rombelId,
        },
        { responseType: "blob" },
      );
      const url = URL.createObjectURL(response.data);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = "rapor-batch.pdf";
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (error) {
      setToast({
        title: "Gagal mengunduh",
        message: errorMessage(error, "PDF batch gagal diunduh."),
        variant: "error",
      });
    }
  }

  async function downloadPdf() {
    try {
      const response = await api.get(`/erapor/cards/${studentId}/pdf`, {
        params: { academic_year_id: academicYearId, semester },
        responseType: "blob",
      });
      const url = URL.createObjectURL(response.data);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `rapor-${selectedStudent?.nisn || studentId}.pdf`;
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (error) {
      setToast({
        title: "Gagal mengunduh",
        message: errorMessage(error, "PDF rapor gagal diunduh."),
        variant: "error",
      });
    }
  }

  function updateField(key: keyof CardForm, value: string) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  function openPaperSettings() {
    setPaperError(null);
    setPaperOpen(true);
  }

  function updateSubject(index: number, key: keyof CardSubjectRow, value: string) {
    setForm((current) => ({
      ...current,
      subjects: current.subjects.map((row, rowIndex) =>
        rowIndex === index ? { ...row, [key]: value } : row,
      ),
    }));
  }

  function addSubject() {
    const option = subjectOptions.data?.find((subject) => subject.id === addSubjectId);
    if (!option) return;
    if (form.subjects.some((subject) => subject.subject_id === option.id)) {
      setToast({
        title: "Mapel sudah ada",
        message: "Mata pelajaran tersebut sudah ada di rapor.",
        variant: "error",
      });
      return;
    }
    setForm((current) => ({
      ...current,
      subjects: [
        ...current.subjects,
        {
          subject_id: option.id,
          name: option.name,
          kkm: option.default_kkm === null ? "" : String(option.default_kkm),
          intervalLength:
            option.default_interval_length === null
              ? ""
              : String(option.default_interval_length),
          knowledge: "",
          skills: "",
          finalInput: "",
          finalScore: null,
          predicate: null,
          description: "",
        },
      ],
    }));
    setAddSubjectId("");
  }

  function removeSubject(index: number) {
    setForm((current) => ({
      ...current,
      subjects: current.subjects.filter((_, rowIndex) => rowIndex !== index),
    }));
  }

  function updateExtracurricular(
    index: number,
    key: "score" | "description",
    value: string,
  ) {
    setForm((current) => ({
      ...current,
      extracurriculars: current.extracurriculars.map((item, itemIndex) =>
        itemIndex === index ? { ...item, [key]: value } : item,
      ),
    }));
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    save.mutate();
  }

  function openStudent(id: string) {
    setAddSubjectId("");
    router.push({
      pathname: "/erapor/rapor",
      query: {
        academic_year_id: academicYearId,
        semester,
        rombel_id: rombelId,
        student_id: id,
      },
    });
  }

  function closeEditor() {
    setReviewOpen(false);
    router.push({
      pathname: "/erapor/rapor",
      query: { academic_year_id: academicYearId, semester, rombel_id: rombelId },
    });
  }

  function applyFilters(event: FormEvent) {
    event.preventDefault();
    setAcademicYearId(draftFilters.academicYearId);
    setSemester(draftFilters.semester);
    setRombelId(draftFilters.rombelId);
    setStatusFilter(draftFilters.status);
    setSearch(draftFilters.search);
    setFilterOpen(false);
  }

  function openFilters() {
    setDraftFilters({
      academicYearId,
      semester,
      rombelId,
      status: statusFilter,
      search,
    });
    setFilterOpen(true);
  }

  return (
    <AdminLayout
      adminOnly
      title="Rapor Siswa"
      description="Lihat dan edit rapor siswa per semester, lalu finalisasi dan cetak PDF."
    >
      {toast && (
        <Toast
          title={toast.title}
          message={toast.message}
          variant={toast.variant}
          onClose={() => setToast(null)}
        />
      )}

      {!editorOpen ? (
        <div className="erapor-page">
          <section className="panel">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">DAFTAR RAPOR</p>
                <h3>{rombelId ? "Rapor kelas" : "Pilih kelas"}</h3>
              </div>
              <div className="toolbar">
                <button
                  type="button"
                  className="button-with-icon"
                  disabled={!rombelId || roster.isPending || finalizeRombel.isPending}
                  onClick={confirmFinalizeRombel}
                >
                  <CheckCheck size={16} aria-hidden="true" />
                  {finalizeRombel.isPending ? "Memfinalisasi..." : "Finalisasi Rombel"}
                </button>
                <button type="button" className="button-with-icon" onClick={downloadBatch}>
                  <Download size={16} aria-hidden="true" />
                  Batch PDF
                </button>
                <button
                  type="button"
                  className="button-with-icon"
                  onClick={openPaperSettings}
                  disabled={!profile.data}
                >
                  <Settings2 size={16} aria-hidden="true" />
                  Pengaturan Kertas
                </button>
                <button type="button" className="button-with-icon" onClick={openFilters}>
                  <SlidersHorizontal size={16} aria-hidden="true" />
                  Filter
                </button>
              </div>
            </div>
            <p className="erapor-context-summary">
              {years.data?.find((year) => year.id === academicYearId)?.year_name || "-"} ·{" "}
              {semester === "GANJIL" ? "Ganjil" : "Genap"} ·{" "}
              {rombels.data?.find((rombel) => rombel.id === rombelId)?.name || "Semua kelas"}{" "}
              · <span className="erapor-paper-summary">{paperLabel}</span>
            </p>
            <div className="erapor-table-wrap">
              <table className="reports-table">
                <thead>
                  <tr>
                    <th>Nama</th>
                    <th>NISN</th>
                    <th>Rata-rata</th>
                    <th>Progres Nilai</th>
                    <th>Status</th>
                    <th>Aksi</th>
                  </tr>
                </thead>
                <tbody>
                  {visibleStudents.map((student) => {
                    const card = student.card;
                    return (
                      <tr key={student.student_id}>
                        <td data-label="Nama">{student.student_name}</td>
                        <td data-label="NISN">{student.nisn || "-"}</td>
                        <td data-label="Rata-rata">{card?.average_score ?? "-"}</td>
                        <td data-label="Progres Nilai">
                          <SubjectProgressCell
                            progress={student.progress}
                            studentName={student.student_name}
                          />
                        </td>
                        <td data-label="Status">{card?.status || "BELUM ADA"}</td>
                        <td data-label="Aksi">
                          <button
                            type="button"
                            className="button-with-icon"
                            onClick={() => openStudent(student.student_id)}
                          >
                            Buka
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              {roster.isLoading && (
                <p className="muted">Memuat daftar siswa...</p>
              )}
              {roster.isError && (
                <div className="erapor-roster-feedback" role="alert">
                  <span>Daftar siswa dan progres nilai gagal dimuat.</span>
                  <button type="button" onClick={() => roster.refetch()}>
                    Coba lagi
                  </button>
                </div>
              )}
              {roster.isSuccess && !visibleStudents.length && (
                <p className="muted">Tidak ada siswa yang sesuai filter.</p>
              )}
            </div>
          </section>
        </div>
      ) : (
        <form className="erapor-page" onSubmit={submit}>
          <section className="panel">
            <div className="panel-heading">
              <div>
                <button type="button" className="button-with-icon erapor-back" onClick={closeEditor}>
                  <ArrowLeft size={16} aria-hidden="true" />
                  Daftar
                </button>
                <p className="eyebrow">EDITOR RAPOR</p>
                <h3>{cardQuery.data?.student_name || selectedStudent?.full_name || "Rapor Siswa"}</h3>
              </div>
              <div className="toolbar">
                <button
                  type="button"
                  className="button-with-icon"
                  onClick={openPaperSettings}
                  disabled={!profile.data}
                >
                  <Settings2 size={16} aria-hidden="true" />
                  Pengaturan Kertas
                </button>
                <button
                  type="button"
                  className="button-with-icon"
                  onClick={() => setReviewOpen(true)}
                  disabled={!cardQuery.data}
                >
                  <Eye size={16} aria-hidden="true" />
                  Review Rapor
                </button>
                <button
                  type="button"
                  className="button-with-icon"
                  onClick={downloadPdf}
                >
                  <Download size={16} aria-hidden="true" />
                  PDF
                </button>
                <button type="submit" className="button-with-icon" disabled={save.isPending}>
                  <Save size={16} aria-hidden="true" />
                  {save.isPending ? "Menyimpan..." : "Simpan"}
                </button>
              </div>
            </div>
            <p className="erapor-context-summary">
              {years.data?.find((year) => year.id === academicYearId)?.year_name || "-"} ·{" "}
              {semester === "GANJIL" ? "Ganjil" : "Genap"} ·{" "}
              {cardQuery.data?.rombel_name || rombels.data?.find((rombel) => rombel.id === rombelId)?.name || "-"}{" "}
              · <span className="erapor-paper-summary">{paperLabel}</span>
            </p>
            <p className={`erapor-headmaster-note ${headmasterName ? "" : "warning"}`}>
              Kepala Sekolah: <strong>{headmasterName || "Belum diatur"}</strong>
            </p>
            <div className="erapor-readonly-summary">
              <span>
                Orang tua/wali:{" "}
                <strong>
                  {cardQuery.data?.parent_name ||
                    selectedStudent?.parent_name ||
                    "-"}
                </strong>{" "}
                <em>(dari data siswa)</em>
              </span>
              <span>
                Tempat rapor:{" "}
                <strong>
                  {cardQuery.data?.report_place ||
                    profile.data?.school_report_place ||
                    "-"}
                </strong>{" "}
                <em>(dari Konfigurasi Sekolah)</em>
              </span>
              <span>
                Tanggal rapor:{" "}
                <strong>
                  {cardQuery.data?.report_date
                    ? displayDate(cardQuery.data.report_date)
                    : "Ditentukan saat finalisasi"}
                </strong>
              </span>
            </div>
            {cardQuery.isPending && <p className="muted">Memuat rapor...</p>}
            {cardQuery.isError && !cardNotFound && (
              <p className="error" role="alert">Rapor gagal dimuat.</p>
            )}
            {cardNotFound && (
              <div className="erapor-new-card">
                <p>
                  Rapor belum dibuat. Isi data lalu simpan untuk membuat rapor baru.
                </p>
                <p className="muted">
                  Siswa: {selectedStudent?.full_name || studentId} · Rombel:{" "}
                  {rombels.data?.find((rombel) => rombel.id === rombelId)?.name || "-"}
                </p>
              </div>
            )}
            {!cardQuery.isPending && !cardQuery.isError && (cardQuery.data || cardNotFound) && (
              <div className="erapor-form-grid">
                <div className="erapor-mode-locked">
                  <span>Mode rapor</span>
                  <strong>
                    {form.grading_mode === "KKM"
                      ? "KKM"
                      : form.grading_mode === "MERDEKA"
                        ? "Kurikulum Merdeka"
                        : "K13 (Pengetahuan/Keterampilan)"}
                  </strong>
                  <small>Dikunci oleh Pengaturan E-Rapor tahun ajaran.</small>
                </div>
                <label>
                  <span>Sakit</span>
                  <input
                    aria-label="Sakit"
                    type="number"
                    min={0}
                    max={365}
                    value={form.sick_days}
                    onChange={(event) => updateField("sick_days", event.target.value)}
                  />
                </label>
                <label>
                  <span>Izin</span>
                  <input
                    aria-label="Izin"
                    type="number"
                    min={0}
                    max={365}
                    value={form.permission_days}
                    onChange={(event) => updateField("permission_days", event.target.value)}
                  />
                </label>
                <label>
                  <span>Alpa</span>
                  <input
                    aria-label="Alpa"
                    type="number"
                    min={0}
                    max={365}
                    value={form.absent_days}
                    onChange={(event) => updateField("absent_days", event.target.value)}
                  />
                </label>
                <label>
                  <span>Kelakuan</span>
                  <select
                    aria-label="Nilai kelakuan"
                    value={form.behavior_score}
                    onChange={(event) => updateField("behavior_score", event.target.value)}
                  >
                    <option value="">Belum diisi</option>
                    {legacyPersonalityOption(form.behavior_score) && (
                      <option value={form.behavior_score}>
                        Nilai lama: {form.behavior_score}
                      </option>
                    )}
                    {PERSONALITY_OPTIONS.map((option) => (
                      <option key={option} value={option}>
                        {option}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  <span>Kerajinan</span>
                  <select
                    aria-label="Nilai kerajinan"
                    value={form.diligence_score}
                    onChange={(event) => updateField("diligence_score", event.target.value)}
                  >
                    <option value="">Belum diisi</option>
                    {legacyPersonalityOption(form.diligence_score) && (
                      <option value={form.diligence_score}>
                        Nilai lama: {form.diligence_score}
                      </option>
                    )}
                    {PERSONALITY_OPTIONS.map((option) => (
                      <option key={option} value={option}>
                        {option}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  <span>Kerapian</span>
                  <select
                    aria-label="Nilai kerapian"
                    value={form.neatness_score}
                    onChange={(event) => updateField("neatness_score", event.target.value)}
                  >
                    <option value="">Belum diisi</option>
                    {legacyPersonalityOption(form.neatness_score) && (
                      <option value={form.neatness_score}>
                        Nilai lama: {form.neatness_score}
                      </option>
                    )}
                    {PERSONALITY_OPTIONS.map((option) => (
                      <option key={option} value={option}>
                        {option}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="resource-form-wide">
                  <span>Catatan wali kelas</span>
                  <textarea
                    aria-label="Catatan wali kelas"
                    value={form.homeroom_notes}
                    onChange={(event) => updateField("homeroom_notes", event.target.value)}
                    rows={3}
                  />
                </label>
              </div>
            )}
            {(cardQuery.data || cardNotFound) && (
              <div className="erapor-subject-toolbar">
                <div>
                  <strong>Mata pelajaran</strong>
                  <span className="muted"> {mode === "KKM" ? "Rapor KKM" : mode === "MERDEKA" ? "Kurikulum Merdeka" : "Kurikulum K13"}</span>
                </div>
                <div className="toolbar">
                  <select
                    aria-label="Tambah mata pelajaran"
                    value={addSubjectId}
                    onChange={(event) => setAddSubjectId(event.target.value)}
                  >
                    <option value="">Pilih mapel...</option>
                    {subjectOptions.data
                      ?.filter(
                        (subject) =>
                          !form.subjects.some((row) => row.subject_id === subject.id),
                      )
                      .map((subject) => (
                        <option key={subject.id} value={subject.id}>
                          {subject.name}
                        </option>
                      ))}
                  </select>
                  <button type="button" className="button-with-icon" onClick={addSubject}>
                    <Plus size={16} aria-hidden="true" />
                    Tambah
                  </button>
                </div>
              </div>
            )}
            {(cardQuery.data || cardNotFound) && (
              <div className="erapor-table-wrap">
                <table className="reports-table erapor-subject-table">
                  <thead>
                    <tr>
                      <th>Mata Pelajaran</th>
                      {mode === "KKM" ? (
                        <>
                          <th>KKM</th>
                          <th>Panjang Interval</th>
                          <th>Nilai</th>
                        </>
                      ) : mode === "MERDEKA" ? (
                        <th>Nilai Akhir</th>
                      ) : (
                        <>
                          <th>Pengetahuan</th>
                          <th>Keterampilan</th>
                          <th>Nilai Akhir</th>
                        </>
                      )}
                      <th>Predikat</th>
                      <th>Deskripsi</th>
                      <th>Aksi</th>
                    </tr>
                  </thead>
                  <tbody>
                    {form.subjects.map((row, index) => {
                      const final = displayFinal(row, mode);
                      return (
                        <tr key={row.subject_id}>
                          <td data-label="Mata Pelajaran">{row.name}</td>
                          {mode === "KKM" ? (
                            <>
                              <td data-label="KKM">
                                <input
                                  aria-label={`KKM ${row.name}`}
                                  type="number"
                                  min={0}
                                  max={100}
                                  step="0.01"
                                  value={row.kkm}
                                  onChange={(event) =>
                                    updateSubject(index, "kkm", event.target.value)
                                  }
                                />
                              </td>
                              <td data-label="Panjang Interval">
                                <input
                                  aria-label={`Panjang interval ${row.name}`}
                                  type="number"
                                  min={0.01}
                                  max={100}
                                  step="0.01"
                                  inputMode="decimal"
                                  value={row.intervalLength}
                                  onChange={(event) =>
                                    updateSubject(index, "intervalLength", event.target.value)
                                  }
                                />
                              </td>
                              <td data-label="Nilai">
                                <input
                                  aria-label={`Nilai ${row.name}`}
                                  type="number"
                                  min={0}
                                  max={100}
                                  step="0.01"
                                  value={row.finalInput}
                                  onChange={(event) =>
                                    updateSubject(index, "finalInput", event.target.value)
                                  }
                                />
                              </td>
                            </>
                          ) : mode === "MERDEKA" ? (
                            <td data-label="Nilai Akhir">
                              <input
                                aria-label={`Nilai akhir ${row.name}`}
                                type="number"
                                min={0}
                                max={100}
                                step="0.01"
                                value={row.finalInput}
                                onChange={(event) =>
                                  updateSubject(index, "finalInput", event.target.value)
                                }
                              />
                            </td>
                          ) : (
                            <>
                              <td data-label="Pengetahuan">
                                <input
                                  aria-label={`Pengetahuan ${row.name}`}
                                  type="number"
                                  min={0}
                                  max={100}
                                  step="0.01"
                                  value={row.knowledge}
                                  onChange={(event) =>
                                    updateSubject(index, "knowledge", event.target.value)
                                  }
                                />
                              </td>
                              <td data-label="Keterampilan">
                                <input
                                  aria-label={`Keterampilan ${row.name}`}
                                  type="number"
                                  min={0}
                                  max={100}
                                  step="0.01"
                                  value={row.skills}
                                  onChange={(event) =>
                                    updateSubject(index, "skills", event.target.value)
                                  }
                                />
                              </td>
                              <td data-label="Nilai Akhir">{final ?? "-"}</td>
                            </>
                          )}
                          <td data-label="Predikat">{row.predicate || "-"}</td>
                          <td data-label="Deskripsi">
                            <input
                              aria-label={`Deskripsi ${row.name}`}
                              value={row.description}
                              onChange={(event) =>
                                updateSubject(index, "description", event.target.value)
                              }
                            />
                          </td>
                          <td data-label="Aksi">
                            <button
                              type="button"
                              className="button-with-icon"
                              aria-label={`Hapus ${row.name}`}
                              onClick={() => removeSubject(index)}
                            >
                              <Trash2 size={14} aria-hidden="true" />
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
                {!form.subjects.length && (
                  <p className="muted">Belum ada mata pelajaran. Tambahkan dari pilihan di atas.</p>
                )}
              </div>
            )}
            {(cardQuery.data || cardNotFound) && (
              <>
                <div className="erapor-subject-toolbar">
                  <div>
                    <strong>Ekstrakurikuler</strong>
                    <span className="muted">
                      {" "}Kegiatan yang diikuti siswa. Nilai dari Guru Ekskul terisi otomatis;
                      nilai manual hanya untuk kegiatan yang belum dinilai guru.
                    </span>
                  </div>
                </div>
                <div className="erapor-table-wrap">
                  <table className="reports-table erapor-subject-table">
                    <thead>
                      <tr>
                        <th>Kegiatan</th>
                        <th>Nilai</th>
                        <th>Keterangan</th>
                      </tr>
                    </thead>
                    <tbody>
                      {form.extracurriculars.map((item, index) => (
                        <tr key={item.extracurricular_id || `extra-${index}`}>
                          <td data-label="Kegiatan">
                            {item.name}
                            {item.from_teacher && (
                              <small className="erapor-ext-source">Nilai dari Guru Ekskul</small>
                            )}
                          </td>
                          <td data-label="Nilai">
                            <input
                              aria-label={`Nilai ekstrakurikuler ${item.name}`}
                              value={item.score || ""}
                              disabled={Boolean(item.from_teacher)}
                              onChange={(event) =>
                                updateExtracurricular(index, "score", event.target.value)
                              }
                              placeholder="B"
                            />
                          </td>
                          <td data-label="Keterangan">
                            <input
                              aria-label={`Keterangan ekstrakurikuler ${item.name}`}
                              value={item.description || ""}
                              disabled={Boolean(item.from_teacher)}
                              onChange={(event) =>
                                updateExtracurricular(index, "description", event.target.value)
                              }
                              placeholder="Aktif dalam kegiatan ekstrakurikuler ini"
                            />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {!form.extracurriculars.length && (
                    <p className="muted">Siswa belum terdaftar pada ekstrakurikuler tahun ajaran ini.</p>
                  )}
                </div>
              </>
            )}
            {cardQuery.data && (
              <div className="erapor-rank-row">
                <p className="erapor-summary-line">
                  Total: <strong>{cardQuery.data.total_score ?? "-"}</strong> · Rata-rata:{" "}
                  <strong>{cardQuery.data.average_score ?? "-"}</strong> · Peringkat:{" "}
                  <strong>
                    {effectiveRank ?? "-"} dari {cardQuery.data.class_size ?? "-"}
                  </strong>
                  {effectiveRankOverride !== null && (
                    <span className="erapor-rank-manual">Manual</span>
                  )}
                </p>
                <button
                  type="button"
                  className="button-with-icon erapor-rank-edit"
                  onClick={openRankModal}
                >
                  <Pencil size={15} aria-hidden="true" />
                  Edit peringkat
                </button>
              </div>
            )}
            {cardQuery.data && (
              <div className="toolbar erapor-finalize-bar">
                {cardQuery.data.status === "FINAL" ? (
                  <button
                    type="button"
                    className="button-with-icon"
                    disabled={reopen.isPending}
                    onClick={() => reopen.mutate()}
                  >
                    {reopen.isPending ? "Membuka..." : "Buka Kembali Rapor"}
                  </button>
                ) : (
                  <button
                    type="button"
                    className="button-with-icon"
                    disabled={finalize.isPending}
                    onClick={() => {
                      if (window.confirm("Finalisasi rapor? Setelah final, rapor terkunci.")) {
                        finalize.mutate();
                      }
                    }}
                  >
                    {finalize.isPending ? "Memfinalisasi..." : "Finalisasi Rapor"}
                  </button>
                )}
                <span className="erapor-status-label">
                  Status: <strong>{cardQuery.data.status}</strong>
                </span>
              </div>
            )}
          </section>
        </form>
      )}

      <ModalDialog open={filterOpen} title="Filter rapor" onClose={() => setFilterOpen(false)}>
        <form className="resource-form-grid" onSubmit={applyFilters}>
          <label>
            <span>Tahun ajaran</span>
            <select
              aria-label="Tahun ajaran"
              value={draftFilters.academicYearId}
              onChange={(event) =>
                setDraftFilters({ ...draftFilters, academicYearId: event.target.value })
              }
            >
              {years.data?.map((year) => (
                <option key={year.id} value={year.id}>
                  {year.year_name}
                </option>
              ))}
            </select>
          </label>
          <label>
            <span>Semester</span>
            <select
              aria-label="Semester"
              value={draftFilters.semester}
              onChange={(event) =>
                setDraftFilters({
                  ...draftFilters,
                  semester: event.target.value as Semester,
                })
              }
            >
              {semesters.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>
          <label>
            <span>Rombel</span>
            <select
              aria-label="Rombel"
              value={draftFilters.rombelId}
              onChange={(event) =>
                setDraftFilters({ ...draftFilters, rombelId: event.target.value })
              }
            >
              {rombels.data?.map((rombel) => (
                <option key={rombel.id} value={rombel.id}>
                  {rombel.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            <span>Status</span>
            <select
              aria-label="Status rapor"
              value={draftFilters.status}
              onChange={(event) =>
                setDraftFilters({ ...draftFilters, status: event.target.value })
              }
            >
              <option value="">Semua status</option>
              <option value="DRAFT">Draft</option>
              <option value="FINAL">Final</option>
            </select>
          </label>
          <label className="resource-form-wide">
            <span>Cari siswa</span>
            <input
              aria-label="Cari siswa"
              value={draftFilters.search}
              onChange={(event) =>
                setDraftFilters({ ...draftFilters, search: event.target.value })
              }
              placeholder="Nama atau NISN"
            />
          </label>
          <div className="modal-actions resource-form-wide">
            <button type="button" className="button-with-icon" onClick={() => setFilterOpen(false)}>
              Batal
            </button>
            <button type="submit" className="button-with-icon">
              Terapkan filter
            </button>
          </div>
        </form>
      </ModalDialog>

      <ModalDialog
        open={rankOpen}
        title="Edit peringkat siswa"
        onClose={() => {
          if (!updateRank.isPending) setRankOpen(false);
        }}
      >
        <form className="grid" onSubmit={submitRank}>
          <p className="muted">
            Kosongkan untuk memakai peringkat otomatis. Isi <strong>-</strong> untuk
            menampilkan tanda strip tanpa peringkat. Isi angka untuk peringkat manual.
          </p>
          <label>
            <span>Peringkat</span>
            <input
              autoFocus
              aria-label="Peringkat"
              maxLength={20}
              placeholder={
                effectiveRankOverride === null
                  ? `Otomatis (${cardQuery.data?.class_rank ?? "-"})`
                  : "Angka, - atau kosong"
              }
              value={rankInput}
              disabled={updateRank.isPending}
              onChange={(event) => changeRankInput(event.target.value)}
            />
          </label>
          <p className="muted">
            Hanya angka, tanda <strong>-</strong>, atau input kosong. Mengubah
            peringkat siswa ini tidak mengubah peringkat siswa lain.
          </p>
          {rankError && <p className="error" role="alert">{rankError}</p>}
          <div className="modal-actions">
            <button type="button" onClick={() => setRankOpen(false)} disabled={updateRank.isPending}>
              Batal
            </button>
            <button type="submit" disabled={updateRank.isPending}>
              {updateRank.isPending ? "Menyimpan..." : "Simpan"}
            </button>
          </div>
        </form>
      </ModalDialog>

      <ReportReviewModal
        open={reviewOpen && Boolean(cardQuery.data)}
        onClose={() => setReviewOpen(false)}
        targets={[
          {
            studentId,
            studentName:
              cardQuery.data?.student_name ||
              selectedStudent?.full_name ||
              "Rapor Siswa",
            nisn: cardQuery.data?.nisn || selectedStudent?.nisn || null,
          },
        ]}
        academicYearId={academicYearId}
        semester={semester}
      />

      <PaperSettingsModal
        open={paperOpen}
        settings={profile.data?.paper || null}
        saving={savePaper.isPending}
        error={paperError}
        onClose={() => setPaperOpen(false)}
        onSave={(input) => savePaper.mutate(input)}
      />
    </AdminLayout>
  );
}
