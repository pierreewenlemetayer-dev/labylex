import {test} from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {makeCorpus,generatePlayable,pathWord} from "../daily/v1/engine.js";
import {day,random} from "../daily/v1/daily.js";
const json=p=>JSON.parse(readFileSync(p,"utf8"));
const base="daily/v1/data/",m=json(base+"runtime/manifest.json"),words=[],ped=new Map();
for(const s of m.shards)for(const row of readFileSync(base+"runtime/"+s.file,"utf8").trimEnd().split("\n")){
  const [w,l]=row.split("\t");words.push(w);if(l)ped.set(w,l);
}
const corpus=makeCorpus(words,ped,json(base+"implant-pool.json"),json(base+"implant-pool-four.json"),m.weights);
function grid(date){
  const rng=random("Labylex-v1:"+date),size=4+Math.floor(rng()*4);
  return generatePlayable(size,corpus,rng,2000);
}
test("Paris: passage à minuit en hiver et en été",()=>{
  assert.equal(day(Date.parse("2026-12-26T22:59:59Z")),"2026-12-26");
  assert.equal(day(Date.parse("2026-12-26T23:00:00Z")),"2026-12-27");
  assert.equal(day(Date.parse("2027-07-14T21:59:59Z")),"2027-07-14");
  assert.equal(day(Date.parse("2027-07-14T22:00:00Z")),"2027-07-15");
});
test("366 défis reproductibles, jouables, et sans implant hors corpus",()=>{
  const sizes=new Set(),grids=new Set();
  for(let i=0;i<366;i++){
    const date=new Date(Date.UTC(2026,11,26+i)).toISOString().slice(0,10);
    const {grid:g,quality}=grid(date);sizes.add(g.size);grids.add(g.letters);
    assert(quality.accepted);
    assert(g.plants.every(p=>corpus.quality.has(p.word)&&pathWord(g.letters,g.size,p.path)===p.word));
    if(i%30===0)assert.deepEqual(grid(date).grid,g);
  }
  assert.equal(sizes.size,4);assert.equal(grids.size,366);
});
