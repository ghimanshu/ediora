(function(){
 "use strict";
 function node(tag,text){var item=document.createElement(tag);if(text)item.textContent=text;return item;}
 function mount(root,config){
  if(root.dataset.submissionReady==="true")return;root.dataset.submissionReady="true";
  var form=node("form"),fields=node("fieldset"),grid=node("div"),authorsBox=node("div"),authors=[],busy=false,captchaId="";
  form.className="journal-submission-form";grid.className="submission-fields";
  form.appendChild(node("p","Submit your Word manuscript for editorial review. All authors receive an acknowledgement. Your submission starts with status Submitted."));
  function field(container,label,type,max,required){var wrapper=node("label",label),input=node(type==="textarea"?"textarea":"input");if(type!=="textarea")input.type=type;input.required=!!required;if(max)input.maxLength=max;wrapper.appendChild(input);container.appendChild(wrapper);return input;}
  var title=field(grid,"Article heading *","text",300,true);title.parentElement.className="submission-wide";
  var abstract=field(grid,"Abstract *","textarea",10000,true);abstract.parentElement.className="submission-wide";
  var keywords=field(grid,"Keywords * (comma separated)","text",3029,true);keywords.parentElement.className="submission-wide";
  authorsBox.className="submission-wide";grid.appendChild(authorsBox);
  function addAuthor(){if(authors.length>=50)return;var card=node("div"),heading=node("div"),row=node("div"),contact={};card.className="submission-author-card";heading.className="workflow-section-heading";heading.appendChild(node("strong","Author "+(authors.length+1)));var remove=node("button","Remove");remove.type="button";remove.className="secondary small";remove.addEventListener("click",function(){if(authors.length===1)return;authors=authors.filter(function(value){return value!==contact;});card.remove();});heading.appendChild(remove);card.appendChild(heading);row.className="submission-fields";contact.name=field(row,"Name *","text",120,true);contact.email=field(row,"Email *","email",254,true);contact.affiliation=field(row,"Affiliation","text",250,false);contact.phone=field(row,"Phone","tel",30,false);authors.push(contact);card.appendChild(row);authorsBox.appendChild(card);}
  addAuthor();var add=node("button","+ Add author");add.type="button";add.className="secondary small";add.addEventListener("click",addAuthor);grid.appendChild(add);
  var word=field(grid,"Word manuscript * (maximum 10 MB)","file",null,true);word.accept=".docx,application/vnd.openxmlformats-officedocument.wordprocessingml.document";word.parentElement.className="submission-wide";fields.appendChild(grid);
  var captchaBox=node("div"),image=node("img"),refresh=node("button","New code"),answerLabel=node("label","Enter the verification code *"),answer=node("input");captchaBox.className="submission-captcha";image.alt="CAPTCHA code: enter the characters shown.";image.width=190;image.height=55;refresh.type="button";refresh.className="secondary small";answer.required=true;answer.maxLength=12;answer.autocomplete="off";answerLabel.appendChild(answer);captchaBox.appendChild(image);captchaBox.appendChild(refresh);captchaBox.appendChild(answerLabel);fields.appendChild(captchaBox);
  var send=node("button","Save Article"),status=node("p");send.type="submit";send.disabled=true;fields.appendChild(send);form.appendChild(fields);status.setAttribute("aria-live","polite");status.className="submission-status";form.appendChild(status);root.appendChild(form);
  function endpoint(suffix){var url=new URL("/api/journal/submission"+suffix,config.api_origin||location.origin);url.searchParams.set("editor_code",config.editor_code);url.searchParams.set("journal_slug",config.journal_slug);return url.href;}
  async function responseData(response){var data;try{data=await response.json();}catch(_){throw Error("The service returned an invalid response. Please try again.");}if(!response.ok)throw Error(typeof data.detail==="string"?data.detail:"Check the form details and try again.");return data;}
  async function loadCaptcha(){refresh.disabled=true;send.disabled=true;answer.value="";try{var data=await responseData(await fetch(endpoint("/captcha"),{credentials:"omit",cache:"no-store",signal:AbortSignal.timeout(20000)}));captchaId=data.captcha_id;image.src=data.image;send.disabled=busy;}catch(error){status.textContent=error.message;status.setAttribute("role","alert");}finally{refresh.disabled=false;}}
  refresh.addEventListener("click",function(){if(!busy)loadCaptcha();});
  form.addEventListener("submit",async function(event){
   event.preventDefault();if(busy||!captchaId)return;
   var file=word.files&&word.files[0],keywordList=keywords.value.split(",").map(function(keyword){return keyword.trim();}).filter(Boolean);
   if(!file||!file.name.toLowerCase().endsWith(".docx")||file.size>10485760){status.textContent="Choose a Word .docx document up to 10 MB.";status.setAttribute("role","alert");return;}
   if(!abstract.value.trim()){status.textContent="Enter an abstract.";status.setAttribute("role","alert");return;}
   if(!keywordList.length||keywordList.length>30||keywordList.some(function(keyword){return keyword.length>100;})){status.textContent="Enter 1 to 30 keywords, each no more than 100 characters.";status.setAttribute("role","alert");return;}
   busy=true;fields.disabled=true;send.textContent="Saving...";status.textContent="";
   try{
    var bytes=new Uint8Array(await file.arrayBuffer()),parts=[];for(var i=0;i<bytes.length;i+=32768)parts.push(String.fromCharCode.apply(null,bytes.subarray(i,i+32768)));
    var payload={title:title.value,abstract:abstract.value.trim(),keywords:keywordList,author_details:authors.map(function(author){return{name:author.name.value,email:author.email.value,affiliation:author.affiliation.value,phone:author.phone.value};}),word_base64:btoa(parts.join("")),captcha_id:captchaId,captcha_answer:answer.value};
    var result=await responseData(await fetch(endpoint(""),{method:"POST",credentials:"omit",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload),signal:AbortSignal.timeout(40000)}));
    form.reset();authors=[];authorsBox.replaceChildren();addAuthor();status.setAttribute("role","status");status.textContent=result.message+" Reference: "+result.reference;
   }catch(error){status.setAttribute("role","alert");status.textContent=error.message;}
   finally{busy=false;fields.disabled=false;send.textContent="Save Article";await loadCaptcha();}
  });
  loadCaptcha();
 }
 window.JournalSetuSubmission={mount:mount};document.querySelectorAll("[data-journal-submission]").forEach(function(root){mount(root,window.JOURNALSETU_JOURNAL||{api_origin:location.origin,editor_code:root.dataset.editorCode,journal_slug:root.dataset.journalSlug});});
}());
