import { api } from "./api";
import type {
  BulkFaceRecordResponse,
  BulkFaceVerifyResponse,
  FaceEnrollResponse,
  FaceTemplateList,
  FaceVerifyResponse,
} from "../types";

export async function listStudentFaces(
  studentId: string,
): Promise<FaceTemplateList> {
  const response = await api.get(`/management/students/${studentId}/faces`);
  return response.data;
}

export async function enrollStudentFaces(
  studentId: string,
  files: File[],
): Promise<FaceEnrollResponse> {
  const payload = new FormData();
  files.forEach((file) => payload.append("images", file));
  const response = await api.post(
    `/management/students/${studentId}/faces/enroll`,
    payload,
  );
  return response.data;
}

export async function enrollFaceFromProfilePhoto(
  studentId: string,
): Promise<FaceEnrollResponse> {
  const response = await api.post(
    `/management/students/${studentId}/faces/enroll-from-photo`,
  );
  return response.data;
}

export async function deleteStudentFace(
  studentId: string,
  faceId: string,
): Promise<void> {
  await api.delete(`/management/students/${studentId}/faces/${faceId}`);
}

export async function purgeStudentFaces(studentId: string): Promise<void> {
  await api.delete(`/management/students/${studentId}/faces`);
}

export async function verifyFace(
  sessionId: string,
  image: Blob,
): Promise<FaceVerifyResponse> {
  const payload = new FormData();
  payload.append("session_id", sessionId);
  payload.append("image", image, "wajah.jpg");
  const response = await api.post("/attendance/face/verify", payload);
  return response.data;
}

export async function verifyFacesBulk(
  sessionId: string,
  image: Blob,
): Promise<BulkFaceVerifyResponse> {
  const payload = new FormData();
  payload.append("session_id", sessionId);
  payload.append("image", image, "grup.jpg");
  const response = await api.post("/attendance/face/verify-bulk", payload);
  return response.data;
}

export async function recordFacesBulk(
  sessionId: string,
  matches: { student_id: string; similarity?: number | null }[],
): Promise<BulkFaceRecordResponse> {
  const response = await api.post("/attendance/face/record-bulk", {
    session_id: sessionId,
    matches,
  });
  return response.data;
}

export async function testFaceRecognition(
  image: Blob,
  options?: {
    rombelId?: string;
    threshold?: number;
    margin?: number;
  },
): Promise<import("../types").FaceTestResponse> {
  const payload = new FormData();
  payload.append("image", image, "tes-wajah.jpg");
  if (options?.rombelId) payload.append("rombel_id", options.rombelId);
  if (typeof options?.threshold === "number") {
    payload.append("threshold", String(options.threshold));
  }
  if (typeof options?.margin === "number") {
    payload.append("margin", String(options.margin));
  }
  const response = await api.post("/management/face-test", payload);
  return response.data;
}

export async function testFaceFrame(
  image: Blob,
  options?: {
    rombelId?: string;
    threshold?: number;
    margin?: number;
  },
): Promise<import("../types").FacePreviewResponse> {
  const payload = new FormData();
  payload.append("image", image, "frame.jpg");
  if (options?.rombelId) payload.append("rombel_id", options.rombelId);
  if (typeof options?.threshold === "number") {
    payload.append("threshold", String(options.threshold));
  }
  if (typeof options?.margin === "number") {
    payload.append("margin", String(options.margin));
  }
  const response = await api.post("/management/face-test/frame", payload);
  return response.data;
}

export async function scanFaceFrame(
  sessionId: string,
  image: Blob,
): Promise<BulkFaceVerifyResponse> {
  const payload = new FormData();
  payload.append("session_id", sessionId);
  payload.append("image", image, "scan.jpg");
  const response = await api.post("/attendance/face/scan", payload);
  return response.data;
}
