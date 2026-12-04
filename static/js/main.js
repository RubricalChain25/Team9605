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
document.getElementById("year").textContent=new Date().getFullYear();
refreshFinance();setInterval(refreshFinance,5*60*1000);

const marquee=document.querySelector(".card-marquee");
if(marquee){
 const track=marquee.querySelector(".card-track");
 const source=track.querySelector(".card-set");
 const reduce=window.matchMedia("(prefers-reduced-motion: reduce)");
 const fill=()=>{
  if(!source)return;
  const base=source.cloneNode(true);
  track.replaceChildren(base);
  track.style.animation="none";
  if(reduce.matches)return;
  const row=base.querySelector(".card-row");
  const card=row&&row.querySelector("img");
  const cardWidth=card?card.offsetWidth:0;
  // A second copy keeps the loop seamless. Skip it when it would share the screen with the first.
  if(!row||row.scrollWidth<marquee.clientWidth+cardWidth)return;
  const copy=base.cloneNode(true);
  copy.setAttribute("aria-hidden","true");
  copy.querySelectorAll("img").forEach(img=>{img.alt="";});
  track.appendChild(copy);
  track.style.animation="";
  track.style.animationDuration=`${Math.max(20,track.scrollWidth/2/70)}s`;
 };
 marquee.addEventListener("contextmenu",event=>event.preventDefault());
 marquee.addEventListener("dragstart",event=>event.preventDefault());
 if(document.readyState==="complete")fill();
 else window.addEventListener("load",fill);
 window.addEventListener("resize",fill);
}
