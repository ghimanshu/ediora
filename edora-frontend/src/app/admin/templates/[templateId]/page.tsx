import { notFound } from "next/navigation";
import AdminTemplateEditorPage from "@/components/AdminTemplateEditorPage";

export default async function Page({ params }: { params: Promise<{ templateId: string }> }) {
  const { templateId } = await params;
  const id = Number(templateId);
  if (!Number.isSafeInteger(id) || id < 1) notFound();
  return <AdminTemplateEditorPage key={id} templateId={id} />;
}
