/** Labylex — browser port of the validated Python reference engine. */
export const TARGETS = Object.freeze({4:3,5:4,6:5,7:5});
export const MIN_LEMMAS = Object.freeze({4:10,5:16,6:20,7:24});
const VOWELS = "AEIOU", CONSONANTS = "BCDFGHJKLMNPQRSTVWXYZ";
const WORD_ATTEMPTS = 60, PATH_NODE_LIMIT = 20000;
export const normalizeWord = value => String(value).normalize("NFC").toUpperCase()
  .replaceAll("Œ","OE").replaceAll("Æ","AE").normalize("NFD").replace(/\p{M}/gu,"");

const adjacency = new Map();
export function neighbors(n) {
  if (!adjacency.has(n)) adjacency.set(n, Array.from({length:n*n},(_,i)=>
     [i-n,i+n,i%n?i-1:-1,i%n<n-1?i+1:-1].filter(j=>j>=0&&j<n*n)));
  return adjacency.get(n);
}
export function pathWord(letters,size,path) {
  if (letters.length!==size*size || !path.length || new Set(path).size!==path.length ||
      path.some(i=>!Number.isInteger(i)||i<0||i>=letters.length)) return null;
  const adj=neighbors(size);
  if (path.some((i,k)=>k&&!adj[path[k-1]].includes(i))) return null;
  return path.map(i=>letters[i]).join("");
}
function prefix(a,b) { let i=0; while(i<a.length&&i<b.length&&a[i]===b[i]) i++; return i; }

/** Compact typed-array trie, built from an alphabetically sorted word list.
 * Child index zero is the sentinel, root is node zero. */
export class Trie {
  constructor(words) {
    this.words=words;
    let count=1, prev="";
    for(const word of words) {count+=word.length-prefix(prev,word);prev=word;}
    this.first=new Uint32Array(count);
    this.next=new Uint32Array(count);
    this.code=new Uint8Array(count);
    this.end=new Uint32Array(count);
    const stack=[0]; let id=1; prev="";
    for(let w=0;w<words.length;w++){
      const word=words[w], common=prefix(prev,word);
      stack.length=common+1;
      for(let i=common;i<word.length;i++){
        const parent=stack[i], child=id++;
        this.code[child]=word.charCodeAt(i)-64;
        this.next[child]=this.first[parent];
        this.first[parent]=child;stack.push(child);
      }
      this.end[stack.at(-1)]=w+1;
      prev=word;
    }
  }
  child(node,code){
    for(let c=this.first[node];c;c=this.next[c]) if(this.code[c]===code)return c;
    return 0;
  }
}
export function makeCorpus(words, quality, longPool, shortPool, weights) {
  const valid=new Set(words);
  if(valid.size!==words.length || words.some((w,i)=>!(/^[A-Z]{4,49}$/.test(w))||(i>0&&words[i-1]>=w)))
    throw Error("Lexique invalide ou non trié");
  if([...quality].some(([w,l])=>!valid.has(w)||!(/^[A-Z]+$/.test(l))))throw Error("Corpus pédagogique invalide");
  const check=(pool,min,max)=>new Set(pool).size===pool.length&&pool.every(w=>quality.has(w)&&w.length>=min&&w.length<=max);
  if(!check(longPool,5,8)||!check(shortPool,4,4))throw Error("Liste d’implants invalide");
  if([...VOWELS+CONSONANTS].some(c=>!Number.isFinite(weights[c])||weights[c]<=0))throw Error("Pondération invalide");
  return {valid,quality,longPool,shortPool,longSet:new Set(longPool),shortSet:new Set(shortPool),weights,trie:new Trie(words)};
}

