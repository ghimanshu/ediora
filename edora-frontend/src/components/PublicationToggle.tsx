"use client";
export default function PublicationToggle({published,busy=false,disabled=false,reason,label,onToggle}:{published:boolean;busy?:boolean;disabled?:boolean;reason?:string;label:string;onToggle:()=>void}){
 return <div className="publication-toggle-control"><button type="button" role="switch" aria-checked={published} aria-label={`Publish ${label}`} aria-busy={busy} disabled={busy||disabled} title={reason??(published?"Unpublish":"Publish")} className="publication-toggle" onClick={onToggle}><span className="publication-toggle-track" aria-hidden="true"/><strong>{busy?"Saving...":published?"Published":"Unpublished"}</strong></button>{reason&&<small>{reason}</small>}</div>;
}
