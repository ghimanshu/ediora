"use client";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import dynamic from "next/dynamic";
import {useRouter} from "next/navigation";
import {api} from "@/lib/api";
import JournalStatusControl from "@/components/JournalStatusControl";
import JournalStatusBadge from "@/components/JournalStatusBadge";
import { journalPublicationMissing, type Journal, type JournalInfo } from "@/lib/journals";
import TemplatePreview from "@/components/TemplatePreview";
import WorkflowChecklist from "@/components/WorkflowChecklist";
const loading = () => <div className="admin-panel journal-section-loading" role="status">Loading section…</div>;
const JournalInfoPanel = dynamic(() => import("@/components/JournalInfoPanel"), { loading });
const JournalPagesPanel = dynamic(() => import("@/components/JournalPagesPanel"), { loading });
const JournalDeployments = dynamic(() => import("@/components/JournalDeployments"), { loading });
const sections = [
  { id: "info", title: "Journal Info", description: "Name, level & frequency", icon: "info" },
  { id: "publishing", title: "Publishing Info", description: "Languages & policies", icon: "pages" },
  { id: "editors", title: "Editor Info", description: "Members, review & access", icon: "info" },
  { id: "template", title: "Journal Template", description: "Admin-managed design", icon: "template" },
  { id: "pages", title: "Journal Pages", description: "Content & page order", icon: "pages" },
  { id: "deployment", title: "Deployment", description: "Requests & saved versions", icon: "deployment" },
] as const;
type Section = typeof sections[number]["id"];
function SectionIcon({ icon }: { icon: string }) {
  return <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{icon === "info" ? <><circle cx="12" cy="12" r="9" /><path d="M12 11v6M12 7h.01" /></> : icon === "template" ? <><rect x="3" y="3" width="18" height="18" rx="2" /><path d="M3 9h18M9 9v12" /></> : icon === "pages" ? <><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M8 13h8M8 17h6" /></> : icon === "deployment" ? <><path d="M12 16V3m-5 5 5-5 5 5M4 15v5a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-5" /></> : <><rect x="2" y="3" width="20" height="14" rx="2" /><path d="M8 21h8M12 17v4" /></>}</svg>;
}
export default function JournalDetails({ journal, onChanged }: { journal: Journal; onChanged: (journal: Journal) => void }) {
  const router=useRouter();
  const [volumeCheck,setVolumeCheck]=useState<{count:number|null;error:boolean}>({count:null,error:false});
  const [accountCheck,setAccountCheck]=useState<{bank:boolean;apc:boolean}|null>(null);
  const [accountError,setAccountError]=useState(false);
  useEffect(()=>{let live=true;setVolumeCheck({count:null,error:false});setAccountCheck(null);setAccountError(false);
    api(`editor/volumes?journal_id=${journal.id}`).then((volumes:unknown[])=>{if(live)setVolumeCheck({count:volumes.length,error:false});}).catch(()=>{if(live)setVolumeCheck({count:null,error:true});});
    api("editor/account-settings").then((account:{bank_details:unknown;apc_configured:boolean})=>{if(live)setAccountCheck({bank:!!account.bank_details,apc:account.apc_configured===true});}).catch(()=>{if(live)setAccountError(true);});
    return()=>{live=false;};
  },[journal.id]);
  const [info,setInfo]=useState<JournalInfo>(journal.journal_info);
  const [infoSaving,setInfoSaving]=useState(false);
  const infoBaseline=useRef({id:journal.id,value:JSON.stringify(journal.journal_info)});
  useEffect(()=>{const value=JSON.stringify(journal.journal_info);if(infoBaseline.current.id!==journal.id||infoBaseline.current.value!==value){infoBaseline.current={id:journal.id,value};setInfo(journal.journal_info);}},[journal.id,journal.journal_info]);
  const [active, setActive] = useState<Section>("info");
  const [visited, setVisited] = useState<Set<Section>>(() => new Set(["info"]));
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);
  function open(section: Section) { setVisited(current => new Set([...current, section])); setActive(section); }
  function keyDown(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    let next = index;
    if (event.key === "ArrowRight") next = (index + 1) % sections.length;
    else if (event.key === "ArrowLeft") next = (index - 1 + sections.length) % sections.length;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = sections.length - 1;
    else return;
    event.preventDefault(); tabs.current[next]?.focus(); open(sections[next].id);
  }
  const missing=journalPublicationMissing(journal.journal_info);
  const dirty=JSON.stringify(info)!==JSON.stringify(journal.journal_info);
  const checks:[string,string[],Section][]=[
    ["Journal level",["Journal level"],"info"],
    ["Editorial board",["Editorial board","Editors from at least two countries"],"editors"],
    ["Publication frequency",["Frequency"],"info"],
    ["Language",["Language"],"publishing"],
    ["Review process",["Review process"],"editors"],
    ["Access",["Access"],"editors"],
    ["Copyright",["Copyright"],"publishing"],
  ];
  const steps=checks.map(([label,keys,section])=>({label,done:!keys.some(key=>missing.includes(key)),detail:keys.filter(key=>missing.includes(key)).join(", ")||undefined,onOpen:()=>open(section)}));
  steps.push({label:"Set up at least one volume",done:volumeCheck.count!==null&&volumeCheck.count>0,detail:volumeCheck.error?"Unable to check volumes; open Volumes to verify.":volumeCheck.count===null?"Checking saved volumes?":volumeCheck.count>0?undefined:"Create a volume for this journal.",onOpen:()=>router.push("/dashboard/volumes")});
  steps.push({label:"Set up bank details",done:accountCheck?.bank===true,detail:accountError?"Unable to check profile settings.":accountCheck===null?"Checking profile settings?":accountCheck.bank?undefined:"Add bank details in your profile.",onOpen:()=>router.push("/dashboard/profile")});
  steps.push({label:"Set up publication charges",done:accountCheck?.apc===true,detail:accountError?"Unable to check profile settings.":accountCheck===null?"Checking profile settings?":accountCheck.apc?undefined:"Save the APC amount and currency in your profile; zero is allowed.",onOpen:()=>router.push("/dashboard/profile")});
  if(dirty)steps.push({label:"Save journal changes",done:false,detail:"Changes must be saved before publication.",onOpen:()=>open(active==="info"||active==="publishing"||active==="editors"?active:"info")});
  steps.push({label:"Publish journal",done:journal.status==="Published",detail:journal.status!=="Published"?"Use the publication control at the top of the page.":undefined,onOpen:()=>open("info")});
  return <div className="journal-manager"><div className="journal-manager-banner publication-state-header" data-published={journal.status==="Published"}><div className="journal-banner-info"><div className="journal-banner-title"><h2 title={journal.name}>{journal.name}</h2><JournalStatusBadge status={journal.status} /></div><p><span>{journal.pages.length} pages</span><span>Admin-managed template</span><span className="journal-banner-slug" title={journal.slug}>{journal.slug}</span></p></div><JournalStatusControl journal={journal} onChanged={onChanged} disabled={infoSaving} /></div><div className="journal-section-toolbar"><span>Manage your journal</span></div><div className="journal-section-navigation"><div className="journal-section-tabs" role="tablist" aria-label="Journal management sections">{sections.map((section, index) => <button ref={element => { tabs.current[index] = element; }} key={section.id} type="button" role="tab" disabled={infoSaving} id={`journal-tab-${section.id}`} aria-selected={active === section.id} aria-controls={`journal-panel-${section.id}`} tabIndex={active === section.id ? 0 : -1} onClick={() => open(section.id)} onKeyDown={event => keyDown(event, index)}><span className="journal-section-icon"><SectionIcon icon={section.icon} /></span><span><strong>{section.title}</strong></span>{section.id === "pages" && <span className="journal-tab-count">{journal.pages.length}</span>}</button>)}</div><a className="journal-preview-launch" href={journal.preview_path} target="_blank" rel="noopener noreferrer" aria-label="Preview journal website (opens in a new tab)"><span className="journal-section-icon"><SectionIcon icon="preview" /></span><span><strong>Preview journal</strong></span><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true"><path d="M14 3h7v7M10 14 21 3M21 14v5a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5" /></svg></a></div>
    <div className="workflow-with-sidebar"><div className="workflow-main">{sections.map(section => <div key={section.id} role="tabpanel" id={`journal-panel-${section.id}`} aria-labelledby={`journal-tab-${section.id}`} hidden={active !== section.id} tabIndex={0} className="journal-section-panel">{visited.has(section.id) && <>{(section.id === "info" || section.id === "publishing" || section.id === "editors") && <JournalInfoPanel journal={journal} onChanged={onChanged} section={section.id} info={info} onInfoChange={setInfo} busy={infoSaving} onBusyChange={setInfoSaving} />}{section.id === "template" && <section className="admin-panel"><div className="journal-panel-heading"><div><h2>{journal.template_name}</h2><p>{journal.template_description}</p></div></div><p className="template-help">Journal template changes are managed by an administrator. Contact an administrator to request a design change.</p><TemplatePreview layout={journal.template_layout} /></section>}{section.id === "pages" && <JournalPagesPanel journal={journal} onChanged={onChanged} />}{section.id === "deployment" && <JournalDeployments journalId={journal.id} journal={journal} />}</>}</div>)}</div><WorkflowChecklist title="Journal publication checklist" steps={steps}/></div>
  </div>;
}
