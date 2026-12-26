export const allowedTools=Object.freeze(['financials','changes','products','forecast','risk','knowledge','scenario']);
export function selectTools(raw){
 try{
  const obj=JSON.parse(raw);
  if(!Array.isArray(obj.tools))return [];
  return [...new Set(obj.tools.filter(t=>allowedTools.includes(t)))].slice(0,3);
 }catch{return []}
}
export function modelEvidence(sources){
 // Deliberately bounded model context. Full evidence stays in the main UI.
 return sources.slice(0,7).map(s=>({id:s.id,kind:s.kind,title:s.title.slice(0,130),text:s.text.slice(0,460)}));
}
export function validateNarrative(raw,sources){
 try{
  const obj=JSON.parse(raw), valid=new Set(sources.map(s=>s.id)), used=new Set();
  if(!Array.isArray(obj.insights)||obj.insights.length<1||obj.insights.length>4)return null;
  const clean=[];
  for(const x of obj.insights){
   if(!x||!valid.has(x.source)||used.has(x.source)||typeof x.text!=='string')return null;
   const text=x.text.trim();
   // The model cannot supply numeric assertions. All displayed figures come directly
   // from the backend's source cards. This is structural validation, not entailment.
   if(text.length<8||text.length>320||/[\p{N}\p{Sc}%<>{}\[\]]/u.test(text)||/\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion|lakh|crore|percent|double|triple|half|quarter|twice)\b/i.test(text))return null;
   used.add(x.source);clean.push({source:x.source,text});
  }
  return clean;
 }catch{return null}
}
