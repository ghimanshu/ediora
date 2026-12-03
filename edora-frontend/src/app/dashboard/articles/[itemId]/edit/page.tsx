import { notFound } from "next/navigation";
import EditorPublicationWorkspace from "@/components/EditorPublicationWorkspace";
export default async function Page({ params }: { params: Promise<{ itemId: string }> }) {
  const { itemId } = await params; const id = Number(itemId);
  if (!/^[1-9]\d*$/.test(itemId) || !Number.isSafeInteger(id)) notFound();
  return <section className="article-management-page "><EditorPublicationWorkspace mode="articles" editId={id} /></section>;
}
