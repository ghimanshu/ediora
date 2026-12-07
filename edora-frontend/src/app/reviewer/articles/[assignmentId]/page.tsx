import {notFound} from "next/navigation";
import ReviewerArticleDetail from "@/components/ReviewerArticleDetail";
export default async function Page({params}:{params:Promise<{assignmentId:string}>}){const {assignmentId}=await params;const id=Number(assignmentId);if(!/^[1-9]\d*$/.test(assignmentId)||!Number.isSafeInteger(id))notFound();return <ReviewerArticleDetail assignmentId={id}/>;}
