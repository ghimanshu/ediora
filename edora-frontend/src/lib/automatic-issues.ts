import {api} from "@/lib/api";
export function automaticIssueLabel(frequency:string|undefined,publicationDate:string|null|undefined){
 const count:Record<string,number>={Monthly:12,Quarterly:4,Biannually:2,Annually:1};
 if(!frequency||!count[frequency])return "Set the journal frequency in Publishing Info.";
 if(!publicationDate)return `${count[frequency]} issues per calendar year. Select an article publication date.`;
 const [year,month]=publicationDate.split("-").map(Number);
 return `Issue ${Math.floor((month-1)/(12/count[frequency]))+1} (${year}) - ${frequency}`;
}
export async function confirmVolumeActivation(scope:"editor"|"admin",journalId:number,volumeId:number|undefined,title:string){
 const rows:{id:number;title:string;is_published:boolean;is_archived:boolean}[]=await api(`${scope}/volumes?journal_id=${journalId}`);
 const active=rows.filter(row=>row.id!==volumeId&&row.is_published&&!row.is_archived);
 if(active.length&&!window.confirm(`Make "${title}" the active volume? The currently active volume${active.length===1?"":"s"} (${active.map(row=>row.title).join(", ")}) will move to Archives. Articles and existing issues will be preserved.`))return null;
 return {confirm_archive_active:true,expected_active_volume_ids:active.map(row=>row.id)};
}
