import { FormEvent, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Save } from "lucide-react";
import AdminLayout from "../../components/AdminLayout";
import ModalDialog from "../../components/ModalDialog";
import Toast from "../../components/Toast";
import { api } from "../../services/api";
import type {
  AcademicYear,
  ERaporSettings,
  ERaporSettingsAudit,
  ERaporSettingsPreview,
  GradingMode,
  PaperMargin,
  PaperSize,
} from "../../types";

type FormState = {
  gradingMode: GradingMode;
  size: PaperSize;
  margin: PaperMargin;
  customWidth: string;
  customHeight: string;
};

type ToastState = {
  title: string;
  message: string;
  variant: "success" | "error";
};

const PAGE_SIZES_MM: Record<Exclude<PaperSize, "CUSTOM">, { width: number; height: number }> = {
  A4: { width: 210, height: 297 },
  F4: { width: 215, height: 330 },
};

const MARGIN_MM: Record<PaperMargin, number> = {
  NORMAL: 15,
  NARROW: 10,
  MODERATE: 12.5,
};

const PAPER_OPTIONS: { value: PaperSize; label: string }[] = [
  { value: "A4", label: "A4 (210 × 297 mm)" },
  { value: "F4", label: "F4 (215 × 330 mm)" },
  { value: "CUSTOM", label: "Custom Size" },
];

const MARGIN_OPTIONS: { value: PaperMargin; label: string }[] = [
  { value: "NORMAL", label: "Normal (15 mm)" },
  { value: "NARROW", label: "Narrow (10 mm)" },
  { value: "MODERATE", label: "Moderate (12,5 mm)" },
];

const MODE_OPTIONS: { value: GradingMode; label: string }[] = [
  { value: "KKM", label: "KKM" },
  { value: "K13", label: "K13 (Pengetahuan/Keterampilan)" },
  { value: "MERDEKA", label: "Kurikulum Merdeka" },
];

const MIN_CONTENT_WIDTH_MM = 180;
const MIN_CUSTOM_WIDTH_MM = 200;
const MAX_CUSTOM_WIDTH_MM = 330;
const MIN_CUSTOM_HEIGHT_MM = 200;
const MAX_CUSTOM_HEIGHT_MM = 500;

const EMPTY_FORM: FormState = {
  gradingMode: "KKM",
  size: "A4",
  margin: "NORMAL",
  customWidth: "210",
  customHeight: "297",
};

function formFromSettings(settings: ERaporSettings): FormState {
  return {
    gradingMode: settings.grading_mode,
    size: settings.paper.size,
    margin: settings.paper.margin,
    customWidth: String(settings.paper.custom_width_mm),
    customHeight: String(settings.paper.custom_height_mm),
  };
}

function modeLabel(mode: GradingMode) {
  if (mode === "KKM") return "KKM";
  if (mode === "MERDEKA") return "Kurikulum Merdeka";
  return "K13";
}

function marginLabel(margin: PaperMargin) {
  if (margin === "NARROW") return "Narrow";
  if (margin === "MODERATE") return "Moderate";
  return "Normal";
}

function paperLabel(size: PaperSize, width: string, height: string) {
  if (size === "CUSTOM") return `Custom ${width || "-"} × ${height || "-"} mm`;
  return size;
}

function errorMessage(error: unknown, fallback: string) {
  const detail = (error as { response?: { data?: { detail?: unknown } } })
    ?.response?.data?.detail;
  return detail ? String(detail) : fallback;
}

