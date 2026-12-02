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
  document.getElementById("balance").textContent=data.account_balance==null?"Not provided":money(data.account_balance);
  document.getElementById("expenses").textContent=money(data.total_expenses);
  const cats=data.expense_breakdown||[],max=Math.max(1,...cats.map(x=>x.amount));
  document.getElementById("breakdown").innerHTML=cats.length?cats.map(x=>`<div class="bar-row"><span>${esc(x.category)}</span><div class="bar-track"><i style="width:${Math.max(2,x.amount/max*100)}%"></i></div><b>${money(x.amount)}</b></div>`).join(""):'<p class="empty">No signed expense entries were returned. Check the original HCB ledger.</p>';
  const donations=data.recent_donations||[];
  document.getElementById("recent").innerHTML=donations.length?donations.map(x=>`<div class="recent-row"><span>${esc(x.memo)} · ${x.date?new Date(x.date).toLocaleDateString():"Date n/a"}</span><b>${money(x.amount)}</b></div>`).join(""):'<p class="empty">No completed donation entries found in the returned data.</p>';
  document.getElementById("updated").textContent=`Updated ${new Date(data.updated_at).toLocaleTimeString([],{hour:"numeric",minute:"2-digit"})}`;
  status.textContent="Connected to the HCB ledger";
 }catch(e){
  status.textContent="HCB connection unavailable";
  document.getElementById("raised").textContent="Unavailable";
  document.getElementById("remaining").textContent="Please check the public HCB ledger directly.";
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
 const items=[...track.children];
 const reduce=window.matchMedia("(prefers-reduced-motion: reduce)");
 const fill=()=>{
  if(!items.length||reduce.matches)return;
  track.replaceChildren(...items.map(node=>node.cloneNode(true)));
  let guard=0;
  while(track.scrollWidth<marquee.clientWidth&&guard<12){
   items.forEach(node=>track.appendChild(node.cloneNode(true)));
   guard++;
  }
  [...track.children].forEach(node=>track.appendChild(node.cloneNode(true)));
  [...track.children].forEach((node,index)=>{
   if(index<items.length)return;
   node.setAttribute("aria-hidden","true");
   node.querySelectorAll("img").forEach(img=>{img.alt="";});
  });
  const half=track.scrollWidth/2;
  track.style.animationDuration=`${Math.max(20,half/70)}s`;
 };
 if(document.readyState==="complete")fill();
 else window.addEventListener("load",fill);
 window.addEventListener("resize",fill);
}
