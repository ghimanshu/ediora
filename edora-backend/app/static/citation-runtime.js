/* Shared browser/React CSL renderer. See CITATION_LICENSE.txt for bundled sources. */
(function(root,factory){
  if(typeof module==="object"&&module.exports) module.exports=factory(require("citeproc"),require("../data/citation-styles.json"));
  else root.JournalSetuCitations=factory(root.CSL,root.JOURNALSETU_CITATION_STYLES);
}(typeof window!=="undefined"?window:globalThis,function(CSL,assets){
  "use strict";
  var styles=["ACM","ACS","APA","ABNT","Chicago","Harvard","IEEE","MLA","Turabian","Vancouver"];
  var cache=new Map();
  function formatCitation(metadata,style){
    style=style||"ACM";
    if(!assets.styles[style])throw new Error("Unknown citation format");
    if(!metadata||!metadata.title)return "Citation metadata is unavailable.";
    var key=style+JSON.stringify(metadata);
    if(cache.has(key))return cache.get(key);
    var item=JSON.parse(JSON.stringify(metadata));item.id=String(item.id||"article");
    var sys={retrieveLocale:function(lang){return assets.locales[lang]||assets.locales[lang.split("-")[0]==="pt"?"pt-BR":"en-US"];},retrieveItem:function(){return item;}};
    var engine=new CSL.Engine(sys,assets.styles[style].xml,style==="ABNT"?"pt-BR":style==="Harvard"?"en-GB":"en-US",true);engine.setOutputFormat("text");engine.updateItems([item.id]);
    var bibliography=engine.makeBibliography();
    var text=bibliography&&bibliography[1]&&bibliography[1][0]?bibliography[1][0].trim():"Citation metadata is unavailable.";
    if(cache.size>1000)cache.clear();cache.set(key,text);return text;
  }
  function createSelector(metadata){
    var container=document.createElement("div");container.className="citation-formats";
    var label=document.createElement("label");label.textContent="Citation format ";
    var select=document.createElement("select");select.setAttribute("aria-label","Citation format");
    styles.forEach(function(style){var option=document.createElement("option");option.value=style;option.textContent=style;select.appendChild(option);});select.value="ACM";
    var text=document.createElement("p");text.className="citation-text";text.setAttribute("aria-live","polite");
    function render(){try{text.textContent=formatCitation(metadata,select.value);}catch(_){text.textContent="Could not format this citation. Please check the article metadata.";}}
    select.addEventListener("change",render);label.appendChild(select);container.appendChild(label);container.appendChild(text);render();return container;
  }
  return {styles:styles,formatCitation:formatCitation,createSelector:createSelector};
}));
