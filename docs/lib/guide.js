/* The welcome and the plain-language notes, the same on both maps. Each page says how to answer a question on its own map
   (act); the questions, the notes and the city's terms in everyday words live here.                                      */
import {esc} from './atlas.js?v=7906a49a';

export const NOTES={
  near:{title:'What’s near this address',see:'The ring reaches one mile from the spot you picked. Each dot is something filed with the city.',read:'Click a dot to see what it is and when the hearing is. If the date is still ahead, you can speak at it or write in.',mind:'A permit means building is allowed. It doesn’t mean work has started.'},
  lot:{title:'One piece of property',see:'The outlined shape is the lot at the address you picked. The panel shows its size, its zoning and what the county says it’s worth.',read:'Press “What the zoning allows” to see how big a building could be here, and which kinds are allowed.',mind:'It’s a first look, not an official answer from the city.'},
  dots:{title:'Filings and permits',see:'Each dot is something somebody has asked the city for. Blue ones are proposals that go to a public hearing. Rust-colored ones are permits for new buildings.',read:'Click a dot to see what it is. If the hearing date is still ahead, you can speak at it or write in.',mind:'A permit means building is allowed. It doesn’t mean work has started.'},
  projects:{title:'Major projects',see:'The big ones, picked by hand: towers, hotels, campuses, data centers and larger housing.',read:'The symbol shows how far along each one is, from planned to finished. Click one for the cost, the timing and the news stories behind it.',mind:'The colored buildings in 3D are simple sketches, not the real designs.'},
  never:{title:'Proposed, never built',see:'Big ideas that never happened, from a 1936 theme park to a justice center in 2015.',read:'Click one to see what it was and why it fell through. In 3D, the missing towers stand where they were proposed. The dashed line is I-69’s route to downtown.',mind:'These are plain sketches from what was published, not the real designs. Each one says what we don’t know.'},
  heat:{title:'Where the most is happening',see:'The darker the color, the more has been filed nearby. The box in the corner says how near.',read:'Click anywhere to see what makes up the count there.',mind:'One new subdivision can light up an area by itself, because every house has its own permit.'},
  r:{title:'Assessed value',see:'What the county says a property is worth, divided by the size of its lot. That way a small lot and a big one can be compared.',read:'Darker means more value on each square foot of land. Downtown is dark because its buildings stack a lot onto a little land.',mind:'Gray land isn’t taxed, or has no value on file. That covers most parks, schools and churches.'},
  q:{title:'Land value',see:'What the county says the land alone is worth, with the building left out.',read:'Darker means each square foot of ground is worth more. Location drives most of it.',mind:'These are the assessor’s estimates, not sale prices.'},
  p:{title:'Sale prices',see:'What houses actually sold for since January 2024.',read:'Zoomed out, each hexagon shows the price in the middle: half sold for more and half for less. Zoom in to see single lots.',mind:'It covers only what happened to sell, so a few unusual sales can move a small area.'},
  g:{title:'Development potential',see:'A score from 0 to 100 for how much more could be built on each lot, and how likely that is.',read:'Darker means more room and more demand. Empty lots and parking lots near busy places score highest. Click a lot to see its points.',mind:'A high score doesn’t mean a lot is for sale or that anything is planned there.'},
  w:{title:'15-minute city',see:'How many everyday needs are a short walk away: groceries, a school, a park, a bus and more. The score runs from 0 to 100.',read:'Darker means more within reach on foot. Click a lot to see how many minutes away each thing is.',mind:'It measures distance, not how safe or pleasant the walk is.'},
  x:{title:'What if the zoning changed?',see:'Zoning is the city’s rulebook for what can be built on each lot. This map counts the homes the rules allow on empty lots and parking lots today.',read:'Check a box in the panel to change a rule, and watch the count and the colors move. Darker means more homes.',mind:'It’s the most the rules would allow on paper, not a forecast. These are ideas to explore, not city proposals.'}};

// what each kind of filing is, in a sentence or two
export const TERMS={
  'Rezoning':'A rezoning asks the city to change what can be built on a piece of land. A hearing examiner usually hears it first, then the Metropolitan Development Commission votes.',
  'Variance / Special Exception':'A variance asks for an exception to one zoning rule, like a taller fence or a smaller yard. A Board of Zoning Appeals decides at a public hearing.',
  'Zoning Variances (city)':'A variance is an exception to one zoning rule, like a taller fence or a smaller yard.',
  'Plat / Subdivision':'A plat redraws lot lines, usually to split land into smaller lots. The Plat Committee decides.',
  'Tax incentive':'A tax abatement lowers the property tax on a new investment for a set number of years.',
  'Historic (IHPC)':'In a historic district, the Indianapolis Historic Preservation Commission has to approve changes that show from the outside.',
  'Modification':'Owners often make promises about a site to win approval. This asks to change them.',
  'Commitment / Covenant':'Owners often make promises about a site to win approval. This is a request about those promises.',
  'Approval / Appeal':'Some districts need the city to approve the site plan before anything is built. This is one of those requests, or an appeal of a decision.',
  'Approvals (city)':'Some districts need the city to approve the site plan before anything is built.',
  'Legal Non-Conforming Use (city)':'A use that breaks today’s zoning rules but was there first, so it’s allowed to stay.',
  'permit':'A building permit is the city’s permission to build. It doesn’t mean work has started.',
  'demolition':'A demolition permit is the city’s permission to tear a building down. It doesn’t mean the work has started.'};
