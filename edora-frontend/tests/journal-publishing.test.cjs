const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const ts=require("typescript");
const vm=require("node:vm");
const moduleFile={exports:{}};
const code=ts.transpileModule(fs.readFileSync("src/lib/journals.ts","utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS}}).outputText;
vm.runInNewContext(code,{module:moduleFile,exports:moduleFile.exports,require:()=>({})});
const missing=moduleFile.exports.journalPublicationMissing;
const complete={journal_level:"International",editorial_board:[{role:"Editor-in-Chief",first_name:"Test",last_name:"Chief",official_email:"chief@example.com",institution:"University",country:"IN",name:"Test Chief",email:"chief@example.com",phone:""},{role:"Associate Editor",first_name:"Test",last_name:"Editor",official_email:"editor@example.com",institution:"University",country:"GB",name:"Test Editor",email:"editor@example.com",phone:""}],frequency:"Quarterly",languages:["English","Hindi"],review_process:"Double Blind",access:"Gold",copyright:"CC-BY 4.0"};
test("journal publication checklist requires every publishing field",()=>{assert.equal(missing({}).length,7);assert.equal(missing(complete).length,0);for(const field of ["journal_level","editorial_board","frequency","languages","review_process","access","copyright"]){const info={...complete};delete info[field];assert.ok(missing(info).length>0,field);}});
test("publication checklist allows optional phones and rejects incomplete members",()=>{assert.equal(missing(complete).length,0);assert.ok(missing({...complete,editorial_board:[{name:"",email:"chief@example.com"}]}).includes("Editorial board"));});

test("international board must represent two distinct countries",()=>{assert.ok(missing({...complete,editorial_board:complete.editorial_board.map(member=>({...member,country:"IN"}))}).includes("Editors from at least two countries"));});
