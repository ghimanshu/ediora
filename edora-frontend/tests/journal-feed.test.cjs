const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const script=fs.readFileSync("../edora-backend/app/static/journal-feed.js","utf8");
function node(tag,text=""){return {tag,textContent:text,children:[],appendChild(n){this.children.push(n);},replaceChildren(){this.children=[];},setAttribute(k,v){this[k]=v;},getAttribute(){return this.kind;},addEventListener(){}};}
function all(root){return [root,...root.children.flatMap(all)];}
async function run(kind,data){const root=node("section");root.kind=kind;let called;
 vm.runInNewContext(script,{window:{JOURNALSETU_JOURNAL:{api_origin:"https://portal.example.com",editor_code:"ab12cd34",journal_slug:"research",article_page:"article.html"},location:{search:"?article_id=8"}},document:{querySelectorAll:()=>[root],createElement:tag=>node(tag)},URL,URLSearchParams,AbortSignal,fetch:async(url,options)=>{called={url,options};return {ok:true,json:async()=>({editor_code:"ab12cd34",journal_slug:"research",...data})};}});
 await new Promise(setImmediate);return {nodes:all(root),called};}
const article={id:8,title:"Study <safe>",authors:["Author One","Author Two"],pages:"11-20",abstract:"Research abstract",how_to_cite:"Citation",article_url:"https://portal.example.com/api/journal/article-pdf?article_id=8",doi_url:"https://doi.org/10.1234/test"};
const issue={id:3,title:"Second issue",volume:"1",number:"2",articles:[article]};
test("export Current shows issue articles linking inside the downloaded journal",async()=>{const {nodes,called}=await run("current",{issue});assert.ok(nodes.some(n=>n.textContent==="Volume 1 Issue 2"));assert.ok(nodes.some(n=>n.href==="article.html?article_id=8"));assert.ok(nodes.some(n=>n.textContent==="Pages 11-20"));assert.equal(called.options.credentials,"omit");});
test("export Archives expands volume then issue then article",async()=>{const {nodes,called}=await run("archives",{volumes:[{id:1,title:"First volume",volume:"1",issues:[issue]}]});const groups=nodes.filter(n=>n.tag==="details"&&["journal-archive-volume","journal-archive-issue"].includes(n.className));assert.equal(groups.length,2);assert.ok(groups[0].children.includes(groups[1]));assert.ok(all(groups[1]).some(n=>n.href==="article.html?article_id=8"));assert.match(called.url,/archive-tree/);});
test("export article detail loads live metadata and opens PDF and DOI separately",async()=>{const {nodes,called}=await run("article",{article,issue});for(const text of [article.title,article.abstract])assert.ok(nodes.some(n=>n.textContent===text));for(const text of ["View PDF","DOI"]){const link=nodes.find(n=>n.textContent===text);assert.equal(link.target,"_blank");}assert.match(called.url,/article_id=8/);});
test("export detail rejects unsafe PDF URLs",async()=>{const {nodes}=await run("article",{article:{...article,article_url:"javascript:alert(1)"},issue});assert.ok(!nodes.some(n=>n.textContent==="View PDF"));});