export const termFor=p=>/-VAC-/.test(p.case||'')?'This asks the city to give up a street or alley so the land can be used for something else.':TERMS[p.group==='permit'?(p.reads==='demolition'?'demolition':'permit'):p.type]||'';

const ASK=[['projects','What are the biggest projects?','Towers, campuses, data centers and more'],['heat','Where is the most happening?','A heat map of filings and permits'],['g','Where is there room to build?','Every lot, scored from 0 to 100'],['x','What if the zoning changed?','Flip a rule and count the homes'],['w','What can people walk to?','Groceries, schools, parks and buses'],['p','What are homes selling for?','Sale prices since January 2024'],['never','What almost got built?','The corn cob tower, a 71-floor skyscraper and more']];

const CSS=`
#guide{width:min(660px,94vw);max-width:none;max-height:min(92vh,92dvh);margin:auto;border:1px solid #232320;background:#FBFBF8;color:#232320;padding:26px 28px 22px;font-family:'Jost',sans-serif;font-size:16px;line-height:1.5;overflow:auto}
#guide h2:focus{outline:none}#guide::backdrop{background:rgba(35,35,32,.45)}
#guide h2{font-family:'Fraunces',Georgia,serif;font-size:28px;font-weight:500;line-height:1.15;letter-spacing:-.01em;text-transform:none;margin:0;padding:0;border:0;color:#232320}
#guide p{margin:8px 0 0}#guide h3{font-size:16px;font-weight:600;margin:20px 0 8px}
#guide form{display:flex}#guide input{flex:1;min-width:0;height:46px;font:inherit;padding:0 12px;border:1px solid #232320;border-right:0;border-radius:0;background:#fff;color:#232320}
#guide button,#note button{font-family:inherit;cursor:pointer;border-radius:0;color:#232320}
#guide form button{height:46px;padding:0 18px;font-size:16px;font-weight:500;background:#FAD980;border:1px solid #232320}#guide form button:hover{background:#F5CB57}
#guide .wrong{color:#A33A12;font-size:14.5px;min-height:0;margin-top:6px}#guide .wrong:empty{display:none}
#guide .asks{display:grid;grid-template-columns:1fr 1fr;gap:8px}
#guide .asks button{text-align:left;padding:11px 14px;background:none;border:1px solid #232320;font-size:16px;font-weight:600;line-height:1.3}#guide .asks span{display:block;font-size:14px;font-weight:400;color:#6E6E68;margin-top:2px}
#guide .asks button:last-child:nth-child(odd){grid-column:1/-1}#guide .asks button:hover{background:#FDF2D7}
#guide .end{display:flex;justify-content:space-between;align-items:center;gap:16px;margin-top:20px;flex-wrap:wrap}#guide .end a{color:#232320;font-size:15px;text-decoration-color:#FAD980;text-decoration-thickness:2px;text-underline-offset:2px}#guide .end a:hover{background:#FAD980}
#guide .end button,#note .end button{min-height:40px;padding:0 16px;font-size:15px;font-weight:500;background:none;border:1px solid #232320}#guide .end button:hover,#note .end button:hover{background:#FDF2D7}
#guide :is(button,input,a):focus-visible,#note button:focus-visible,.how:focus-visible{outline:2px solid #2378C3;outline-offset:2px}
#note{position:absolute;z-index:1002;width:350px;background:#FBFBF8;border:1px solid #232320;padding:16px 18px;font-family:'Jost',sans-serif;font-size:15px;line-height:1.5;color:#232320;cursor:auto}
#note[hidden]{display:none}#note b.t{display:block;font-family:'Fraunces',Georgia,serif;font-size:19px;font-weight:500;line-height:1.2;margin-bottom:6px}#note p{margin:0 0 8px}#note .mind{color:#6E6E68;font-size:14px}
#note .end{display:flex;gap:8px;margin-top:12px}#note .end button:first-child{background:#232320;color:#FBFBF8}
.how{font-family:'Jost',sans-serif;font-size:13px;font-weight:500;line-height:1.4;color:#232320;background:none!important;border:0!important;padding:2px 0!important;min-height:0!important;width:auto!important;display:inline-block!important;text-align:left;cursor:pointer;text-decoration:underline;text-decoration-color:#FAD980;text-decoration-thickness:2px;text-underline-offset:2px}.how:hover{background:#FAD980!important}
@media(max-width:760px){#guide{width:100vw;max-height:88dvh;margin:auto 0 0;border-width:1px 0 0;padding:22px 18px 18px}#guide h2{font-size:24px}#guide .asks{grid-template-columns:1fr;gap:6px}#guide .asks button{padding:9px 12px}#guide input{font-size:16px}#note{width:auto;left:10px!important;right:10px;top:10px!important;padding:13px 15px;font-size:14.5px}}`;

