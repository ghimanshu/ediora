import { notFound } from "next/navigation";
import AdminDoiRequests from "@/components/AdminDoiRequests";
export default async function Page({ params }: { params: Promise<{ requestId: string }> }) {
  const { requestId } = await params;
  const id = Number(requestId);
  if (!/^[1-9]\d*$/.test(requestId) || !Number.isSafeInteger(id)) notFound();
  return <AdminDoiRequests view="workspace" requestId={id} />;
}