export function solve(letters,size,corpus) {
  if(letters.length!==size*size)throw Error("Grille invalide");
  const trie=corpus.trie, adj=neighbors(size), codes=Uint8Array.from(letters,c=>c.charCodeAt(0)-64);
  const visiting=new Uint8Array(size*size), used=new Uint8Array(size*size), safeUsed=new Uint8Array(size*size);
  const path=[], found=new Map();
  function dfs(i,node){
    const child=trie.child(node,codes[i]); if(!child)return;
    visiting[i]=1;path.push(i);
    const terminal=trie.end[child];
    if(terminal){
      const word=trie.words[terminal-1];
      if(!found.has(word))found.set(word,path.slice());
      const safe=corpus.quality.has(word);
      for(const j of path){used[j]=1;if(safe)safeUsed[j]=1;}
    }
    for(const j of adj[i])if(!visiting[j])dfs(j,child);
    path.pop();visiting[i]=0;
  }
  for(let i=0;i<letters.length;i++)dfs(i,0);
  return {found,used,safeUsed};
}
function shuffle(a,rng){
  for(let i=a.length-1;i>0;i--){const j=Math.floor(rng()*(i+1));[a[i],a[j]]=[a[j],a[i]];}
  return a;
}
function choose(a,rng){return a[Math.floor(rng()*a.length)];}
function pickWeighted(chars,weights,rng){
  let r=rng()*[...chars].reduce((s,c)=>s+weights[c],0);
  for(const c of chars){r-=weights[c];if(r<0)return c;}
  return chars.at(-1);
}
// Python round uses ties-to-even. No half-integer occurs for these sizes,
// nevertheless use the same integer convention for clarity.
function rounded(x){const lo=Math.floor(x), d=x-lo;return d===.5?(lo%2?lo+1:lo):Math.round(x);}
export function place(word,board,size,rng,limit=PATH_NODE_LIMIT){
  const adj=neighbors(size), visited=new Uint8Array(size*size), path=[];
  let nodes=0;
  function walk(adds){
    if(++nodes>limit)return null;
    if(path.length===word.length)return adds?path.slice():null;
    const c=word[path.length];
    const opts=shuffle(path.length?[...adj[path.at(-1)]]:Array.from({length:board.length},(_,i)=>i),rng);
    for(const i of opts){
      if(visited[i] || (board[i]&&board[i]!==c))continue;
      visited[i]=1;path.push(i);
      const q=walk(adds||!board[i]);
      path.pop();visited[i]=0;
      if(q)return q;
      if(nodes>limit)break;
    }
    return null;
  }
  return walk(false);
}
export function validateImplants(grid,corpus,{strict=false}={}) {
  const n=grid.size;
  if(!TARGETS[n] || !(/^[A-Z]+$/.test(grid.letters)) || grid.letters.length!==n*n ||
    grid.plants.length>TARGETS[n] || (strict&&grid.plants.length!==TARGETS[n]))throw Error("Grille invalide");
  let shorts=0;
  const seen=new Set(), lemmas=new Set(), occupied=new Set();
  for(const p of grid.plants){
    const short=p.word.length===4;
    if(short) shorts++;
    if((short?(!corpus.shortSet.has(p.word)||n>5||shorts>1):!corpus.longSet.has(p.word)) ||
        p.lemma!==corpus.quality.get(p.word) || seen.has(p.word)||lemmas.has(p.lemma) ||
        pathWord(grid.letters,n,p.path)!==p.word || !p.path.some(i=>!occupied.has(i)))throw Error("Implant invalide");
    seen.add(p.word);lemmas.add(p.lemma);p.path.forEach(i=>occupied.add(i));
  }
}
export function makeCandidate(size,corpus,rng=Math.random){
  if(!TARGETS[size])throw Error("Format invalide");
  const board=Array(size*size).fill(""), plants=[],lemmas=new Set();
  let shortUsed=false;
  function tryPool(pool){
    for(let attempt=0;attempt<WORD_ATTEMPTS;attempt++){
      const word=choose(pool,rng),lemma=corpus.quality.get(word);
      if(lemmas.has(lemma))continue;
      const path=place(word,board,size,rng);
      if(!path)continue;
      path.forEach((i,k)=>board[i]=word[k]);
      plants.push({word,lemma,path});lemmas.add(lemma);
      if(word.length===4)shortUsed=true;
      return true;
    }
    return false;
  }
  for(let slot=0;slot<TARGETS[size];slot++){
    if(!tryPool(corpus.longPool)&&size<=5&&!shortUsed)tryPool(corpus.shortPool);
  }
  const empty=board.flatMap((c,i)=>c?[]:[i]);
  const lo=rounded(board.length*.35),hi=rounded(board.length*.45);
  const goal=lo+Math.floor(rng()*(hi-lo+1));
  const present=board.filter(c=>c&&VOWELS.includes(c)).length;
  const v=Math.max(0,Math.min(empty.length,goal-present)),fill=[];
  for(let j=0;j<empty.length;j++)fill.push(pickWeighted(j<v?VOWELS:CONSONANTS,corpus.weights,rng));
  shuffle(fill,rng);
  empty.forEach((i,j)=>board[i]=fill[j]);
  const grid={size,letters:board.join(""),plants};
  validateImplants(grid,corpus);
  return grid;
}
export function qualityOf(grid,corpus,solution=solve(grid.letters,grid.size,corpus)){
  const {found,used,safeUsed}=solution, n=grid.size;
  const lemmas=new Set();
  let longest=0,qualityWords=0;
  for(const word of found.keys()){
    const lemma=corpus.quality.get(word);
    if(lemma){lemmas.add(lemma);longest=Math.max(longest,word.length);qualityWords++;}
  }
  if(grid.plants.some(p=>!found.has(p.word)))throw Error("Implant introuvable");
  const unused=n*n-used.reduce((s,x)=>s+x,0);
  const lexical=lemmas.size>=MIN_LEMMAS[n]&&longest>=7&&unused<=n*n*.25;
  return {totalWords:found.size,qualityWords,qualityLemmas:lemmas.size,qualityLongest:longest,
    unused,unusedPedagogical:n*n-safeUsed.reduce((s,x)=>s+x,0),
    vowelCount:[...grid.letters].filter(c=>VOWELS.includes(c)).length,
    implanted:grid.plants.length,lexicallyAccepted:lexical,accepted:lexical&&grid.plants.length===TARGETS[n]};
}
export function generatePlayable(size,corpus,rng=Math.random,maxAttempts=200){
  if(!TARGETS[size]||!Number.isInteger(maxAttempts)||maxAttempts<1)throw Error("Paramètres invalides");
  for(let attempts=1;attempts<=maxAttempts;attempts++){
    const grid=makeCandidate(size,corpus,rng);
    if(grid.plants.length!==TARGETS[size])continue;
    const solution=solve(grid.letters,size,corpus),quality=qualityOf(grid,corpus,solution);
    if(quality.accepted){validateImplants(grid,corpus,{strict:true});return {grid,solution,quality,attempts};}
  }
  throw Error("Aucune grille ne convient. Réessaie.");
}

/** All discovered playable forms score by normalized spelling, never by lemma. */
export class GameSession {
  constructor(grid,solution){this.grid=grid;this.solution=solution;this.found=new Set();this.score=0;this.ended=false;}
  submit(raw){
    const word=normalizeWord(raw.trim());
    if(this.ended)return {status:"ended"};
    if(!/^[A-Z]+$/.test(word))return {status:"invalid"};
    if(word.length<4)return {status:"short"};
    if(this.found.has(word))return {status:"duplicate"};
    const path=this.solution.found.get(word);
    if(!path)return {status:"invalid"};
    this.found.add(word);this.score+=word.length;
    return {status:"accepted",word,path,points:word.length,score:this.score,count:this.found.size};
  }
  finish(){
    this.ended=true;
    const correction=this.grid.plants.map(p=>({word:p.word,path:p.path,found:this.found.has(p.word),points:p.word.length}))
      .sort((a,b)=>a.word.length-b.word.length||(a.word<b.word?-1:a.word>b.word?1:0));
    return {score:this.score,count:this.found.size,size:this.grid.size,correction};
  }
}
