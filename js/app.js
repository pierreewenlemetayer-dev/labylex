import {normalizeWord} from "./engine.js";
const $=id=>document.getElementById(id);
const home=$("home"),game=$("game"),result=$("result"),start=$("start");
const input=$("word-input"),feedback=$("feedback"),keyboard=$("keyboard");
const submit=$("submit"),finish=$("finish"),homeStatus=$("home-status");
const aboutDialog=$("about-dialog"),endDialog=$("finish-dialog"),leaveDialog=$("leave-dialog");
let worker=null,requestId=0,pending=null,ready=false,mode="home",current=null,finalResult=null,highlightTimer=null,feedbackTimer=null;
let foundCount=0,score=0,selectedCorrection=null;
const buttons=[];

function showScreen(name){
  mode=name;
  for(const [key,element] of [["home",home],["game",game],["result",result]])element.hidden=key!==name;
}
function drawBoard(element,letters,size){
  element.replaceChildren();element.style.setProperty("--n",size);
  element.dataset.size=String(size);element.setAttribute("role","img");
  const rows=Array.from({length:size},(_,i)=>letters.slice(i*size,(i+1)*size).split("").join(" "));
  element.setAttribute("aria-label",`Grille ${size} par ${size}. ${rows.map((r,i)=>`Ligne ${i+1} : ${r}`).join(". ")}`);
  for(const letter of letters){
    const cell=document.createElement("div");cell.className="cell";cell.setAttribute("aria-hidden","true");
    const span=document.createElement("span");span.className="letter";span.textContent=letter;
    cell.append(span);element.append(cell);
  }
}
function illuminate(element,path=[]){
  const cells=Array.from(element.children),size=Number(element.dataset.size);
  cells.forEach(cell=>{
    cell.classList.remove("selected","path-start");
    cell.querySelectorAll(".bridge").forEach(bridge=>bridge.remove());
  });
  for(const i of path)cells[i]?.classList.add("selected");
  if(path.length)cells[path[0]]?.classList.add("path-start");
  for(let k=1;k<path.length;k++){
    const a=path[k-1],b=path[k],lo=Math.min(a,b),diff=Math.abs(a-b);
    const bridge=document.createElement("span");
    bridge.className=`bridge ${diff===1?"right":"down"}`;
    bridge.setAttribute("aria-hidden","true");
    cells[lo]?.append(bridge);
  }
}
function homePreview(){
  // Same compact grid from session to session, with an original orthogonal LABYLEX path.
  const path=[0,1,2,6,10,14,15],letters=[..."LABTROYUSILNMDEX"];
  [..."LABYLEX"].forEach((letter,i)=>letters[path[i]]=letter);
  drawBoard($("home-board"),letters.join(""),4);
  illuminate($("home-board"),path);
}
function setFeedback(message="",kind=""){
  clearTimeout(feedbackTimer);
  feedback.textContent=message||(current?`Il y a au moins ${current.implanted} mots à trouver dans cette grille`:"");
  feedback.className=`feedback ${kind}`.trim();
  if(message)feedbackTimer=setTimeout(()=>{if(mode==="game")setFeedback();},kind==="good"?1200:3500);
}
function updateScore(){
  $("word-count").textContent=foundCount;
  $("score").textContent=score;
}
function enableGameControls(enabled){
  input.readOnly=!enabled;submit.disabled=!enabled;finish.disabled=!enabled;
  buttons.forEach(b=>b.disabled=!enabled);
}
function post(type,props={}){
  const id=++requestId;
  pending={id,type};worker.postMessage({id,type,...props});
}
function focusInput(){
  if(mode==="game"&&!endDialog.open&&!aboutDialog.open&&!leaveDialog.open) input.focus({preventScroll:true});
}
function initWorker(){
  if(worker)worker.terminate();
  ready=false;pending=null;start.disabled=true;start.textContent="Commencer";
  homeStatus.textContent="Chargement des mots…";
  try{
    worker=new Worker(new URL("./worker.js?v=20261221b",import.meta.url),{type:"module"});
    worker.onmessage=({data})=>onResponse(data);
    worker.onerror=()=>{
      worker?.terminate();ready=false;pending=null;
      if(mode!=="home"){
        clearTimeout(highlightTimer);clearTimeout(feedbackTimer);if(endDialog.open)endDialog.close();if(leaveDialog.open)leaveDialog.close();showScreen("home");
        onFailure("La partie a été interrompue. Réessaie pour commencer une nouvelle partie.");
      }else onFailure("Impossible de charger le jeu. Réessaie.");
    };
    post("init");
  }catch{onFailure("Impossible de démarrer le jeu. Réessaie.");}
}
function onFailure(message){
  pending=null;
  if(mode==="home"){
    ready=false;start.disabled=false;start.textContent="Réessayer";homeStatus.textContent=message;
  }else{
    setFeedback(message,"bad");enableGameControls(true);
  }
}
function onResponse(data){
  if(!pending||data.id!==pending.id)return;
  const type=pending.type;pending=null;
  if(data.type==="error"){
    if(type==="generate"){
      start.disabled=false;start.textContent="Commencer";homeStatus.textContent=data.message;
    }else onFailure(data.message);
    return;
  }
  if(data.type==="ready"){
    ready=true;start.disabled=false;start.textContent="Commencer";homeStatus.textContent="";
  }else if(data.type==="grid"){
    current={size:data.size,letters:data.letters,implanted:data.implanted};foundCount=score=0;updateScore();
    input.value="";setFeedback();drawBoard($("game-board"),current.letters,current.size);
    enableGameControls(true);showScreen("game");focusInput();
  }else if(data.type==="submission"){
    enableGameControls(true);
    if(data.status==="accepted"){
      foundCount=data.count;score=data.score;updateScore();
      input.value="";setFeedback(`✓  +${data.points} ${data.points===1?"point":"points"}`,"good");
      clearTimeout(highlightTimer);illuminate($("game-board"),data.path);
      highlightTimer=setTimeout(()=>illuminate($("game-board")),1200);
    }else{
      const messages={short:"4 lettres au minimum.",duplicate:"Mot déjà trouvé.",invalid:"Ce mot n’est pas présent dans la grille ou absent du dictionnaire utilisé.",ended:"La partie est terminée."};
      setFeedback(messages[data.status]||"Mot non reconnu.",data.status==="invalid"||data.status==="short"?"bad":"");
      input.select();
    }
    focusInput();
  }else if(data.type==="result"){
    renderResult(data);
  }
}
function begin(){
  if(!ready){initWorker();return;}
  if(pending)return;
  const size=Number(document.querySelector('input[name="size"]:checked').value);
  start.disabled=true;start.textContent="Préparation…";homeStatus.textContent="";
  post("generate",{size});
}
function replaceInput(text,backspace=false){
  if(mode!=="game"||pending)return;
  focusInput();
  let a=input.selectionStart??input.value.length,b=input.selectionEnd??a;
  if(backspace&&a===b&&a>0)a--;
  if(!backspace&&input.value.length-(b-a)+text.length>64)return;
  input.setRangeText(text,a,b,"end");setFeedback();
}
function buildKeyboard(){
  for(const row of ["AZERTYUIOP","QSDFGHJKLM","WXCVBN"]){
    const el=document.createElement("div");el.className="key-row";
    for(const c of row){
      const b=document.createElement("button");b.type="button";b.textContent=c;b.dataset.key=c;
      b.addEventListener("pointerdown",e=>e.preventDefault());
      b.addEventListener("click",()=>replaceInput(c));buttons.push(b);el.append(b);
    }
    if(row==="WXCVBN"){
      const b=document.createElement("button");b.type="button";b.textContent="⌫";b.className="wide";b.setAttribute("aria-label","Effacer la dernière lettre");
      b.addEventListener("pointerdown",e=>e.preventDefault());
      b.addEventListener("click",()=>replaceInput("",true));buttons.push(b);el.append(b);
    }
    keyboard.append(el);
  }
}
function validate(){
  if(mode!=="game"||pending)return;
  const word=normalizeWord(input.value.trim());
  if(!word){setFeedback("Saisis un mot.");focusInput();return;}
  if(word.length<4){setFeedback("4 lettres au minimum.","bad");focusInput();return;}
  // Keep the text visible until the worker has checked it.
  enableGameControls(false);
  post("submit",{word});
}
function renderResult(data){
  clearTimeout(highlightTimer);clearTimeout(feedbackTimer);if(leaveDialog.open)leaveDialog.close();finalResult=data;selectedCorrection=null;
  $("final-count").textContent=data.count;$("final-score").textContent=data.score;
  $("copy-status").textContent="";
  drawBoard($("result-board"),current.letters,current.size);
  const list=$("correction-list");list.replaceChildren();
  for(const item of data.correction){
    const b=document.createElement("button");b.type="button";b.className=`correction-word ${item.found?"found":""}`.trim();
    b.setAttribute("aria-pressed","false");
    b.setAttribute("aria-label",`${item.word}, ${item.points} lettres${item.found?", trouvé":""}. Afficher le chemin.`);
    const word=document.createElement("span");word.className="word-label";
    if(item.found){const tick=document.createElement("span");tick.textContent="✓";tick.setAttribute("aria-hidden","true");word.append(tick);}
    const name=document.createElement("span");name.textContent=item.word;word.append(name);
    const length=document.createElement("span");length.className="word-length";length.textContent=`${item.points} lettres`;
    b.append(word,length);
    b.addEventListener("click",()=>{
      const toggle=selectedCorrection===b;
      list.querySelectorAll("button").forEach(x=>x.setAttribute("aria-pressed","false"));
      selectedCorrection=toggle?null:b;
      b.setAttribute("aria-pressed",String(!toggle));
      illuminate($("result-board"),toggle?[]:item.path);
    });
    list.append(b);
  }
  showScreen("result");window.scrollTo(0,0);
}
function resetHome(){
  clearTimeout(highlightTimer);clearTimeout(feedbackTimer);pending=null;current=null;finalResult=null;
  start.textContent="Commencer";start.disabled=!ready;homeStatus.textContent="";
  showScreen("home");window.scrollTo(0,0);
  start.focus({preventScroll:true});
}
async function copyResult(){
  if(!finalResult)return;
  const {size,count,score}=finalResult;
  const text=`Labylex\nGrille : ${size} × ${size}\nMots trouvés : ${count}\nScore : ${score} points`;
  try{
    if(!navigator.clipboard?.writeText)throw Error("clipboard");
    await navigator.clipboard.writeText(text);
    $("copy-status").textContent="Résultat copié.";
  }catch{
    $("copy-text").value=text;$("copy-dialog").showModal();$("copy-text").select();
  }
}
start.addEventListener("click",begin);
$("word-form").addEventListener("submit",e=>{e.preventDefault();validate();});
input.addEventListener("input",()=>setFeedback());
finish.addEventListener("click",()=>{if(mode==="game"&&!pending)endDialog.showModal();});
$("continue-game").addEventListener("click",()=>endDialog.close());
endDialog.addEventListener("close",focusInput);
$("confirm-finish").addEventListener("click",()=>{
  endDialog.close();enableGameControls(false);post("finish");
});
$("new-game").addEventListener("click",resetHome);
$("home-link").addEventListener("click",event=>{
  // A modified click keeps the normal browser behavior (open in a new tab).
  if(event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
  event.preventDefault();
  if(mode==="game"){
    if(!pending||pending.type==="submit")leaveDialog.showModal();
  }else if(mode==="result")resetHome();
});
$("cancel-leave").addEventListener("click",()=>leaveDialog.close());
leaveDialog.addEventListener("close",focusInput);
$("confirm-leave").addEventListener("click",()=>{
  resetHome();leaveDialog.close();start.focus({preventScroll:true});
});
$("copy-result").addEventListener("click",copyResult);
$("about").addEventListener("click",()=>aboutDialog.showModal());
aboutDialog.addEventListener("click",event=>{
  if(event.target!==aboutDialog)return;
  const {left,right,top,bottom}=aboutDialog.getBoundingClientRect();
  if(event.clientX<left||event.clientX>right||event.clientY<top||event.clientY>bottom)aboutDialog.close();
});
aboutDialog.addEventListener("close",focusInput);
// Physical keyboard also works when a non-text element has focus.
document.addEventListener("keydown",e=>{
  if(mode!=="game"||pending||e.defaultPrevented||e.metaKey||e.ctrlKey||e.altKey||e.isComposing||
     aboutDialog.open||endDialog.open||leaveDialog.open||document.activeElement===input)return;
  if(/^\p{L}$/u.test(e.key)){e.preventDefault();replaceInput(normalizeWord(e.key));}
  else if(e.key==="Backspace"){e.preventDefault();replaceInput("",true);}
  else if(e.key==="Enter"&&!["BUTTON","A"].includes(document.activeElement?.tagName)){e.preventDefault();validate();}
});
homePreview();buildKeyboard();initWorker();
