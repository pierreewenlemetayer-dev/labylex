import {makeCorpus,generatePlayable,GameSession} from "./engine.js";
import * as dailyEngine from "../daily/v1/engine.js";
import {random} from "../daily/v1/daily.js";
let corpusPromise=null,dailyCorpusPromise=null,session=null;
const manifestURL=new URL("../data/runtime/manifest.json",import.meta.url);
const dailyManifestURL=new URL("../daily/v1/data/runtime/manifest.json",import.meta.url);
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
async function load(manifestURL,buildCorpus){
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
  return buildCorpus(words,quality,long,short,m.weights);
}
self.onmessage=async e=>{
  const {type,id,size,word,date,restore=[]}=e.data;
  try{
    if(type==="init"){
      if(!corpusPromise)corpusPromise=load(manifestURL,makeCorpus);
      await corpusPromise;self.postMessage({type:"ready",id});
    }else if(type==="generate"){
      if(!corpusPromise)corpusPromise=load(manifestURL,makeCorpus);
      let grid,solution;
      if(date){
        if(!/^\d{4}-\d{2}-\d{2}$/.test(date))throw Error("Date invalide");
        if(!dailyCorpusPromise)dailyCorpusPromise=load(dailyManifestURL,dailyEngine.makeCorpus).catch(e=>{dailyCorpusPromise=null;throw e;});
        const corpus=await dailyCorpusPromise,rng=random("Labylex-v1:"+date);
        const dailySize=4+Math.floor(rng()*4);
        ({grid,solution}=dailyEngine.generatePlayable(dailySize,corpus,rng,2000));
        session=new dailyEngine.GameSession(grid,solution);
      }else{
        ({grid,solution}=generatePlayable(size,await corpusPromise));
        session=new GameSession(grid,solution);
      }
      if(!Array.isArray(restore))throw Error("Sauvegarde invalide");
      for(const saved of restore)if(session.submit(saved).status!=="accepted")throw Error("Sauvegarde invalide");
      self.postMessage({type:"grid",id,size:grid.size,letters:grid.letters,implanted:grid.plants.length,count:session.found.size,score:session.score});
    }else if(type==="submit"){
      if(!session)throw Error("Partie non démarrée");
      self.postMessage({type:"submission",id,...session.submit(String(word))});
    }else if(type==="finish"){
      if(!session)throw Error("Partie non démarrée");
      self.postMessage({type:"result",id,...session.finish()});
    }
  }catch(error){if(type==="init")corpusPromise=null;self.postMessage({type:"error",id,message:String(error?.message||"Erreur")});}
};

