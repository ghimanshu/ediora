export const ARTICLE_STAGES=["Submitted","Rejected","Accepted","Approved","Published"] as const;
export default function ArticleProgress({status}:{status:string}){
 return <ol className="article-progress" aria-label="Article workflow">{ARTICLE_STAGES.map(stage=><li key={stage} aria-current={stage===status?"step":undefined} data-current={stage===status} data-rejected={stage==="Rejected"}><span className="article-stage-dot" aria-hidden="true"/><strong>{stage}</strong><small>{({Submitted:"Awaiting editorial decision",Rejected:"Revision and resubmission",Accepted:"Awaiting APC confirmation",Approved:"Payment verified; DOI ready",Published:"Visible on journal website"} as Record<string,string>)[stage]}</small></li>)}</ol>;
}
