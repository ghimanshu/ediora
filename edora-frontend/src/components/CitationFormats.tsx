"use client";
import {useMemo,useState} from "react";
import {styles,formatCitation,type CitationMetadata} from "@/lib/citation-runtime";
export default function CitationFormats({metadata}:{metadata?:CitationMetadata}){
 const [style,setStyle]=useState("ACM");
 const text=useMemo(()=>{try{return formatCitation(metadata,style);}catch{return "Could not format this citation. Please check the article metadata.";}},[metadata,style]);
 return <div className="citation-formats"><label>Citation format <select aria-label="Citation format" value={style} onChange={e=>setStyle(e.target.value)}>{styles.map(name=><option key={name}>{name}</option>)}</select></label><p className="citation-text" aria-live="polite">{text}</p></div>;
}