export default function ERaporSettingsPage() {
  const queryClient = useQueryClient();
  const [academicYearId, setAcademicYearId] = useState("");
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [previewData, setPreviewData] = useState<ERaporSettingsPreview | null>(null);
  const [toast, setToast] = useState<ToastState | null>(null);

  const years = useQuery<AcademicYear[]>({
    queryKey: ["academic-years"],
    queryFn: async () => (await api.get("/management/academic-years")).data,
  });

  useEffect(() => {
    if (academicYearId || !years.data?.length) return;
    const active = years.data.find((year) => year.is_active);
    setAcademicYearId(active?.id || years.data[0].id);
  }, [academicYearId, years.data]);

  const settings = useQuery<ERaporSettings>({
    queryKey: ["erapor", "settings", academicYearId],
    queryFn: async () =>
      (
        await api.get("/erapor/settings", {
          params: { academic_year_id: academicYearId },
        })
      ).data,
    enabled: Boolean(academicYearId),
  });

  useEffect(() => {
    if (settings.data) setForm(formFromSettings(settings.data));
  }, [settings.data]);

  const history = useQuery<ERaporSettingsAudit[]>({
    queryKey: ["erapor", "settings", "history", academicYearId],
    queryFn: async () =>
      (
        await api.get("/erapor/settings/history", {
          params: { academic_year_id: academicYearId, limit: 5 },
        })
      ).data,
    enabled: Boolean(academicYearId),
  });

  const geometry = useMemo(() => {
    const customWidth = Number(form.customWidth);
    const customHeight = Number(form.customHeight);
    const page =
      form.size === "CUSTOM"
        ? { width: customWidth, height: customHeight }
        : PAGE_SIZES_MM[form.size];
    const margin = MARGIN_MM[form.margin];
    return { page, customWidth, customHeight, margin, contentWidth: page.width - 2 * margin };
  }, [form]);

  const validationError = useMemo(() => {
    if (form.size !== "CUSTOM") {
      return geometry.contentWidth + 1e-6 < MIN_CONTENT_WIDTH_MM
        ? `Area cetak minimal ${MIN_CONTENT_WIDTH_MM} mm agar tabel rapor muat.`
        : null;
    }
    if (
      !Number.isFinite(geometry.customWidth) ||
      geometry.customWidth < MIN_CUSTOM_WIDTH_MM ||
      geometry.customWidth > MAX_CUSTOM_WIDTH_MM
    ) {
      return `Lebar kertas custom harus antara ${MIN_CUSTOM_WIDTH_MM} dan ${MAX_CUSTOM_WIDTH_MM} mm.`;
    }
    if (
      !Number.isFinite(geometry.customHeight) ||
      geometry.customHeight < MIN_CUSTOM_HEIGHT_MM ||
      geometry.customHeight > MAX_CUSTOM_HEIGHT_MM
    ) {
      return `Tinggi kertas custom harus antara ${MIN_CUSTOM_HEIGHT_MM} dan ${MAX_CUSTOM_HEIGHT_MM} mm.`;
    }
    if (geometry.contentWidth + 1e-6 < MIN_CONTENT_WIDTH_MM) {
      return `Area cetak minimal ${MIN_CONTENT_WIDTH_MM} mm agar tabel rapor muat.`;
    }
    return null;
  }, [form.size, geometry]);

  const current = settings.data;
  const changed =
    Boolean(current) &&
    (form.gradingMode !== current!.grading_mode ||
      form.size !== current!.paper.size ||
      form.margin !== current!.paper.margin ||
      form.customWidth !== String(current!.paper.custom_width_mm) ||
      form.customHeight !== String(current!.paper.custom_height_mm));
  const canSave =
    Boolean(current) &&
    !validationError &&
    (changed || !current!.is_configured || current!.draft_card_count > 0);

  const preview = useMutation({
    mutationFn: async () =>
      (
        await api.post(
          "/erapor/settings/preview",
          {
            grading_mode: form.gradingMode,
            paper: {
              size: form.size,
              margin: form.margin,
              custom_width_mm: Number(form.customWidth),
              custom_height_mm: Number(form.customHeight),
            },
          },
          { params: { academic_year_id: academicYearId } },
        )
      ).data as ERaporSettingsPreview,
    onSuccess: (data) => {
      setPreviewData(data);
      setConfirmOpen(true);
    },
    onError: (error) =>
      setToast({
        title: "Gagal memeriksa dampak pengaturan",
        message: errorMessage(error, "Periksa kembali nilai pengaturan."),
        variant: "error",
      }),
  });

  const save = useMutation({
    mutationFn: async () =>
      (
        await api.put(
          "/erapor/settings",
          {
            grading_mode: form.gradingMode,
            paper: {
              size: form.size,
              margin: form.margin,
              custom_width_mm: Number(form.customWidth),
              custom_height_mm: Number(form.customHeight),
            },
          },
          { params: { academic_year_id: academicYearId } },
        )
      ).data as ERaporSettings,
    onSuccess: async (data) => {
      queryClient.setQueryData(["erapor", "settings", academicYearId], data);
      await queryClient.invalidateQueries({ queryKey: ["erapor"] });
      await queryClient.invalidateQueries({
        queryKey: ["erapor", "settings", "history"],
      });
      setConfirmOpen(false);
      setPreviewData(null);
      setToast({
        title: "Pengaturan E-Rapor diterapkan",
        message:
          data.draft_card_count > 0
            ? `${data.draft_card_count} rapor DRAFT disesuaikan dengan pengaturan baru.`
            : "Pengaturan disimpan. Belum ada rapor DRAFT pada tahun ajaran ini.",
        variant: "success",
      });
    },
    onError: (error) => {
      setConfirmOpen(false);
      setToast({
        title: "Gagal menyimpan pengaturan",
        message: errorMessage(error, "Periksa kembali nilai pengaturan."),
        variant: "error",
      });
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!canSave || save.isPending || preview.isPending) return;
    preview.mutate();
  }

  const selectedYear = years.data?.find((year) => year.id === academicYearId);

  return (
    <AdminLayout
      adminOnly
      title="Pengaturan E-Rapor"
      description="Atur kertas, margin, dan mode rapor untuk satu tahun ajaran. Perubahan diterapkan ke semua rapor DRAFT pada tahun tersebut."
    >
      <div className="erapor-page">
        <section className="panel erapor-settings-link-panel">
          <p className="muted">
            Sumber Nilai Harian, Mid/UAS, dan Absensi diatur terpisah agar perubahan
            komposisi tidak mengubah kertas atau mode rapor.
          </p>
          <Link href="/erapor/assessment" className="button-with-icon">
            Buka Komposisi Nilai
          </Link>
        </section>
        <section className="panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">PENGATURAN GLOBAL E-RAPOR</p>
              <h3>Konfigurasi per tahun ajaran</h3>
            </div>
            <label className="erapor-settings-year">
              <span>Tahun ajaran</span>
              <select
                aria-label="Tahun ajaran"
                value={academicYearId}
                onChange={(event) => {
                  setAcademicYearId(event.target.value);
                  setConfirmOpen(false);
                  setPreviewData(null);
                }}
                disabled={!years.data?.length}
              >
                {years.data?.map((year) => (
                  <option key={year.id} value={year.id}>
                    {year.year_name}
                    {year.is_active ? " (aktif)" : ""}
                  </option>
                ))}
              </select>
            </label>
          </div>

          {years.isPending && <p className="muted">Memuat tahun ajaran...</p>}
          {years.isError && (
            <p className="erapor-settings-error" role="alert">
              Gagal memuat tahun ajaran. Muat ulang halaman.
            </p>
          )}
          {!years.isPending && !years.isError && !years.data?.length && (
            <p className="muted">Belum ada tahun ajaran. Tambahkan di Master Data.</p>
          )}
          {settings.isPending && <p className="muted">Memuat pengaturan...</p>}
          {settings.isError && (
            <p className="erapor-settings-error" role="alert">
              Gagal memuat pengaturan E-Rapor. Muat ulang halaman.
            </p>
          )}

          {current && (
            <>
              <div className="erapor-settings-warning" role="status">
                <AlertTriangle size={20} aria-hidden="true" />
                <div>
                  <strong>Perhatian sebelum menerapkan</strong>
                  <p>
                    {current.draft_card_count > 0
                      ? `${current.draft_card_count} rapor berstatus DRAFT pada ${current.academic_year_name} akan diubah mengikuti mode, kertas, dan margin baru.`
                      : `Belum ada rapor DRAFT pada ${current.academic_year_name}. Pengaturan tetap disimpan untuk rapor berikutnya.`}{" "}
                    Rapor FINAL tidak diubah mode maupun nilainya; kertas/margin berlaku
                    saat PDF dicetak ulang. Jika mode beralih ke KKM, pastikan KKM setiap
                    mapel sudah diisi sebelum finalisasi.
                  </p>
                </div>
              </div>

              <form className="erapor-settings-form" onSubmit={submit}>
                <div className="erapor-form-grid">
                  <label>
                    <span>Mode rapor</span>
                    <select
                      aria-label="Mode rapor"
                      value={form.gradingMode}
                      onChange={(event) =>
                        setForm({ ...form, gradingMode: event.target.value as GradingMode })
                      }
                    >
                      {MODE_OPTIONS.map((option) => (
                        <option key={option.value} value={option.value}>
                          {option.label}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    <span>Ukuran kertas</span>
                    <select
                      aria-label="Ukuran kertas"
                      value={form.size}
                      onChange={(event) =>
                        setForm({ ...form, size: event.target.value as PaperSize })
                      }
                    >
                      {PAPER_OPTIONS.map((option) => (
                        <option key={option.value} value={option.value}>
                          {option.label}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    <span>Margin</span>
                    <select
                      aria-label="Margin"
                      value={form.margin}
                      onChange={(event) =>
                        setForm({ ...form, margin: event.target.value as PaperMargin })
                      }
                    >
                      {MARGIN_OPTIONS.map((option) => (
                        <option key={option.value} value={option.value}>
                          {option.label}
                        </option>
                      ))}
                    </select>
                  </label>
                  {form.size === "CUSTOM" && (
                    <>
                      <label>
                        <span>Lebar kertas (mm)</span>
                        <input
                          aria-label="Lebar kertas (mm)"
                          type="number"
                          min={MIN_CUSTOM_WIDTH_MM}
                          max={MAX_CUSTOM_WIDTH_MM}
                          step="0.1"
                          value={form.customWidth}
                          onChange={(event) =>
                            setForm({ ...form, customWidth: event.target.value })
                          }
                        />
                      </label>
                      <label>
                        <span>Tinggi kertas (mm)</span>
                        <input
                          aria-label="Tinggi kertas (mm)"
                          type="number"
                          min={MIN_CUSTOM_HEIGHT_MM}
                          max={MAX_CUSTOM_HEIGHT_MM}
                          step="0.1"
                          value={form.customHeight}
                          onChange={(event) =>
                            setForm({ ...form, customHeight: event.target.value })
                          }
                        />
                      </label>
                    </>
                  )}
                </div>

                <div className="erapor-settings-preview">
                  <span>
                    Mode: <strong>{modeLabel(form.gradingMode)}</strong>
                  </span>
                  <span>
                    Kertas: <strong>{paperLabel(form.size, form.customWidth, form.customHeight)}</strong>
                  </span>
                  <span>
                    Margin: <strong>{marginLabel(form.margin)}</strong>
                  </span>
                  <span>
                    Area cetak: <strong>{geometry.contentWidth.toFixed(1)} mm</strong>
                  </span>
                </div>

                {validationError && (
                  <p className="erapor-settings-error" role="alert">
                    {validationError}
                  </p>
                )}

                <div className="erapor-settings-actions">
                  <p className="muted">
                    {current.is_configured
                      ? `Terakhir diubah${
                          current.updated_by_name ? ` oleh ${current.updated_by_name}` : ""
                        }${current.updated_at ? ` pada ${new Date(current.updated_at).toLocaleString("id-ID")}` : ""}.`
                      : "Belum pernah disimpan; nilai di atas masih default."}
                  </p>
                  <button className="button-with-icon" type="submit" disabled={!canSave || save.isPending}>
                    <Save size={16} aria-hidden="true" />
                    {save.isPending ? "Menyimpan..." : "Simpan & Terapkan"}
                  </button>
                </div>
              </form>

              <section className="erapor-settings-history">
                <h4>Riwayat perubahan</h4>
                {history.isPending && <p className="muted">Memuat riwayat...</p>}
                {history.isError && (
                  <p className="erapor-settings-error" role="alert">
                    Gagal memuat riwayat pengaturan.
                  </p>
                )}
                {history.data && history.data.length === 0 && (
                  <p className="muted">Belum ada perubahan yang tercatat.</p>
                )}
                {history.data && history.data.length > 0 && (
                  <ul>
                    {history.data.map((entry) => (
                      <li key={entry.id}>
                        <strong>{new Date(entry.created_at).toLocaleString("id-ID")}</strong>
                        <span>
                          {entry.actor_name || "Admin"} · {entry.action} ·{" "}
                          {entry.affected_draft_cards} rapor DRAFT
                        </span>
                        <small>
                          {entry.old_values?.grading_mode || "-"} →{" "}
                          {entry.new_values?.grading_mode || "-"} · kertas{" "}
                          {entry.old_values?.paper?.size || "-"} →{" "}
                          {entry.new_values?.paper?.size || "-"}
                        </small>
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            </>
          )}
        </section>
      </div>

      <ModalDialog
        open={confirmOpen}
        title="Terapkan Pengaturan E-Rapor?"
        onClose={() => setConfirmOpen(false)}
      >
        <div className="erapor-settings-confirm">
          <p>
            Pengaturan akan diterapkan pada <strong>{selectedYear?.year_name}</strong>.
            {previewData && previewData.draft_card_count > 0 ? (
              <>
                {" "}
                Sebanyak <strong>{previewData.draft_card_count} rapor DRAFT</strong>{" "}
                akan diubah mengikuti mode, kertas, dan margin baru.
              </>
            ) : (
              " Belum ada rapor DRAFT yang akan diubah."
            )}{" "}
            Rapor FINAL tidak diubah mode maupun nilainya; rapor FINAL memakai
            snapshot kertas/margin saat difinalisasi.
          </p>
          {current && (
            <ul>
              <li>Mode: {modeLabel(current.grading_mode)} → {modeLabel(form.gradingMode)}</li>
              <li>
                Kertas: {current.paper.size} → {paperLabel(form.size, form.customWidth, form.customHeight)}
              </li>
              <li>
                Margin: {marginLabel(current.paper.margin)} → {marginLabel(form.margin)}
              </li>
            </ul>
          )}
          {previewData && previewData.warnings.length > 0 && (
            <div className="erapor-settings-warning-text">
              <strong>Periksa sebelum menerapkan:</strong>
              <ul>
                {previewData.warnings.map((warning) => (
                  <li key={warning}>{warning}</li>
                ))}
              </ul>
            </div>
          )}
          {previewData && previewData.final_card_count > 0 && (
            <p className="muted">
              {previewData.final_card_count} rapor FINAL tidak diubah dan tetap memakai
              snapshot kertas/margin saat difinalisasi.
            </p>
          )}
          <p className="muted">
            Tindakan ini langsung mengubah rapor DRAFT. Pastikan pengaturan sudah benar.
          </p>
          <div className="erapor-settings-confirm-actions">
            <button type="button" className="secondary" onClick={() => setConfirmOpen(false)}>
              Batal
            </button>
            <button
              type="button"
              className="button-with-icon"
              onClick={() => save.mutate()}
              disabled={save.isPending}
            >
              <Save size={16} aria-hidden="true" />
              {save.isPending ? "Menerapkan..." : "Ya, terapkan"}
            </button>
          </div>
        </div>
      </ModalDialog>

      {toast && (
        <Toast
          title={toast.title}
          message={toast.message}
          variant={toast.variant}
          onClose={() => setToast(null)}
        />
      )}
    </AdminLayout>
  );
}
