/** End-to-end test, Playwright and local Chromium are development-only tools. */
import {createRequire} from "node:module";
const {chromium}=createRequire(import.meta.url)("playwright");
import {createServer} from "node:http";
import {readFileSync,createReadStream,statSync,mkdirSync} from "node:fs";
import {resolve,extname,join} from "node:path";
import assert from "node:assert/strict";
import {makeCorpus,solve} from "../js/engine.js";
const root=resolve(".");
const mime={".html":"text/html; charset=utf-8",".css":"text/css; charset=utf-8",".js":"text/javascript; charset=utf-8",".json":"application/json",".txt":"text/plain; charset=utf-8",".ico":"image/x-icon"};
const server=createServer((req,res)=>{
  const relative=new URL(req.url,"http://localhost").pathname;
  const path=resolve(root,"."+ (relative==="/" ? "/index.html":relative));
  try{
    if(!path.startsWith(root+"/")||!statSync(path).isFile())throw Error();
    res.writeHead(200,{"Content-Type":mime[extname(path)]||"application/octet-stream"});
    createReadStream(path).pipe(res);
  }catch{res.writeHead(404);res.end("Not found");}
});
await new Promise(ok=>server.listen(0,"127.0.0.1",ok));
const origin=`http://127.0.0.1:${server.address().port}`;
const json=p=>JSON.parse(readFileSync(p,"utf8"));
const m=json("data/runtime/manifest.json"),words=[],ped=new Map();
for(const s of m.shards)for(const row of readFileSync("data/runtime/"+s.file,"utf8").trimEnd().split("\n")){
  const [w,l]=row.split("\t");words.push(w);if(l)ped.set(w,l);
}
const corpus=makeCorpus(words,ped,json("data/implant-pool.json"),json("data/implant-pool-four.json"),m.weights);
mkdirSync("/tmp/labylex-screens",{recursive:true});
const browser=await chromium.launch({...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{}),headless:true,args:["--no-sandbox","--disable-dev-shm-usage","--no-proxy-server"]});
const errors=[];
const context=await browser.newContext({viewport:{width:1366,height:900},permissions:["clipboard-read","clipboard-write"]});
function monitor(page){page.on("pageerror",error=>errors.push(String(error)));page.on("console",msg=>{if(msg.type()==="error")errors.push(msg.text());});}
async function ready(page){await page.goto(origin);await page.locator("#start:not([disabled])").waitFor({timeout:20000});assert.equal(await page.locator("#start").innerText(),"Commencer");}
async function start(page,n){await page.locator(`input[name=size][value="${n}"]`).check();await page.locator("#start").click();await page.locator("#game:not([hidden])").waitFor({timeout:20000});return (await page.locator("#game-board .letter").allTextContents()).join("");}
async function found(page,word,expectedScore,expectedCount,virtual=false){
  if(virtual){for(const c of word)await page.locator(`#keyboard [data-key="${c}"]`).click();}
  else await page.locator("#word-input").fill(word);
  await page.locator("#submit").click();
  await page.waitForFunction(s=>document.querySelector("#score").textContent===String(s),expectedScore);
  assert.equal(await page.locator("#word-count").innerText(),String(expectedCount));
}
try{
  const page=await context.newPage();monitor(page);await ready(page);
  const preview=await page.locator("#home-board .letter").allTextContents();
  assert.equal(preview.join(""),"LABTROYUSILNMDEX");
  const path=await page.locator("#home-board .cell").evaluateAll(cells=>cells.map((c,i)=>c.classList.contains("selected")?i:-1).filter(i=>i>=0));
  assert.deepEqual(path,[0,1,2,6,10,14,15]);
  assert.match(await page.locator("h1").evaluate(h=>getComputedStyle(h).fontFamily),/Fredoka/);
  const about=page.locator("#about-dialog");
  await page.locator("#about").click();
  assert(await about.isVisible());
  assert(!(await about.innerText()).includes("Corpus :"));
  assert(!(await about.innerText()).includes("À la fin, touche"));
  await about.locator("h2").click();
  assert(await about.isVisible());
  await page.mouse.click(10,10);
  assert(!(await about.isVisible()));
  await page.locator("#about").click();
  await about.getByRole("button",{name:"Fermer"}).click();
  assert(!(await about.isVisible()));
  await page.screenshot({path:"/tmp/labylex-screens/home-desktop.png"});
  const letters=await start(page,4);
  assert.equal(letters.length,16);
  const hint=n=>`Il y a au moins ${n} mots à trouver dans cette grille`;
  assert.equal(await page.locator("#feedback").innerText(),hint(3));
  await page.screenshot({path:"/tmp/labylex-screens/game-desktop.png"});
  const all=solve(letters,4,corpus).found;
  const selected=[...all.keys()].sort((a,b)=>a.length-b.length||a.localeCompare(b));
  const first=selected[0];
  await found(page,first,first.length,1,true);
  assert.equal(await page.locator("#game-board .selected").count(),first.length);
  await page.locator("#word-input").fill(first);await page.locator("#submit").click();
  await page.getByText("Mot déjà trouvé.",{exact:true}).waitFor();assert.equal(await page.locator("#score").innerText(),String(first.length));
  await page.locator("#word-input").fill("ZZZZZZZZ");await page.locator("#submit").click();
  await page.getByText("Ce mot n’est pas présent dans la grille ou absent du dictionnaire utilisé.",{exact:true}).waitFor();
  // Error disappears after a short delay, then the actual implanted-word count returns.
  await page.getByText(hint(3),{exact:true}).waitFor({timeout:6000});
  assert.equal(await page.locator("#word-count").innerText(),"1");
  let score=first.length,count=1;
  // Discover all solutions, including the implants, via the real form.
  for(const w of selected.slice(1)){
    score+=w.length;count++;await found(page,w,score,count);
  }
  await page.locator("#finish").click();await page.locator("#confirm-finish").click();
  await page.locator("#result:not([hidden])").waitFor();
  assert.equal(await page.locator("#final-score").innerText(),String(score));
  assert.equal(await page.locator("#correction-list button").count(),3);
  assert.equal(await page.locator("#correction-list button.found").count(),3);
  await page.locator("#correction-list button").first().click();
  assert(await page.locator("#result-board .selected").count()>=4);
  await page.locator("#copy-result").click();
  await page.getByText("Résultat copié.",{exact:true}).waitFor();
  const clip=await page.evaluate(()=>navigator.clipboard.readText());
  assert(clip.includes("Grille : 4 × 4")&&clip.includes(`Mots trouvés : ${count}`)&&clip.includes(`Score : ${score} points`));
  await page.screenshot({path:"/tmp/labylex-screens/result-desktop.png"});
  await page.locator("#home-link").click();
  assert(await page.locator("#home").isVisible());
  assert(!(await page.locator("#leave-dialog").isVisible()));
  // Leaving a live game requires confirmation, even with no points.
  const exitGrid=await start(page,4);
  await page.locator("#home-link").click();
  assert(await page.locator("#leave-dialog").isVisible());
  await page.locator("#cancel-leave").click();
  assert(await page.locator("#game").isVisible());
  assert.equal((await page.locator("#game-board .letter").allTextContents()).join(""),exitGrid);
  await found(page,[...solve(exitGrid,4,corpus).found.keys()][0],[...solve(exitGrid,4,corpus).found.keys()][0].length,1);
  await page.locator("#home-link").click();
  await page.locator("#cancel-leave").click();
  assert.equal(await page.locator("#word-count").innerText(),"1");
  await page.locator("#home-link").click();
  await page.locator("#confirm-leave").click();
  assert(await page.locator("#home").isVisible());
  await start(page,4);assert.equal(await page.locator("#word-count").innerText(),"0");
  assert.equal(await page.locator("#score").innerText(),"0");
  await page.locator("#home-link").click();await page.locator("#confirm-leave").click();
  // Mobile sizes; real on-screen keyboard, no horizontal overflow.
  const mobile=await browser.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:1});
  const phone=await mobile.newPage();monitor(phone);
  await ready(phone);await phone.screenshot({path:"/tmp/labylex-screens/home-mobile.png"});
  const dimensions=[];
  for(const n of [4,5,6,7]){
    const b=await start(phone,n);assert.equal(b.length,n*n);
    assert.equal(await phone.locator("#feedback").innerText(),hint(n===4?3:n===5?4:5));
    const word=[...solve(b,n,corpus).found.keys()][0];
    await found(phone,word,word.length,1,true);
    const layout=await phone.evaluate(()=>({screen:innerHeight,scrollWidth:document.documentElement.scrollWidth,width:innerWidth,keyboardBottom:document.querySelector("#keyboard").getBoundingClientRect().bottom,endBottom:document.querySelector("#finish").getBoundingClientRect().bottom}));
    assert(layout.scrollWidth<=layout.width+1);assert(layout.keyboardBottom<=layout.screen+1);
    dimensions.push({n,...layout});
    if(n===4||n===7)await phone.screenshot({path:`/tmp/labylex-screens/game-mobile-${n}.png`});
    await phone.locator("#finish").click();await phone.locator("#confirm-finish").click();
    await phone.locator("#result:not([hidden])").waitFor();
    assert.equal(await phone.locator("#correction-list button").count(),n===4?3:n===5?4:5);
    await phone.locator("#correction-list button").first().click();
    const pathLength=await phone.locator("#result-board .selected").count();
    assert(pathLength>=4);
    if(n===7)await phone.screenshot({path:"/tmp/labylex-screens/result-mobile.png",fullPage:true});
    await phone.locator("#new-game").click();
  }
  // Daily challenge: same date across independent browsers and time zones.
  const instant=new Date("2026-12-26T12:00:00Z");
  const paris=await browser.newContext({timezoneId:"Europe/Paris",permissions:["clipboard-read","clipboard-write"]});
  const west=await browser.newContext({timezoneId:"America/Los_Angeles"});
  const one=await paris.newPage(),two=await west.newPage();
  monitor(one);monitor(two);
  async function dailyStart(p){
    await p.locator("#mode-daily").click();
    await p.locator("#start").click();
    await p.locator("#game:not([hidden])").waitFor({timeout:30000});
    return (await p.locator("#game-board .letter").allTextContents()).join("");
  }
  await one.clock.install({time:instant});await two.clock.install({time:instant});
  await ready(one);await ready(two);
  const a=await dailyStart(one),b=await dailyStart(two);
  assert.equal(a,b);assert(await one.locator("#timer-stat").isVisible());
  const dailyWord=[...solve(a,Math.sqrt(a.length),corpus).found.keys()][0];
  await found(one,dailyWord,dailyWord.length,1);
  const deadline=await one.evaluate(()=>JSON.parse(localStorage.getItem("labylex-daily-v1:2026-12-26")).deadline);
  await one.clock.fastForward(120000);
  await one.reload();await one.locator("#start:not([disabled])").waitFor({timeout:20000});
  assert.equal(await dailyStart(one),a);
  assert.equal(await one.locator("#score").innerText(),String(dailyWord.length));
  assert.equal(await one.evaluate(()=>JSON.parse(localStorage.getItem("labylex-daily-v1:2026-12-26")).deadline),deadline);
  await one.clock.fastForward(600001);
  await one.locator("#result:not([hidden])").waitFor({timeout:20000});
  assert.equal(await one.locator("#final-score").innerText(),String(dailyWord.length));
  await one.locator("#copy-result").click();
  await one.getByText("Résultat copié.",{exact:true}).waitFor();
  assert((await one.evaluate(()=>navigator.clipboard.readText())).includes("Défi du 26/12/2026"));
  await one.locator("#new-game").click();
  assert.equal(await one.locator("#start").innerText(),"Voir le résultat");
  await one.locator("#start").click();await one.locator("#result:not([hidden])").waitFor();
  assert.equal(await one.locator("#final-score").innerText(),String(dailyWord.length));
  await paris.close();await west.close();
  assert.deepEqual(errors,[]);
  console.log("Desktop and mobile flows verified. Responsive dimensions:",JSON.stringify(dimensions));
  await mobile.close();
}catch(error){console.error(errors);throw error;}
finally{await browser.close();server.close();}

