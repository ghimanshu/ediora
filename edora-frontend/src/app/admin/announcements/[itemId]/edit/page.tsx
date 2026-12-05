import {notFound} from "next/navigation";
import AnnouncementManager from "@/components/AnnouncementManager";
export default async function Page({params}:{params:Promise<{itemId:string}>}){const {itemId}=await params;const id=Number(itemId);if(!/^[1-9]\d*$/.test(itemId)||!Number.isSafeInteger(id))notFound();return <AnnouncementManager scope="admin" editId={id}/>;}
