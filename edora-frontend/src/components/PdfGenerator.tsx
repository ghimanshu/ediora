"use client";
import {useEffect,useRef,useState} from "react";
import {api} from "@/lib/api";
type Template={id:number;name:string;description:string};
type Props={articleId:number;scope:"admin"|"editor";initial:Record<string,string>;onGenerated:(file:File)=>void};
const labels:Record<string,string>={journal_name:"Journal name",journal_description:"Journal description",title:"Article title",authors:"Authors",affiliations:"Affiliations",article_type:"Article type",access:"Access label",citation:"Journal citation",doi:"DOI",issn:"ISSN",received:"Received date",revised:"Revised date",accepted:"Accepted date",published:"Publication date",keywords:"Keywords",corresponding_author:"Corresponding author",corresponding_email:"Corresponding email",orcid:"ORCID",abstract:"Abstract"};
export default function PdfGenerator({articleId,scope,initial,onGenerated}:Props){
 const [templates,setTemplates]=useState<Template[]>([]),[selected,setSelected]=useState(""),[fields,setFields]=useState(initial),[busy,setBusy]=useState(false),[error,setError]=useState(""),[message,setMessage]=useState(""),[preview,setPreview]=useState("");
 const previousDescription=useRef(initial.journal_description??"");
 useEffect(()=>{const description=initial.journal_description??"";setFields(current=>current.journal_description===previousDescription.current?{...current,journal_description:description}:current);previousDescription.current=description;},[initial.journal_description]);
 useEffect(()=>()=>{if(preview) URL.revokeObjectURL(preview);},[preview]);
 useEffect(()=>{api("pdf-templates").then(setTemplates).catch(e=>setError(e.message));},[]);
 async function generate(){setBusy(true);setError("");setMessage("");try{const result=await api(`${scope}/articles/${articleId}/generate-pdf`,{template_id:Number(selected),fields},"POST");const binary=atob(result.pdf_base64);const bytes=Uint8Array.from(binary,c=>c.charCodeAt(0));const file=new File([bytes],`article-${articleId}.pdf`,{type:"application/pdf"});setPreview(URL.createObjectURL(file));onGenerated(file);setMessage("PDF generated. Review and submit the publication information to save it."+(result.warnings?.length?` Conversion notes: ${result.warnings.join("; ")}`:""));}catch(e){setError((e as Error).message);}finally{setBusy(false);}}
 return <section className="article-author-card"><h3>Generate publication PDF</h3><p>Choose a template and review the available information. Leave unknown fields blank.</p>{error&&<p className="message error" role="alert">{error}</p>}{message&&<p className="message" role="status">{message} {preview&&<a href={preview} target="_blank" rel="noopener noreferrer">Review generated PDF</a>}</p>}<label>PDF template<select value={selected} onChange={e=>setSelected(e.target.value)}><option value="">Select a template</option>{templates.map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select></label>{selected&&<><div className="fields">{Object.entries(labels).map(([key,label])=><label key={key} className={(key==="abstract"||key==="journal_description")?"wide":undefined}>{label}{(key==="abstract"||key==="journal_description")?<textarea value={fields[key]??""} onChange={e=>setFields({...fields,[key]:e.target.value})}/>:<input value={fields[key]??""} onChange={e=>setFields({...fields,[key]:e.target.value})}/>}</label>)}</div><button type="button" disabled={busy} onClick={()=>void generate()}>{busy?"Generating…":"Generate PDF"}</button></>}</section>;
}



