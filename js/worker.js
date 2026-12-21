import {makeCorpus,generatePlayable,GameSession} from "./engine.js";
let corpusPromise=null,session=null;
const manifestURL=new URL("../data/runtime/manifest.json",import.meta.url);
async function checkedFile(url,hash){
  const res=await fetch(url);
  if(!res.ok)throw Error("Corpus indisponible");
  const buf=await res.arrayBuffer();
  if(globalThis.crypto?.subtle){
    const digest=await crypto.subtle.digest("SHA-256",buf);
    const actual=[...new Uint8Array(digest)].map(x=>x.toString(16).padStart(2,"0")).join("");
    if(actual!==hash)throw Error("Corpus incomplet. Actualise la page.");
  }
  return new TextDecoder().decode(buf);
}
async function load(){
  const response=await fetch(manifestURL);
  if(!response.ok)throw Error("Corpus indisponible");
  const m=await response.json();
  if(m.version!==1)throw Error("Version de corpus incompatible");
  const chunks=await Promise.all(m.shards.map(s=>checkedFile(new URL(s.file,manifestURL),s.sha256)));
  const words=[],quality=new Map();
  chunks.forEach((chunk,i)=>{
    const rows=chunk.trimEnd().split("\n");
    if(rows.length!==m.shards[i].rows)throw Error("Corpus incomplet");
    for(const row of rows){const [w,l]=row.split("\t");words.push(w);if(l)quality.set(w,l);}
  });
  const [long,short]=await Promise.all([m.longPool,m.shortPool].map(s=>checkedFile(new URL(s.file,manifestURL),s.sha256).then(JSON.parse)));
  if(words.length!==m.words||quality.size!==m.qualityWords||long.length!==m.longPool.count||short.length!==m.shortPool.count)
    throw Error("Corpus incomplet");
  return makeCorpus(words,quality,long,short,m.weights);
}
self.onmessage=async e=>{
  const {type,id,size,word}=e.data;
  try{
    if(type==="init"){
      if(!corpusPromise)corpusPromise=load();
      await corpusPromise;self.postMessage({type:"ready",id});
    }else if(type==="generate"){
      if(!corpusPromise)corpusPromise=load();
      const corpus=await corpusPromise;
      const {grid,solution}=generatePlayable(size,corpus);
      session=new GameSession(grid,solution);
      self.postMessage({type:"grid",id,size,letters:grid.letters,implanted:grid.plants.length});
    }else if(type==="submit"){
      if(!session)throw Error("Partie non démarrée");
      self.postMessage({type:"submission",id,...session.submit(String(word))});
    }else if(type==="finish"){
      if(!session)throw Error("Partie non démarrée");
      self.postMessage({type:"result",id,...session.finish()});
    }
  }catch(error){if(type==="init")corpusPromise=null;self.postMessage({type:"error",id,message:String(error?.message||"Erreur")});}
};