export const how=(key,text='How to read this')=>`<button type="button" class="how" data-note="${key}">${text}</button>`;
const seen={get(){ try{ return localStorage.getItem('guide'); }catch(e){ return '1'; } },set(){ try{ localStorage.setItem('guide','1'); }catch(e){} }};

/* host: the box the map sits in; at: where the note goes; act(key,address): show that on this map, and for an address say what went wrong, if anything */
export function guide({host,at,act,done=()=>{},first}){
  const tap=matchMedia('(hover:none)').matches, say=t=>esc(tap?t.replace(/\bClick\b/g,'Tap').replace(/\bclick\b/g,'tap'):t); let now='', last='';
  document.head.appendChild(Object.assign(document.createElement('style'),{textContent:CSS}));
  const d=document.createElement('dialog'), n=document.createElement('div'); d.id='guide'; d.setAttribute('aria-labelledby','guideT'); n.id='note'; n.hidden=true; n.setAttribute('role','status'); Object.assign(n.style,at);
  d.innerHTML=`<h2 id="guideT" tabindex="-1" autofocus>What do you want to know?</h2><p>This map shows what’s being built and proposed in Indianapolis, and what the rules allow. Pick a question to start.</p>
    <h3>What’s happening near me?</h3><form><input type="search" aria-label="Your address" placeholder="200 E Washington St" autocomplete="street-address" enterkeyhint="search"><button>Show me</button></form><div class="wrong" role="status"></div>
    <h3>Or start here</h3><div class="asks">${ASK.map(([k,q,s])=>`<button type="button" data-ask="${k}">${q}<span>${s}</span></button>`).join('')}</div>
    <div class="end"><button type="button" data-out>Just look around</button><a href="https://indyimby.com/start-here/" target="_blank" rel="noopener">How the city decides</a></div>`;
  document.body.appendChild(d); host.appendChild(n); const wrong=d.querySelector('.wrong'), go=d.querySelector('form button');
  ['pointerdown','mousedown','click','dblclick','wheel','touchstart'].forEach(e=>n.addEventListener(e,x=>x.stopPropagation()));      // the map underneath shouldn't move
  const note=k=>{ const q=NOTES[k]; if(!q) return; now=k; n.innerHTML=`<b class="t">${esc(q.title)}</b><p>${say(q.see)}</p><p>${say(q.read)}</p><p class="mind">${say(q.mind)}</p><div class="end"><button type="button" data-ok>Got it</button><button type="button" data-more>More questions</button></div>`; n.hidden=false; };
  const open=()=>{ wrong.textContent=''; n.hidden=true; if(!d.open) d.showModal(); };
  d.addEventListener('close',()=>seen.set()); d.addEventListener('click',e=>{ const b=e.target.closest('[data-ask]'); if(b){ d.close(); act(b.dataset.ask); note(b.dataset.ask); } if(e.target===d||e.target.closest('[data-out]')) d.close(); });
  d.querySelector('form').addEventListener('submit',async e=>{ e.preventDefault(); const q=d.querySelector('input').value.trim(); if(!q){ d.querySelector('input').focus(); return; } go.disabled=true; wrong.textContent='Looking…'; let r; try{ r=await act('address',q); }catch(x){ r={wrong:'The city’s address lookup isn’t answering. Try again in a minute.'}; } go.disabled=false; wrong.textContent=r&&r.wrong||''; if(!r||!r.wrong){ d.close(); note(r&&r.note||'near'); } });
  n.addEventListener('click',e=>{ if(e.target.closest('[data-ok]')){ n.hidden=true; done(now); } if(e.target.closest('[data-more]')) open(); });
  document.addEventListener('click',e=>{ const b=e.target.closest&&e.target.closest('[data-note]'); if(b) note(b.dataset.note); if(e.target.closest&&e.target.closest('[data-guide]')) open(); },true);
  if(first&&!seen.get()) open();
  return {open,note,follow:k=>{ const was=last; last=k; if(!n.hidden&&was&&was!==k) note(k); },hide:()=>{ n.hidden=true; }};      // follow: someone switched layers with a note open
}
