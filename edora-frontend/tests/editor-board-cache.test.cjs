const test=require("node:test"),assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
const script=fs.readFileSync("../edora-backend/app/static/journal-info.js","utf8");
function el(tag,text=""){return {tag,textContent:text,children:[],appendChild(child){this.children.push(child);},replaceChildren(...children){this.children=children;}};}
function nodes(root){return [root,...root.children.flatMap(nodes)];}
test("exported Editor Board loads names, official email, institution and country safely",async()=>{
 const root=el("section");const storage=new Map();
 vm.runInNewContext(script,{window:{JOURNALSETU_JOURNAL:{api_origin:"https://portal.example.com",editor_code:"ab12cd34",journal_slug:"research"}},document:{querySelectorAll:selector=>selector==="[data-editor-board]"?[root]:[],createElement:tag=>el(tag)},URL,Date,Number,JSON,AbortSignal,Intl,localStorage:{getItem:key=>storage.get(key)||null,setItem:(key,value)=>storage.set(key,value),removeItem:key=>storage.delete(key)},fetch:async()=>({ok:true,status:200,json:async()=>({editor_code:"ab12cd34",journal_slug:"research",editor_email:"owner@example.com",journal_info:{editorial_board:[{first_name:"Test",last_name:"Chief",role:"Editor-in-Chief",official_email:"chief@example.com",institution:"University <safe>",country:"IN"}]}})})});
 await new Promise(setImmediate);const items=nodes(root);
 assert.ok(items.some(node=>node.textContent==="Editor Board"));assert.ok(items.some(node=>node.textContent==="Test Chief"));assert.ok(items.some(node=>node.textContent==="Institution: University <safe>"));assert.ok(items.some(node=>node.textContent==="Country: India"));assert.ok(items.some(node=>node.href==="mailto:chief%40example.com"));assert.equal(storage.size,1);
});
