(function(){
 "use strict";
 var config=window.JOURNALSETU_JOURNAL;
 function el(tag,text){var node=document.createElement(tag);if(text!=null)node.textContent=text;return node;}
 function content(html){
   var template=document.createElement("template");template.innerHTML=html;
   var allowed=["H1","H2","H3","P","STRONG","EM","U","S","UL","OL","LI","PRE","CODE","BLOCKQUOTE","BR","HR","A"];
   Array.from(template.content.querySelectorAll("*")).forEach(function(node){
     if(allowed.indexOf(node.tagName)<0){node.replaceWith(document.createTextNode(node.textContent));return;}
     Array.from(node.attributes).forEach(function(attr){if(node.tagName!=="A"||["href","title","target"].indexOf(attr.name)<0)node.removeAttribute(attr.name);});
     if(node.tagName==="A") {if(!/^(https?:\/\/|mailto:|tel:|\/(?!\/)|#)/i.test(node.getAttribute("href")||""))node.removeAttribute("href");node.setAttribute("rel","noopener noreferrer");}
   });return template.content;
 }
 document.querySelectorAll("[data-journal-announcements]").forEach(function(root){
   var status=el("p","Loading announcements..."),list=el("div"),retry=el("button","Retry");retry.type="button";retry.hidden=true;root.replaceChildren(status,list,retry);
   async function load(){retry.hidden=true;status.textContent="Loading announcements...";status.setAttribute("role","status");list.replaceChildren();try{
     if(!config||!config.editor_code||!config.journal_slug)throw Error("Missing journal configuration");
     var origin=new URL(config.api_origin);if(!/^https?:$/.test(origin.protocol))throw Error("Invalid API origin");
     var url=new URL("/api/journal/announcements",origin);url.searchParams.set("editor_code",config.editor_code);url.searchParams.set("journal_slug",config.journal_slug);
     var response=await fetch(url.href,{credentials:"omit",cache:"no-store",headers:{Accept:"application/json"},signal:AbortSignal.timeout(20000)}),data=await response.json();
     if(!response.ok)throw Error(typeof data.detail==="string"?data.detail:"Announcements unavailable");
     if(data.editor_code!==config.editor_code||data.journal_slug!==config.journal_slug||!Array.isArray(data.items))throw Error("Unexpected journal data");
     status.textContent=data.items.length?"":"No active announcements at this time.";
     data.items.forEach(function(item){var article=el("article");article.className="journal-announcement";article.appendChild(el("h2",item.title));article.appendChild(el("p",item.start_date+" - "+item.end_date));article.appendChild(content(item.content_html));list.appendChild(article);});
   }catch(error){status.setAttribute("role","alert");status.textContent="Could not load announcements. "+error.message;retry.hidden=false;}}
   retry.addEventListener("click",load);load();
 });
}());
