const money = n => new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",maximumFractionDigits:0}).format(Number(n||0));
const esc = s => String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#039;"}[c]));
async function refreshFinance(){
 const status=document.getElementById("status");
 try{
  const res=await fetch("/api/finances",{cache:"no-store"}),data=await res.json();
  if(!res.ok)throw new Error(data.error||"HCB data unavailable");
  document.getElementById("raised").textContent=money(data.total_donated);
  document.getElementById("goal").textContent=money(data.goal);
  document.getElementById("percent").textContent=`${data.percent}%`;
  document.getElementById("remaining").textContent=data.remaining>0?`${money(data.remaining)} to goal`:"Goal reached — thank you!";
  document.getElementById("progress").style.width=`${Math.min(data.percent,100)}%`;
  document.getElementById("donationCount").textContent=data.donation_count;
  document.getElementById("balance").textContent=data.account_balance==null?"—":money(data.account_balance);
  document.getElementById("expenses").textContent=money(data.total_expenses);
  const cats=data.expense_breakdown||[],max=Math.max(1,...cats.map(x=>x.amount));
  document.getElementById("breakdown").innerHTML=cats.length?cats.map(x=>`<div class="bar-row"><span>${esc(x.category)}</span><div class="bar-track"><i style="width:${Math.max(2,x.amount/max*100)}%"></i></div><b>${money(x.amount)}</b></div>`).join(""):'<p class="empty">No expenses recorded yet.</p>';
  const donations=data.recent_donations||[];
  document.getElementById("recent").innerHTML=donations.length?donations.map(x=>{const when=x.date?new Date(x.date).toLocaleDateString():"";return `<div class="recent-row"><span>${esc(x.memo)}${when?` · ${when}`:""}</span><b>${money(x.amount)}</b></div>`}).join(""):'<p class="empty">No donations recorded yet.</p>';
  document.getElementById("updated").textContent="";
  status.textContent=`Updated ${new Date(data.updated_at).toLocaleTimeString([],{hour:"numeric",minute:"2-digit"})}`;
 }catch(e){
  status.textContent="Numbers unavailable";
  document.getElementById("raised").textContent="Unavailable";
  document.getElementById("remaining").textContent="See the Hack Club Bank page.";
  document.getElementById("breakdown").innerHTML=`<p class="empty">${esc(e.message)}</p>`;
  document.getElementById("recent").innerHTML='<p class="empty">Recent activity cannot be loaded right now.</p>';
 }
}
const menu=document.getElementById("menu"),nav=document.getElementById("nav");
menu.addEventListener("click",()=>{const open=nav.classList.toggle("open");menu.setAttribute("aria-expanded",String(open));});
nav.querySelectorAll("a").forEach(a=>a.addEventListener("click",()=>{nav.classList.remove("open");menu.setAttribute("aria-expanded","false");}));
async function refreshRecord(){
 const grid=document.getElementById("record-grid");
 const empty=document.getElementById("record-empty");
 if(!grid)return;
 try{
  const res=await fetch("/api/record",{cache:"no-store"}),data=await res.json();
  if(!res.ok)throw new Error(data.error||"record unavailable");
  document.getElementById("qual-rate").textContent=data.qual.rate;
  document.getElementById("qual-record").textContent=data.qual.record;
  document.getElementById("playoff-rate").textContent=data.playoff.rate;
  document.getElementById("playoff-record").textContent=data.playoff.record;
  document.getElementById("overall-rate").textContent=data.overall.rate;
  document.getElementById("overall-record").textContent=data.overall.record;
  document.getElementById("event-count").textContent=data.events;
  document.getElementById("match-count").textContent=data.matches;
  document.getElementById("teams-seen").textContent=data.teams_seen;
  document.getElementById("streak").textContent=data.streak;
  document.getElementById("streak-label").textContent=Number(data.streak)===1?"Match":"Matches";
  grid.hidden=false;
  if(empty)empty.hidden=true;
 }catch(e){
  grid.hidden=true;
  if(empty)empty.hidden=false;
 }
}
document.getElementById("year").textContent=new Date().getFullYear();
refreshFinance();setInterval(refreshFinance,5*60*1000);
refreshRecord();

