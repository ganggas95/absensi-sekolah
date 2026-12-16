export const EKSKUL_DAYS = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"];

export const ATTENDANCE_OPTIONS: {value: "" | "HADIR" | "TERLAMBAT" | "IZIN" | "SAKIT" | "ALPA"; label: string}[] = [
  {value: "", label: "Belum diisi"},
  {value: "HADIR", label: "Hadir"},
  {value: "TERLAMBAT", label: "Terlambat"},
  {value: "IZIN", label: "Izin"},
  {value: "SAKIT", label: "Sakit"},
  {value: "ALPA", label: "Alpa"},
];

export function dayName(day: number) {
  return EKSKUL_DAYS[day] || "-";
}

export function clock(value: string | null | undefined) {
  return value ? value.slice(0, 5) : "-";
}

export function localDateValue(value = new Date()) {
  const year = value.getFullYear();
  const month = String(value.getMonth() + 1).padStart(2, "0");
  const day = String(value.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function displayDate(value: string | null | undefined) {
  if (!value) return "-";
  const [year, month, day] = value.split("-");
  if (!year || !month || !day) return value;
  return new Date(Number(year), Number(month) - 1, Number(day)).toLocaleDateString("id-ID", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}

export function errorDetail(error: unknown, fallback: string) {
  const detail = (error as {response?: {data?: {detail?: unknown}}})?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length) {
    const first = detail[0] as {msg?: string};
    if (first?.msg) return first.msg;
  }
  return fallback;
}
