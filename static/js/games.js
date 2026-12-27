(() => {
 const stage=document.getElementById("game-stage"); if(!stage)return;
 const slug=stage.dataset.game, status=document.getElementById("game-status"), resultBox=document.getElementById("game-result");
 const csrf=window.TG_CSRF || document.querySelector('meta[name="csrf-token"]')?.content || document.querySelector('input[name="csrf_token"]')?.value || "";
 let finished=false;
 async function awardXP(){
   if(finished)return; finished=true;
   try{const r=await fetch("/api/game/complete",{method:"POST",headers:{"Content-Type":"application/json","X-CSRF-Token":csrf},body:JSON.stringify({slug})});
   const d=await r.json();if(d.ok&&resultBox){resultBox.hidden=false;resultBox.textContent=d.awarded?`آفرین! ۱۰ XP گرفتی. مجموع XP: ${d.xp}`:"امتیاز امروز این بازی را قبلاً گرفته‌ای."}}catch(e){}
 }
 function resetAward(){finished=false;if(resultBox)resultBox.hidden=true;}
 const $=id=>document.getElementById(id);
 if(slug==="memory"){
  const el=$("memory-board"), symbols=["🚀","🎮","👾","⭐","🎧","🔥","🐸","💎","🚀","🎮","👾","⭐","🎧","🔥","🐸","💎"];let first=null,lock=false,matched=0,moves=0;
  function start(){resetAward();el.innerHTML="";first=null;lock=false;matched=0;moves=0;[...symbols].sort(()=>Math.random()-.5).forEach(s=>{let b=document.createElement("button");b.className="memory-card";b.textContent="؟";b.onclick=()=>{if(lock||b.classList.contains("matched")||b===first)return;b.textContent=s;b.classList.add("revealed");if(!first){first=b;return;}moves++;if(first.textContent===b.textContent){first.classList.add("matched");b.classList.add("matched");first=null;matched+=2;if(matched===symbols.length){status.textContent=`تمام شد! ${moves} حرکت`;awardXP();}}else{lock=true;let prev=first;first=null;setTimeout(()=>{prev.textContent=b.textContent="؟";prev.classList.remove("revealed");b.classList.remove("revealed");lock=false;},650);}};el.appendChild(b);});status.textContent="جفت کارت‌های یکسان را پیدا کن.";}
  $("game-reset").onclick=start;start();
 }
 if(slug==="snake"){
  const c=$("snake-canvas"),ctx=c.getContext("2d"),scoreEl=$("snake-score"),bestEl=$("snake-best");
  let snake,food,dir,next,loop=null,running=false,score=0,cell=24;
  let best=Number(localStorage.getItem("tgSnakeBest")||0);bestEl.textContent=best;
  function foodPos(){do{food={x:Math.floor(Math.random()*20),y:Math.floor(Math.random()*20)}}while(snake.some(p=>p.x===food.x&&p.y===food.y));}
  function draw(){
   ctx.fillStyle="#0b101b";ctx.fillRect(0,0,480,480);
   for(let y=0;y<20;y++)for(let x=0;x<20;x++){ctx.strokeStyle="#ffffff0b";ctx.strokeRect(x*cell,y*cell,cell,cell);}
   ctx.shadowBlur=18;ctx.shadowColor="#ff638f";ctx.fillStyle="#ff638f";ctx.beginPath();ctx.arc(food.x*cell+12,food.y*cell+12,8,0,Math.PI*2);ctx.fill();ctx.shadowBlur=0;
   snake.forEach((p,i)=>{ctx.fillStyle=i?"#8b5cf6":"#c5a3ff";ctx.beginPath();ctx.roundRect(p.x*cell+2,p.y*cell+2,20,20,i?6:8);ctx.fill();if(!i){ctx.fillStyle="#171027";ctx.fillRect(p.x*cell+7,p.y*cell+7,3,3);ctx.fillRect(p.x*cell+15,p.y*cell+7,3,3);}});
  }
  function start(){clearInterval(loop);resetAward();score=0;scoreEl.textContent=0;snake=[{x:10,y:10},{x:9,y:10},{x:8,y:10}];dir={x:1,y:0};next={x:1,y:0};foodPos();running=true;status.textContent="بازی شروع شد! از دیوار عبور می‌کنی؛ به خودت برخورد نکن.";draw();loop=setInterval(step,Number($("snake-difficulty").value));}
  function end(){running=false;clearInterval(loop);status.textContent=`بازی تمام شد! امتیاز: ${score}`;if(score>=3)awardXP();}
  function step(){dir=next;let h={x:(snake[0].x+dir.x+20)%20,y:(snake[0].y+dir.y+20)%20};if(snake.some((p,i)=>i>0&&p.x===h.x&&p.y===h.y)){end();return;}snake.unshift(h);if(h.x===food.x&&h.y===food.y){score++;scoreEl.textContent=score;foodPos();if(score>best){best=score;bestEl.textContent=best;localStorage.setItem("tgSnakeBest",best);}if(score%5===0){clearInterval(loop);loop=setInterval(step,Math.max(38,Number($("snake-difficulty").value)-score*2));}}else snake.pop();draw();}
  const dirs={ArrowUp:{x:0,y:-1},w:{x:0,y:-1},ArrowDown:{x:0,y:1},s:{x:0,y:1},ArrowLeft:{x:-1,y:0},a:{x:-1,y:0},ArrowRight:{x:1,y:0},d:{x:1,y:0}};
  document.addEventListener("keydown",e=>{let d=dirs[e.key];if(d){e.preventDefault();if(d.x!==-dir.x||d.y!==-dir.y)next=d;}if(e.code==="Space"){e.preventDefault();$("snake-pause").click();}});
  document.querySelectorAll(".snake-controls button").forEach(b=>b.onclick=()=>{let m={up:{x:0,y:-1},down:{x:0,y:1},left:{x:-1,y:0},right:{x:1,y:0}},d=m[b.dataset.dir];if(d.x!==-dir.x||d.y!==-dir.y)next=d;});
  $("snake-start").onclick=start;$("game-reset").onclick=start;
  $("snake-pause").onclick=()=>{if(!running){return;}running=false;clearInterval(loop);status.textContent="بازی متوقف شد.";};
  $("snake-difficulty").onchange=()=>{if(running){clearInterval(loop);loop=setInterval(step,Number($("snake-difficulty").value));}};
  snake=[{x:10,y:10},{x:9,y:10},{x:8,y:10}];foodPos();draw();
 }
 if(slug==="guess-number"){
  let target=0,tries=0;function start(){resetAward();target=1+Math.floor(Math.random()*100);tries=0;$("guess-input").value="";$("guess-hints").textContent="یک عدد بین ۱ تا ۱۰۰ وارد کن.";status.textContent="عدد مخفی را پیدا کن.";}
  function check(){let n=+$("guess-input").value;if(n<1||n>100)return;$("guess-input").value="";tries++;if(n===target){$("guess-hints").textContent=`در ${tries} حدس درست بود!`;status.textContent="برنده شدی!";awardXP();}else $("guess-hints").textContent=n<target?"بزرگ‌تر حدس بزن!":"کوچک‌تر حدس بزن!";}
  $("guess-submit").onclick=check;$("guess-input").onkeydown=e=>{if(e.key==="Enter")check();};$("game-reset").onclick=start;start();
 }
 if(slug==="rock-paper-scissors"){
  let w=0,l=0,d=0;const names={rock:"سنگ",paper:"کاغذ",scissors:"قیچی"};function reset(){w=l=d=0;resetAward();$("rps-score").textContent="برد: ۰ · باخت: ۰ · مساوی: ۰";$("rps-result").textContent="انتخاب کن!";}
  document.querySelectorAll("[data-choice]").forEach(b=>b.onclick=()=>{let a=b.dataset.choice,opts=["rock","paper","scissors"],v=opts[Math.floor(Math.random()*3)];if(a===v)d++;else if((a==="rock"&&v==="scissors")||(a==="paper"&&v==="rock")||(a==="scissors"&&v==="paper"))w++;else l++;$("rps-result").textContent=`تو: ${names[a]} · کامپیوتر: ${names[v]}`;$("rps-score").textContent=`برد: ${w} · باخت: ${l} · مساوی: ${d}`;if(w>=3)awardXP();});$("game-reset").onclick=reset;
 }
 if(slug==="reaction"){
  let mode="idle",timer=null,started=0,best=Infinity;const pad=$("reaction-pad");
  function reset(){clearTimeout(timer);mode="idle";resetAward();pad.className="reaction-pad";pad.textContent="برای شروع کلیک کن";$("reaction-best").textContent=best===Infinity?"رکورد واکنش: ثبت نشده":`بهترین: ${best} میلی‌ثانیه`;}
  pad.onclick=()=>{if(mode==="idle"){mode="wait";pad.textContent="صبر کن...";pad.className="reaction-pad waiting";timer=setTimeout(()=>{mode="go";started=performance.now();pad.className="reaction-pad go";pad.textContent="حالا کلیک کن!";},1000+Math.random()*3000);}else if(mode==="wait"){clearTimeout(timer);mode="idle";pad.textContent="زود کلیک کردی! دوباره تلاش کن.";}else{let ms=Math.round(performance.now()-started);best=Math.min(best,ms);pad.textContent=`${ms} میلی‌ثانیه`;mode="idle";if(ms<500)awardXP();}};$("game-reset").onclick=reset;reset();
 }
 if(slug==="clicker"){
  let score=0,left=15,clock=null,active=false;function start(){clearInterval(clock);resetAward();score=0;left=15;active=true;$("click-score").textContent=0;$("click-time").textContent=left;status.textContent="۱۵ ثانیه فرصت داری!";clock=setInterval(()=>{left--;$("click-time").textContent=left;if(left<=0){clearInterval(clock);active=false;status.textContent=`تمام شد! امتیاز: ${score}`;if(score>=10)awardXP();}},1000);}
  $("click-target").onclick=()=>{if(!active)return;score++;$("click-score").textContent=score;};$("game-reset").onclick=start;start();
 }
 if(slug==="pong"){
  const c=$("pong-canvas"),x=c.getContext("2d");let ball,paddle,enemy,loop=null,running=false,points=0;
  function draw(){x.fillStyle="#0b101b";x.fillRect(0,0,560,360);x.setLineDash([8,8]);x.strokeStyle="#ffffff44";x.beginPath();x.moveTo(280,0);x.lineTo(280,360);x.stroke();x.setLineDash([]);x.fillStyle="#c49aff";x.fillRect(paddle-42,337,84,10);x.fillStyle="#ff85b5";x.fillRect(enemy-42,13,84,10);x.beginPath();x.arc(ball.x,ball.y,8,0,7);x.fill();}
  function reset(){clearInterval(loop);resetAward();points=0;ball={x:280,y:180,vx:3,vy:3};paddle=280;enemy=280;running=false;draw();}
  function start(){reset();running=true;loop=setInterval(()=>{ball.x+=ball.vx;ball.y+=ball.vy;if(ball.x<8||ball.x>552)ball.vx*=-1;if(ball.y<24){ball.vy=Math.abs(ball.vy);points++;}if(ball.y>325&&Math.abs(ball.x-paddle)<52){ball.vy=-Math.abs(ball.vy);points++;}enemy+=(ball.x-enemy)*.035;if(ball.y>360){clearInterval(loop);running=false;status.textContent=`پایان بازی · امتیاز ${points}`;if(points>=5)awardXP();}draw();},16);}
  c.addEventListener("pointermove",e=>{let r=c.getBoundingClientRect();paddle=Math.max(42,Math.min(518,(e.clientX-r.left)*c.width/r.width));});$("pong-start").onclick=start;$("game-reset").onclick=reset;reset();
 }
 if(slug==="star-catcher"){
  const c=$("catch-canvas"),x=c.getContext("2d");let px=190,stars=[],score=0,loop=null;
  function draw(){x.fillStyle="#0b101b";x.fillRect(0,0,420,420);x.font="24px sans-serif";x.fillText("🧺",px,385);stars.forEach(s=>x.fillText("⭐",s.x,s.y));}
  function start(){clearInterval(loop);resetAward();px=190;stars=[];score=0;status.textContent="ستاره‌ها را بگیر!";loop=setInterval(()=>{if(Math.random()<.06)stars.push({x:Math.random()*390,y:0});stars.forEach(s=>s.y+=4);stars=stars.filter(s=>{if(s.y>355&&s.x>px-15&&s.x<px+35){score++;return false;}return s.y<420;});draw();if(score>=10){clearInterval(loop);status.textContent=`عالی! ${score} ستاره گرفتی.`;awardXP();}},40);}
  document.addEventListener("keydown",e=>{if(e.key==="ArrowLeft")px=Math.max(0,px-20);if(e.key==="ArrowRight")px=Math.min(380,px+20);});c.addEventListener("pointermove",e=>{let r=c.getBoundingClientRect();px=(e.clientX-r.left)*420/r.width;});$("catch-start").onclick=start;$("game-reset").onclick=start;draw();
 }
 if(slug==="minesweeper"){
  const el=$("mine-board");let cells=[],ended=false;function start(){resetAward();ended=false;let mines=new Set();while(mines.size<10)mines.add(Math.floor(Math.random()*64));cells=Array.from({length:64},(_,i)=>({mine:mines.has(i),open:false,flag:false}));el.innerHTML="";cells.forEach((c,i)=>{let b=document.createElement("button");b.className="mine-cell";b.textContent="";b.onclick=()=>{if(ended||c.open||c.flag)return;c.open=true;if(c.mine){b.textContent="💥";ended=true;status.textContent="مین پیدا شد! صفحه جدید را بزن.";return;}let n=0;for(let y=-1;y<=1;y++)for(let x=-1;x<=1;x++){let xx=i%8+x,yy=Math.floor(i/8)+y;if(xx>=0&&xx<8&&yy>=0&&yy<8&&cells[yy*8+xx]?.mine)n++;}b.textContent=n||"·";b.classList.add("opened");if(cells.filter(v=>!v.mine&&v.open).length===54){ended=true;status.textContent="بردی! همه خانه‌های امن باز شدند.";awardXP();}};b.oncontextmenu=e=>{e.preventDefault();if(!c.open&&!ended){c.flag=!c.flag;b.textContent=c.flag?"🚩":"";}};el.appendChild(b);});status.textContent="خانه‌های امن را باز کن؛ راست‌کلیک برای پرچم.";}$("game-reset").onclick=start;start();
 }
 if(slug==="tetris"){
  const c=$("tetris-canvas"),x=c.getContext("2d");const W=10,H=20,S=30;let board,piece,loop=null,score=0;
  const shapes=[[[1,1,1,1]],[[1,1],[1,1]],[[0,1,0],[1,1,1]],[[1,0,0],[1,1,1]],[[0,0,1],[1,1,1]],[[1,1,0],[0,1,1]],[[0,1,1],[1,1,0]]];
  function spawn(){let sh=shapes[Math.floor(Math.random()*shapes.length)];piece={s:sh.map(r=>r.slice()),x:3,y:0};if(hit(0,0)){clearInterval(loop);status.textContent=`پایان تتریس · امتیاز ${score}`;if(score>=100)awardXP();}}
  function hit(dx,dy,s=piece.s){return s.some((r,y)=>r.some((v,x)=>v&&(piece.x+x+dx<0||piece.x+x+dx>=W||piece.y+y+dy>=H||board[piece.y+y+dy]?.[piece.x+x+dx])));}
  function draw(){x.fillStyle="#0b101b";x.fillRect(0,0,300,600);for(let y=0;y<H;y++)for(let xx=0;xx<W;xx++)if(board[y][xx]){x.fillStyle="#9c6bff";x.fillRect(xx*S+1,y*S+1,S-2,S-2);}piece.s.forEach((r,y)=>r.forEach((v,xx)=>{if(v){x.fillStyle="#f28ac7";x.fillRect((piece.x+xx)*S+1,(piece.y+y)*S+1,S-2,S-2);}}));}
  function tick(){if(!hit(0,1))piece.y++;else{piece.s.forEach((r,y)=>r.forEach((v,xx)=>{if(v&&board[piece.y+y])board[piece.y+y][piece.x+xx]=1;}));let before=board.length;board=board.filter(r=>r.some(v=>!v));score+=(H-board.length)*10;while(board.length<H)board.unshift(Array(W).fill(0));spawn();}draw();}
  function start(){clearInterval(loop);resetAward();score=0;board=Array.from({length:H},()=>Array(W).fill(0));spawn();loop=setInterval(tick,550);draw();status.textContent="ردیف‌ها را کامل کن.";}
  document.addEventListener("keydown",e=>{if(!piece||!loop)return;if(e.key==="ArrowLeft"&&!hit(-1,0))piece.x--;if(e.key==="ArrowRight"&&!hit(1,0))piece.x++;if(e.key==="ArrowDown")tick();if(e.key==="ArrowUp"){let rot=piece.s[0].map((_,i)=>piece.s.map(r=>r[i]).reverse());if(!hit(0,0,rot))piece.s=rot;}draw();});$("tetris-start").onclick=start;$("game-reset").onclick=start;board=Array.from({length:H},()=>Array(W).fill(0));piece={s:shapes[0],x:3,y:0};draw();
 }

 // 120 additional playable arcade challenges. Eight mechanics rotate through themed levels.
 if(slug.startsWith("arcade-")){
  const root=$("arcade-game"), board=$("arcade-board"), scoreEl=$("arcade-score"), timeEl=$("arcade-time"), levelEl=$("arcade-level"), info=$("arcade-instructions");
  const gameNo=Number(slug.split("-")[1])||1, mode=(gameNo-1)%8;
  let score=0,left=45,level=1,timer=null,active=false,player=3,target=0,sequence=[],seqPos=0,answer=0,round=0,falling=[],tickHandle=null;
  const words=["ستاره","کهکشان","کریستال","ماجراجو","روبات","اقیانوس","جنگل","الماس","بادبادک","قلعه","پنگوئن","رنگین‌کمان"];
  function update(){scoreEl.textContent=score;timeEl.textContent=left;levelEl.textContent=level;}
  function finish(win){active=false;clearInterval(timer);clearInterval(tickHandle);status.textContent=win?"چالش را کامل کردی! آفرین!":`زمان تمام شد؛ امتیاز نهایی: ${score}`;if(score>=8||win)awardXP();}
  function addScore(n=1){score+=n;if(score>0&&score%10===0)level++;update();}
  function start(){
   clearInterval(timer);clearInterval(tickHandle);resetAward();score=0;left=45;level=1;round=0;player=3;active=true;falling=[];board.innerHTML="";board.className="arcade-board mode-"+mode;update();
   timer=setInterval(()=>{left--;update();if(left<=0)finish(false);},1000);
   status.textContent="شروع شد! هدف چالش را انجام بده.";
   if(mode===0) targetMode();
   if(mode===1) dodgeMode();
   if(mode===2) collectMode();
   if(mode===3) sequenceMode();
   if(mode===4) mathMode();
   if(mode===5) memoryMode();
   if(mode===6) mazeMode();
   if(mode===7) wordMode();
  }
  function targetMode(){
   info.textContent="روی هدف‌های در حال جابه‌جایی کلیک کن؛ ۲۰ هدف را بگیر!";
   const targetBtn=document.createElement("button");targetBtn.className="arcade-target";targetBtn.textContent="🎯";board.append(targetBtn);
   let x=30,y=30;function move(){x=Math.random()*Math.max(80,board.clientWidth-80);y=Math.random()*Math.max(80,board.clientHeight-80);targetBtn.style.left=x+"px";targetBtn.style.top=y+"px";}
   targetBtn.onclick=()=>{if(!active)return;addScore();targetBtn.textContent=["⭐","💎","⚡","🎁"][Math.floor(Math.random()*4)];move();if(score>=20)finish(true);};move();
  }
  function dodgeMode(){
   info.textContent="با ← و → یا دکمه‌ها حرکت کن و از مانع‌ها دوری کن؛ ۳۰ ثانیه زنده بمان!";
   board.innerHTML='<div class="arcade-lane"><div id="arcade-player">🚀</div><div id="arcade-obstacles"></div></div><div class="arcade-controls"><button data-move="-1">◀</button><button data-move="1">▶</button></div>';
   const p=$("arcade-player"),obs=$("arcade-obstacles");function move(d){player=Math.max(0,Math.min(5,player+d));p.style.left=(player*16.2)+"%";}
   board.querySelectorAll("[data-move]").forEach(b=>b.onclick=()=>move(Number(b.dataset.move)));
   const key=e=>{if(e.key==="ArrowLeft")move(-1);if(e.key==="ArrowRight")move(1);};document.addEventListener("keydown",key);
   tickHandle=setInterval(()=>{if(!active)return;let o=document.createElement("span");o.className="arcade-fall";o.textContent="☄️";o.style.left=(Math.floor(Math.random()*6)*16.2)+"%";obs.append(o);setTimeout(()=>{if(!active)return;let col=Math.round(parseFloat(o.style.left)/16.2);if(col===player){finish(false);}else addScore();o.remove();},1150);},850);
  }
  function collectMode(){
   info.textContent="ستاره‌ها را انتخاب کن و از بمب‌ها دوری کن؛ ۱۵ ستاره جمع کن.";
   board.innerHTML='<div class="arcade-grid" id="collect-grid"></div>';const grid=$("collect-grid");
   function draw(){grid.innerHTML="";for(let i=0;i<25;i++){let b=document.createElement("button");b.textContent=Math.random()<.18?"💣":"⭐";b.onclick=()=>{if(!active||b.disabled)return;b.disabled=true;if(b.textContent==="💣"){finish(false);status.textContent="بمب را انتخاب کردی!";}else{addScore();b.textContent="✨";if(score>=15)finish(true);}};grid.append(b);}}
   draw();
  }
  function sequenceMode(){
   info.textContent="حافظه‌ات را امتحان کن؛ ترتیب رنگ‌ها را تکرار کن.";
   const colors=["🟣","🟢","🟡","🔵"];sequence=[];seqPos=0;
   const buttons=document.createElement("div");buttons.className="arcade-grid";colors.forEach((c,i)=>{let b=document.createElement("button");b.textContent=c;b.onclick=()=>{if(!active)return;if(i===sequence[seqPos]){seqPos++;if(seqPos===sequence.length){addScore(sequence.length);round++;if(round>=5)finish(true);else nextSeq();}}else{score=Math.max(0,score-2);update();seqPos=0;showSeq();}};buttons.append(b);});board.append(buttons);
   function nextSeq(){sequence.push(Math.floor(Math.random()*4));seqPos=0;showSeq();}
   function showSeq(){info.textContent="ترتیب را به خاطر بسپار: "+sequence.map(i=>colors[i]).join(" ");setTimeout(()=>{if(active)info.textContent="حالا همان ترتیب را انتخاب کن.";},1200+sequence.length*250);}
   nextSeq();
  }
  function mathMode(){
   info.textContent="پاسخ درست معادله‌ها را انتخاب کن؛ ۱۰ جواب صحیح لازم است.";
   function question(){if(!active)return;round++;let a=1+Math.floor(Math.random()*12),b=1+Math.floor(Math.random()*12),op=Math.random()<.5?"+":"×";answer=op==="+"?a+b:a*b;info.textContent=`${a} ${op} ${b} = ؟`;let opts=new Set([answer]);while(opts.size<4)opts.add(Math.max(0,answer+Math.floor(Math.random()*11)-5));board.innerHTML="";[...opts].sort(()=>Math.random()-.5).forEach(n=>{let b=document.createElement("button");b.className="arcade-option";b.textContent=n;b.onclick=()=>{if(!active)return;if(n===answer){addScore(2);if(score>=20)finish(true);else question();}else{score=Math.max(0,score-1);update();question();}};board.append(b);});}
   question();
  }
  function memoryMode(){
   info.textContent="خانه روشن‌شده را به خاطر بسپار و همان خانه را انتخاب کن؛ ۱۰ مرحله.";
   let correct=0;const grid=document.createElement("div");grid.className="arcade-grid";let buttons=[];
   for(let i=0;i<16;i++){let b=document.createElement("button");b.textContent="";b.onclick=()=>{if(!active||b.disabled)return;b.disabled=true;if(i===target){correct++;addScore(2);if(correct>=10)finish(true);else show();}else{finish(false);}};buttons.push(b);grid.append(b);}board.append(grid);
   function show(){buttons.forEach(b=>{b.disabled=false;b.textContent="·";});target=Math.floor(Math.random()*16);buttons[target].textContent="✨";setTimeout(()=>{if(active)buttons[target].textContent="؟";},650);}
   show();
  }
  function mazeMode(){
   info.textContent="با کلیدهای جهت‌دار از خانه شروع تا ستاره برو؛ مسیرت را پیدا کن.";
   const map=["S..#....",".##...#.","...#....","##...##.","....#...","#..#...E"];let pos={x:0,y:0};
   function draw(){board.innerHTML="";const g=document.createElement("div");g.className="arcade-maze";map.forEach((row,y)=>[...row].forEach((v,x)=>{let b=document.createElement("span");b.textContent=(pos.x===x&&pos.y===y)?"🟣":v==="S"?"🚩":v==="E"?"⭐":v==="#"?"🧱":"·";g.append(b);}));board.append(g);}
   function move(dx,dy){if(!active)return;let nx=pos.x+dx,ny=pos.y+dy;if(nx<0||ny<0||ny>=map.length||nx>=map[0].length||map[ny][nx]==="#")return;pos={x:nx,y:ny};addScore();draw();if(map[ny][nx]==="E")finish(true);}
   const key=e=>{let d={ArrowUp:[0,-1],ArrowDown:[0,1],ArrowLeft:[-1,0],ArrowRight:[1,0]}[e.key];if(d){e.preventDefault();move(...d);}};document.addEventListener("keydown",key);
   draw();board.insertAdjacentHTML("beforeend",'<div class="arcade-controls"><button data-step="0,-1">▲</button><button data-step="-1,0">◀</button><button data-step="0,1">▼</button><button data-step="1,0">▶</button></div>');board.querySelectorAll("[data-step]").forEach(b=>b.onclick=()=>move(...b.dataset.step.split(",").map(Number)));
  }
  function wordMode(){
   info.textContent="واژه نمایش‌داده‌شده را دقیق تایپ کن؛ ۸ واژه را درست وارد کن.";
   const w=document.createElement("h2"),input=document.createElement("input"),btn=document.createElement("button");input.placeholder="واژه را بنویس";btn.className="btn btn-primary";btn.textContent="بررسی";board.append(w,input,btn);
   function next(){w.textContent=words[Math.floor(Math.random()*words.length)];input.value="";input.focus();}
   btn.onclick=()=>{if(!active)return;if(input.value.trim()===w.textContent){addScore(2);round++;if(round>=8)finish(true);else next();}else{status.textContent="اشتباه بود؛ دوباره تلاش کن.";}};input.addEventListener("keydown",e=>{if(e.key==="Enter")btn.click();});next();
  }
  $("arcade-start").onclick=start;$("game-reset").onclick=start;info.textContent="برای شروع، دکمه را بزن.";
 }

})();