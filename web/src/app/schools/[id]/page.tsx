import { redirect } from "next/navigation";

export default async function SchoolIndex({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  redirect(`/schools/${id}/simulator`);
}
