"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, getActingStaff, School, setActingStaff, Staff } from "@/lib/api";

interface Ctx {
  school: School | null;
  staff: Staff[];
  acting: Staff | null;
  setActing: (id: string) => void;
  reload: () => Promise<void>;
  error: string;
}

const SchoolCtx = createContext<Ctx>({
  school: null,
  staff: [],
  acting: null,
  setActing: () => {},
  reload: async () => {},
  error: "",
});

export function SchoolProvider({ schoolId, children }: { schoolId: string; children: React.ReactNode }) {
  const [school, setSchool] = useState<School | null>(null);
  const [staff, setStaff] = useState<Staff[]>([]);
  const [actingId, setActingId] = useState("");
  const [error, setError] = useState("");

  const reload = useCallback(async () => {
    try {
      const [s, st] = await Promise.all([api<School>(`schools/${schoolId}`), api<Staff[]>(`schools/${schoolId}/staff`)]);
      setSchool(s);
      setStaff(st);
      setError("");
      const saved = getActingStaff(schoolId);
      const pick = st.find((x) => x.id === saved) ?? st.find((x) => x.role === "principal") ?? st[0];
      setActingId(pick?.id ?? "");
    } catch (e) {
      setError((e as Error).message);
    }
  }, [schoolId]);

  useEffect(() => {
    reload();
  }, [reload]);

  const setActing = (id: string) => {
    setActingStaff(schoolId, id);
    setActingId(id);
  };

  return (
    <SchoolCtx.Provider value={{ school, staff, acting: staff.find((s) => s.id === actingId) ?? null, setActing, reload, error }}>
      {children}
    </SchoolCtx.Provider>
  );
}

export const useSchool = () => useContext(SchoolCtx);
