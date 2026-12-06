"use client";
import {useState} from "react";
import {api} from "@/lib/api";
import type {Journal} from "@/lib/journals";
import PublicationToggle from "@/components/PublicationToggle";
export default function JournalStatusControl({journal,onChanged,disabled=false}:{journal:Journal;onChanged:(journal:Journal)=>void;disabled?:boolean}){
 const [busy,setBusy]=useState(false),[error,setError]=useState(""),[message,setMessage]=useState("");
 async function toggle(){setBusy(true);setError("");setMessage("");try{const updated:Journal=await api(`editor/journal/status?journal_id=${journal.id}`,{status:journal.status==="Published"?"NotPublished":"Published"},"PATCH");onChanged(updated);setMessage(updated.status==="Published"?"Journal published.":"Journal unpublished.");}catch(e){setError((e as Error).message);}finally{setBusy(false);}}
 return <div className="journal-banner-status"><PublicationToggle label={journal.name} published={journal.status==="Published"} busy={busy} disabled={disabled} onToggle={()=>void toggle()}/>{error&&<span className="journal-status-feedback error" role="alert">{error}</span>}{message&&<span className="journal-status-feedback" role="status">{message}</span>}</div>;
}
