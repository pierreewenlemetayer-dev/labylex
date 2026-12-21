import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
import {makeCorpus,normalizeWord,solve,qualityOf,generatePlayable,pathWord,validateImplants,GameSession,TARGETS,MIN_LEMMAS} from "../js/engine.js";
const json=p=>JSON.parse(readFileSync(new URL(p,import.meta.url),"utf8"));
const read=p=>readFileSync(new URL(p,import.meta.url));
const sha=buf=>createHash("sha256").update(buf).digest("hex");
const m=json("../data/runtime/manifest.json"),words=[],pedagogical=new Map();
for(const shard of m.shards){
  const buf=read("../data/runtime/"+shard.file);
  assert.equal(sha(buf),shard.sha256);
  const rows=buf.toString().trimEnd().split("\n");
  assert.equal(rows.length,shard.rows);
  for(const row of rows){const [w,l]=row.split("\t");words.push(w);if(l)pedagogical.set(w,l);}
}
for(const p of [m.longPool,m.shortPool])assert.equal(sha(read("../data/runtime/"+p.file)),p.sha256);
const corpus=makeCorpus(words,pedagogical,json("../data/implant-pool.json"),json("../data/implant-pool-four.json"),m.weights);
assert.equal(corpus.valid.size,154419);
assert.equal(corpus.quality.size,28985);
function seeded(seed){return()=>{let t=seed+=0x6D2B79F5;t=Math.imul(t^t>>>15,t|1);t^=t+Math.imul(t^t>>>7,t|61);return((t^t>>>14)>>>0)/4294967296;}}

test("accents et chemins",()=>{
  assert.equal(normalizeWord("cœur"),"COEUR");assert.equal(normalizeWord("chantâmes"),"CHANTAMES");
  assert.equal(pathWord("ABCDEFGHIJKLMNOP",4,[0,1,5,6,10]),"ABFGK");
  for(const path of [[0,5],[3,4],[0,1,0],[-1],[16],[1,1.2],[]])assert.equal(pathWord("ABCDEFGHIJKLMNOP",4,path),null);
});

test("solution identique au moteur Python de référence : 12 grilles",()=>{
  for(const {grid,quality,wordsSha256} of json("./engine-fixtures.json")){
    validateImplants(grid,corpus,{strict:true});
    const solution=solve(grid.letters,grid.size,corpus);
    assert.equal(sha([...solution.found.keys()].sort().join("\n")),wordsSha256);
    const q=qualityOf(grid,corpus,solution);
    assert.equal(q.totalWords,quality.total_words);
    assert.equal(q.qualityLemmas,quality.common_lemmas);
    assert.equal(q.qualityWords,quality.common_words);
    assert.equal(q.qualityLongest,quality.common_longest);
    assert.equal(q.unused,quality.unused_cells);
    assert.equal(q.accepted,quality.accepted);
  }
});

test("barème par graphie, accents, répétitions, correction et fin",()=>{
  const grid={size:4,letters:"CHANARETXXXXXXXX",plants:[{word:"CHANTER",lemma:"CHANTER",path:[0,1,2,3,7,6,5]}]};
  const game=new GameSession(grid,{found:new Map([["CHANT",[0,1,2,3,7]],["CHANTER",[0,1,2,3,7,6,5]],["CHANTERA",[0,1,2,3,7,6,5,4]]])});
  assert.equal(game.submit("CHA").status,"short");
  assert.equal(game.submit("INVENTE").status,"invalid");
  assert.equal(game.submit("chant").score,5);
  assert.equal(game.submit("chanter").score,12);
  assert.equal(game.submit("chantéra").score,20);
  assert.equal(game.submit("CHANTERA").status,"duplicate");
  const result=game.finish();
  assert.equal(result.count,3);assert.equal(result.score,20);
  assert.deepEqual(result.correction,[{word:"CHANTER",path:[0,1,2,3,7,6,5],found:true,points:7}]);
  assert.equal(game.submit("CHANT").status,"ended");
});
test("100 grilles web acceptées, nombre exact et mots courts",()=>{
  for(const n of [4,5,6,7]){
    const rng=seeded(432+n);
    for(let i=0;i<25;i++){
      const {grid,solution,quality}=generatePlayable(n,corpus,rng);
      assert(quality.accepted);assert.equal(grid.plants.length,TARGETS[n]);
      assert(quality.qualityLemmas>=MIN_LEMMAS[n]);assert(quality.qualityLongest>=7);
      assert(quality.unused<=n*n*.25);
      assert(grid.plants.filter(p=>p.word.length===4).length<=(n<=5?1:0));
      validateImplants(grid,corpus,{strict:true});
      const g=new GameSession(grid,solution);
      const word=grid.plants[0].word;
      assert.equal(g.submit(word).score,word.length);
      const result=g.finish();
      assert.equal(result.correction.length,TARGETS[n]);
      assert.equal(result.correction.filter(p=>p.found).length,1);
    }
  }
});