const catalogNode=document.getElementById("card-catalog");
const marquee=document.querySelector(".card-marquee");
if(catalogNode&&marquee){
 const catalog=JSON.parse(catalogNode.textContent||"[]");
 const rows=[...marquee.querySelectorAll(".card-row")];
 const reduce=window.matchMedia("(prefers-reduced-motion: reduce)");
 const speed=70;
 let cardW=120;
 let offset=0;
 let last=0;
 let running=false;
 let built=false;
 let resizeTimer=0;
 const shown=new Set();
 let deck=[];
 let discard=[];
 const shuffle=list=>{
  const copy=list.slice();
  for(let i=copy.length-1;i>0;i--){
   const j=Math.floor(Math.random()*(i+1));
   [copy[i],copy[j]]=[copy[j],copy[i]];
  }
  return copy;
 };
 const measure=()=>{
  const value=parseFloat(getComputedStyle(marquee).getPropertyValue("--card-w"));
  cardW=Number.isFinite(value)&&value>0?value:120;
 };
 const draw=()=>{
  while(true){
   if(!deck.length){
    deck=shuffle(discard.filter(card=>!shown.has(card.src)));
    discard=[];
   }
   if(!deck.length)return null;
   const card=deck.pop();
   if(shown.has(card.src))continue;
   shown.add(card.src);
   return card;
  }
 };
 const release=card=>{
  shown.delete(card.src);
  discard.push(card);
 };
 const unload=figure=>{
  const img=figure.querySelector("img");
  if(img){
   img.removeAttribute("src");
   img.alt="";
  }
  figure.remove();
 };
 const makeFigure=card=>{
  const figure=document.createElement("figure");
  const img=document.createElement("img");
  img.alt=card.alt;
  img.draggable=false;
  img.decoding="async";
  img.src=card.src;
  figure.appendChild(img);
  figure._card=card;
  return figure;
 };
 const paint=()=>{
  rows.forEach((row,index)=>{
   const shift=offset+(index===1?cardW/2:0);
   row.style.transform=`translate3d(${-shift}px,0,0)`;
  });
 };
 const rowCount=()=>{
  measure();
  const view=marquee.clientWidth||window.innerWidth;
  const minimum=Math.ceil(view/cardW)+1;
  const preferred=minimum+1;
  const fits=count=>count*3+1<=catalog.length;
  if(fits(preferred))return preferred;
  if(fits(minimum))return minimum;
  return Math.max(1,Math.floor((catalog.length-1)/3));
 };
 const clear=()=>{
  rows.forEach(row=>{
   [...row.children].forEach(figure=>{
    if(figure._card)release(figure._card);
    unload(figure);
   });
  });
  deck=[];
  discard=[];
  shown.clear();
  offset=0;
 };
 const build=()=>{
  clear();
  built=true;
  deck=shuffle(catalog);
  const count=rowCount();
  [count,count+1,count].forEach((total,index)=>{
   for(let i=0;i<total;i++){
    const card=draw();
    if(!card)break;
    rows[index].appendChild(makeFigure(card));
   }
  });
  paint();
 };
 const recycle=()=>{
  while(offset>=cardW){
   offset-=cardW;
   rows.forEach(row=>{
    const first=row.firstElementChild;
    if(!first||!first._card)return;
    release(first._card);
    unload(first);
    const card=draw();
    if(card)row.appendChild(makeFigure(card));
   });
  }
 };
 const frame=now=>{
  if(!running)return;
  if(!last)last=now;
  const dt=Math.min(0.05,(now-last)/1000);
  last=now;
  offset+=speed*dt;
  recycle();
  paint();
  requestAnimationFrame(frame);
 };
 const stop=()=>{
  running=false;
  last=0;
  clear();
  built=false;
 };
 const start=()=>{
  if(!catalog.length)return;
  build();
  if(reduce.matches||running)return;
  running=true;
  last=0;
  requestAnimationFrame(frame);
 };
 marquee.addEventListener("contextmenu",event=>event.preventDefault());
 marquee.addEventListener("dragstart",event=>event.preventDefault());
 window.addEventListener("resize",()=>{
  if(!built)return;
  clearTimeout(resizeTimer);
  resizeTimer=setTimeout(build,150);
 });
 const watch=new IntersectionObserver(entries=>{
  entries.forEach(entry=>{
   if(entry.isIntersecting)start();
   else stop();
  });
 },{rootMargin:"400px 0px"});
 watch.observe(marquee);
}
