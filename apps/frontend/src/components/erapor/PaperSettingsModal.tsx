import { FormEvent, useEffect, useMemo, useState } from "react";
import { Save } from "lucide-react";
import ModalDialog from "../ModalDialog";
import type {
  PaperMargin,
  PaperSize,
  ReportPaperSettings,
  ReportPaperSettingsInput,
} from "../../types";

type FormState = {
  size: PaperSize;
  margin: PaperMargin;
  customWidth: string;
  customHeight: string;
};

type Props = {
  open: boolean;
  settings: ReportPaperSettings | null;
  saving: boolean;
  error: string | null;
  onClose: () => void;
  onSave: (input: ReportPaperSettingsInput) => void;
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

const MIN_CONTENT_WIDTH_MM = 180;
const MIN_CUSTOM_WIDTH_MM = 200;
const MAX_CUSTOM_WIDTH_MM = 330;
const MIN_CUSTOM_HEIGHT_MM = 200;
const MAX_CUSTOM_HEIGHT_MM = 500;

const EMPTY_FORM: FormState = {
  size: "A4",
  margin: "NORMAL",
  customWidth: "210",
  customHeight: "297",
};

function formatMm(value: number) {
  if (!Number.isFinite(value)) return "-";
  return Number.isInteger(value) ? String(value) : value.toFixed(1).replace(".", ",");
}

function formFromSettings(settings: ReportPaperSettings): FormState {
  return {
    size: settings.size,
    margin: settings.margin,
    customWidth: String(settings.custom_width_mm),
    customHeight: String(settings.custom_height_mm),
  };
}

export default function PaperSettingsModal({
  open,
  settings,
  saving,
  error,
  onClose,
  onSave,
}: Props) {
  const [form, setForm] = useState<FormState>(EMPTY_FORM);

  useEffect(() => {
    if (!open || !settings) return;
    setForm(formFromSettings(settings));
  }, [open, settings]);

  const geometry = useMemo(() => {
    const customWidth = Number(form.customWidth);
    const customHeight = Number(form.customHeight);
    const page =
      form.size === "CUSTOM"
        ? { width: customWidth, height: customHeight }
        : PAGE_SIZES_MM[form.size];
    const margin = MARGIN_MM[form.margin];
    const contentWidth = page.width - 2 * margin;
    return { page, customWidth, customHeight, margin, contentWidth };
  }, [form]);

  const validationError = useMemo(() => {
    if (form.size !== "CUSTOM") {
      return null;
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
    if (geometry.contentWidth < MIN_CONTENT_WIDTH_MM) {
      const minimumWidth = MIN_CONTENT_WIDTH_MM + 2 * geometry.margin;
      return `Lebar kertas minimal ${formatMm(minimumWidth)} mm untuk margin ${
        MARGIN_OPTIONS.find((item) => item.value === form.margin)?.label.split(" ")[0]
      } agar tabel rapor muat.`;
    }
    return null;
  }, [form.size, geometry]);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!settings || saving || validationError) return;
    onSave({
      size: form.size,
      margin: form.margin,
      custom_width_mm: geometry.customWidth,
      custom_height_mm: geometry.customHeight,
    });
  }

  const message = validationError || error;

  return (
    <ModalDialog open={open} title="Pengaturan Kertas Rapor" onClose={onClose}>
      {!settings ? (
        <p className="muted">Memuat pengaturan kertas...</p>
      ) : (
        <form className="resource-form-grid" onSubmit={submit}>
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
                  inputMode="decimal"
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
                  inputMode="decimal"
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
          <p className="muted resource-form-wide erapor-paper-hint">
            Halaman {formatMm(geometry.page.width)} × {formatMm(geometry.page.height)} mm ·
            margin {formatMm(geometry.margin)} mm · area cetak{" "}
            {formatMm(geometry.contentWidth)} mm. Berlaku untuk semua PDF rapor, satuan
            maupun batch.
          </p>
          <p className="muted resource-form-wide erapor-paper-hint">
            Rapor dengan banyak mata pelajaran disarankan memakai F4 agar tetap satu
            halaman.
          </p>
          {message && (
            <p className="error resource-form-wide" role="alert">
              {message}
            </p>
          )}
          <div className="modal-actions resource-form-wide">
            <button type="button" className="button-with-icon" onClick={onClose}>
              Batal
            </button>
            <button
              type="submit"
              className="button-with-icon"
              disabled={saving || Boolean(validationError)}
            >
              <Save size={16} aria-hidden="true" />
              {saving ? "Menyimpan..." : "Simpan Pengaturan"}
            </button>
          </div>
        </form>
      )}
    </ModalDialog>
  );
}
