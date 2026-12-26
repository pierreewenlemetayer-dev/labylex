// Challenge v1: Paris civil date and deterministic, engine-independent PRNG.
// Never change this version's data or random sequence.
const formatter=new Intl.DateTimeFormat("en-CA",{timeZone:"Europe/Paris",year:"numeric",month:"2-digit",day:"2-digit"});
export function day(now=Date.now()){
  const p=Object.fromEntries(formatter.formatToParts(new Date(now)).map(x=>[x.type,x.value]));
  return `${p.year}-${p.month}-${p.day}`;
}
export const displayDate=d=>d.split("-").reverse().join("/");
export const dayNumber=d=>Math.floor(Date.parse(d+"T00:00:00Z")/86400000);
export function random(seed){
  let h=2166136261;
  for(const c of String(seed)){h=Math.imul(h^c.charCodeAt(0),16777619)>>>0;}
  return ()=>{h=(h+0x6D2B79F5)>>>0;let t=h;t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return ((t^(t>>>14))>>>0)/4294967296;};
}
export function localAvailable(){
  try{const k="daily-storage-probe";localStorage.setItem(k,"1");localStorage.removeItem(k);return true;}catch{return false;}
}
export function read(key){const value=localStorage.getItem(key);return value===null?null:JSON.parse(value);}
export function records(prefix){
  try{return Object.keys(localStorage).filter(k=>k.startsWith(prefix)).map(k=>read(k)).filter(x=>x?.status==="finished").sort((a,b)=>a.date.localeCompare(b.date));}catch{return [];}
}
