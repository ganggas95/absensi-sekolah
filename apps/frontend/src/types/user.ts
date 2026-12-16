export type Role = "ADMIN" | "GURU" | "GURU_EKSKUL";

export type User = {
  id: string;
  username: string;
  full_name: string;
  role: Role;
  is_active: boolean;
};
