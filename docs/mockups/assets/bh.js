/* Shared sample data, chart drawing and page chrome for the bio-harness UI mock-ups.
   Every figure is drawn as inline SVG from the demo dataset shapes in src/bioharness/demo. */
(function(){
var BH = window.BH = {};
BH.pages = [
 ["01-lab-notebook","Lab notebook","Chat as dated notebook entries on graph paper; provenance in the margin."],
 ["02-three-pane","Three-pane workbench","Data catalog, conversation and figure inspector side by side."],
 ["03-lineage-canvas","Lineage canvas","An open canvas where tables flow into queries and figures."],
 ["04-one-prompt","One prompt","Nothing but the figure and a single command line."],
 ["05-cells","Plain-English cells","Notebook cells where each prompt yields SQL, figure and checks."],
 ["06-figure-studio","Figure studio","A design-tool canvas with layers, journal presets and colour-blind views."],
 ["07-figure-wall","Figure wall","Every figure in the project as a browsable, filterable wall."],
 ["08-setup-wizard","Setup wizard","Connect data, confirm the dictionary, ask the first question."],
 ["09-sheet-first","Sheet first","The data grid leads; select columns and ask for a plot."],
 ["10-run-history","Run history","Figure versions as a branching history with diffs."],
 ["11-manuscript","Manuscript composer","Assemble lettered panels and draft the legend."],
 ["12-acme-repl","Tiled REPL","Plain text panes, mouse-driven, for people who live in terminals."],
 ["13-bench-phone","Bench phone","Ask from the bench on a phone; figures arrive in the thread."],
 ["14-side-by-side","Side by side","Two candidate figures compared, one kept."],
 ["15-schema-map","Schema map","Explore tables and joins first; each column suggests plots."],
 ["16-lab-channel","Lab channel","A team chat where figures are posted, discussed and approved."],
 ["17-review-board","Review board","Figure requests move from asked to PI-approved."],
 ["18-meeting-deck","Lab meeting deck","Build slides for Friday's lab meeting one figure at a time."],
 ["19-living-report","Living report","A scrolling write-up whose figures rerun when data changes."],
 ["20-plate-map","Plate map","Pick wells on a 96-well plate and ask about them."]
];

/* seeded random */
var seed=7; function rnd(){seed=seed*16807%2147483647;return (seed-1)/2147483646;}
function norm(){var u=rnd()||1e-9,v=rnd();return Math.sqrt(-2*Math.log(u))*Math.cos(2*Math.PI*v);}
BH.groups=[{k:"vehicle",m:3.8,s:.32},{k:"drug_a",m:6.3,s:.45},{k:"drug_b",m:4.7,s:.40}];
BH.il6=BH.groups.map(function(g){var v=[];for(var i=0;i<6;i++)v.push(+(g.m+norm()*g.s).toFixed(2));return {k:g.k,v:v};});
function mk(ms,sd,n){return ms.map(function(m){var v=[];for(var i=0;i<n;i++)v.push(+(m+norm()*sd).toFixed(2));return {v:v};});}
BH.sets={il6:{g:BH.il6,lo:2.5,hi:8,step:1,ylab:"IL6 log2 CPM",labels:["Vehicle","Drug A","Drug B"],p:"p = 3e-6"},
 shannon:{g:mk([3.9,2.7,3.3],.35,10),lo:1.5,hi:5,step:.5,ylab:"Shannon diversity",labels:["Healthy","Crohn's","UC"],p:"q = 4e-4"},
 ct:{g:mk([24.1,21.2,26.8],.4,6),lo:18,hi:30,step:2,ylab:"Ct (IL6)",labels:["Mock","LPS","LPS + inhib."],p:"ΔΔCt p = 2e-5"},
 crp:{g:mk([8.2,4.1,3.0],1.4,12),lo:0,hi:14,step:2,ylab:"CRP, mg/L, week 12",labels:["Placebo","10 mg","30 mg"],p:"p < 0.001"},
 ab:{g:mk([1.0,3.4,5.6],.45,8),lo:0,hi:8,step:1,ylab:"Protein log2 intensity ratio",labels:["Control","KO-1","KO-2"],p:"adj p = 1e-4"}};
BH.de=[["IL6",2.49,2.7e-12],["CXCL8",1.99,1.2e-8],["TNF",1.81,9.6e-9],["IL1B",1.85,3.0e-6],["CCL2",1.45,1.8e-5],["PTGS2",1.58,3.0e-6],["SOCS3",1.14,1.2e-4],["ICAM1",1.04,2.9e-4],["NFKBIA",1.21,1.4e-3],["IL10",-0.08,.82],["GAPDH",.28,.95],["KLF2",-1.32,4.1e-4],["TXNIP",-1.61,2.2e-5],["PER1",-1.05,3.3e-3]];
(function(){for(var i=0;i<260;i++){var fc=norm()*.55;BH.de.push(["g"+i,+fc.toFixed(2),Math.min(1,Math.pow(10,-Math.abs(fc)*(1.2+rnd()*2.2))*(.3+rnd()))]);}})();
BH.pcs=[];["vehicle","drug_a","drug_b"].forEach(function(t,ti){for(var i=0;i<12;i++){BH.pcs.push({t:ti,b:i%2,x:[-14,18,-2][ti]+norm()*4+(i%2?3:-3),y:[6,2,-10][ti]+norm()*3.5});}});
BH.lum=[["pRep-IL6-1",11500,46200],["pRep-IL6-2",10800,39800],["pRep-CXCL8-1",9200,21400],["pRep-TNF-1",8700,30100],["pRep-empty",8100,8600]];
BH.dose=[0.01,0.03,0.1,0.3,1,3,10,30].map(function(c){return {c:c,a:100/(1+Math.pow(c/2.1,1.3)),b:100/(1+Math.pow(c/11,1.1))};});

function esc(s){return String(s).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];});}
function T(o){return Object.assign({w:520,h:360,ink:"#1d1d1f",grid:"#d9d9de",bg:"#fff",pal:["#7a7f87","#d6336c","#1c7ed6"],font:"Inter, system-ui, sans-serif",fs:12},o||{});}
function svgOpen(t){return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+t.w+' '+t.h+'" width="100%" height="100%" preserveAspectRatio="xMidYMid meet" style="font-family:'+t.font+';font-size:'+t.fs+'px;display:block">'+(t.bgfill?'<rect width="'+t.w+'" height="'+t.h+'" fill="'+t.bg+'"/>':'');}
function txt(x,y,s,t,extra){return '<text x="'+x+'" y="'+y+'" fill="'+(t.ink)+'" '+(extra||"")+'>'+esc(s)+'</text>';}
function q(a,p){a=a.slice().sort(function(x,y){return x-y;});var i=(a.length-1)*p,l=Math.floor(i);return a[l]+(a[Math.ceil(i)]-a[l])*(i-l);}
function axisY(t,L,R,Tp,B,lo,hi,step,label){var s="";for(var v=Math.ceil(lo/step)*step;v<=hi+1e-9;v+=step){var y=B-(v-lo)/(hi-lo)*(B-Tp);s+='<line x1="'+L+'" x2="'+R+'" y1="'+y+'" y2="'+y+'" stroke="'+t.grid+'" stroke-width="1"/>'+txt(L-6,y+4,(+v.toFixed(2)),t,'text-anchor="end" opacity=".75"');}
 if(label)s+='<text transform="translate('+(L-36)+','+((Tp+B)/2)+') rotate(-90)" text-anchor="middle" fill="'+t.ink+'">'+esc(label)+'</text>';return s;}

BH.box=function(o){var t=T(o),D=BH.sets[t.set||'il6'],L=54,R=t.w-12,Tp=t.title?40:22,B=t.h-(t.ns===false?34:50),lo=D.lo,hi=D.hi,s=svgOpen(t);if(!t.labels)t.labels=D.labels;if(!t.ylab)t.ylab=D.ylab;
 if(t.title)s+=txt(L,22,t.title,t,'font-weight="600" font-size="'+(t.fs+2)+'"');
 s+=axisY(t,L,R,Tp,B,lo,hi,D.step,t.ylab);
 var n=D.g.length,bw=(R-L)/n;
 D.g.forEach(function(g,i){var cx=L+bw*(i+.5),c=t.pal[i%t.pal.length],Y=function(v){return B-(v-lo)/(hi-lo)*(B-Tp);};
  var hw0=0;var q1=q(g.v,.25),q2=q(g.v,.5),q3=q(g.v,.75),mn=Math.min.apply(0,g.v),mx=Math.max.apply(0,g.v),hw=Math.min(46,bw*.28);
  if(t.violin){var path="M"+cx+","+Y(mx+.3);var pts=[];for(var k=0;k<=16;k++){var v=mx+.3-(mx-mn+.6)*k/16,d=0;g.v.forEach(function(x){d+=Math.exp(-Math.pow((x-v)/.35,2));});pts.push([v,d]);}
   var dm=Math.max.apply(0,pts.map(function(p){return p[1];}));var a=pts.map(function(p){return (cx+p[1]/dm*hw*1.2)+","+Y(p[0]);}),b=pts.slice().reverse().map(function(p){return (cx-p[1]/dm*hw*1.2)+","+Y(p[0]);});
   s+='<path d="M'+a.join("L")+"L"+b.join("L")+'Z" fill="'+c+'" fill-opacity=".28" stroke="'+c+'" stroke-width="1.5"/>';
   s+='<line x1="'+(cx-10)+'" x2="'+(cx+10)+'" y1="'+Y(q2)+'" y2="'+Y(q2)+'" stroke="'+c+'" stroke-width="3"/>';}
  else{s+='<line x1="'+cx+'" x2="'+cx+'" y1="'+Y(mx)+'" y2="'+Y(mn)+'" stroke="'+c+'" stroke-width="1.5"/>';
   s+='<rect x="'+(cx-hw)+'" y="'+Y(q3)+'" width="'+hw*2+'" height="'+(Y(q1)-Y(q3))+'" fill="'+c+'" fill-opacity="'+(t.fillop==null?.22:t.fillop)+'" stroke="'+c+'" stroke-width="1.6" rx="'+(t.rx||0)+'"/>';
   s+='<line x1="'+(cx-hw)+'" x2="'+(cx+hw)+'" y1="'+Y(q2)+'" y2="'+Y(q2)+'" stroke="'+c+'" stroke-width="2.6"/>';}
  if(t.points!==false)g.v.forEach(function(v,j){s+='<circle cx="'+(cx+(j-(g.v.length-1)/2)*hw*1.5/g.v.length)+'" cy="'+Y(v)+'" r="'+(t.r||3.4)+'" fill="'+c+'" stroke="'+t.bg+'" stroke-width="1"/>';});
  s+=txt(cx,B+18,(t.labels||["Vehicle","Drug A","Drug B"])[i],t,'text-anchor="middle" font-weight="500"');
  if(t.ns!==false)s+=txt(cx,B+34,"n = "+g.v.length,t,'text-anchor="middle" opacity=".6" font-size="'+(t.fs-1)+'"');});
 if(t.p!==false){var x1=L+bw*.5,x2=L+bw*1.5,y=Tp+8;s+='<path d="M'+x1+','+(y+8)+'V'+y+'H'+x2+'V'+(y+8)+'" fill="none" stroke="'+t.ink+'" stroke-width="1"/>'+txt((x1+x2)/2,y-5,D.p,t,'text-anchor="middle" font-size="'+(t.fs-1)+'"');}
 return s+'</svg>';};

BH.volcano=function(o){var t=T(o),L=48,R=t.w-14,Tp=t.title?40:16,B=t.h-40,s=svgOpen(t),X=function(v){return L+(v+3)/6*(R-L);},Y=function(v){return B-Math.min(v,13)/13*(B-Tp);};
 if(t.title)s+=txt(L,22,t.title,t,'font-weight="600" font-size="'+(t.fs+2)+'"');
 s+=axisY(t,L,R,Tp,B,0,12,4,"−log10 padj");
 [-2,-1,0,1,2].forEach(function(v){s+=txt(X(v),B+16,v,t,'text-anchor="middle" opacity=".75"');});
 s+=txt((L+R)/2,B+32,t.xlab||"log2 fold change, drug A vs vehicle (24 h)",t,'text-anchor="middle"');
 s+='<line x1="'+L+'" x2="'+R+'" y1="'+Y(1.3)+'" y2="'+Y(1.3)+'" stroke="'+t.ink+'" stroke-dasharray="3 3" opacity=".35"/>';
 BH.de.slice().reverse().forEach(function(d){var lp=-Math.log10(d[2]),sig=d[2]<.05&&Math.abs(d[1])>1,c=!sig?t.grid:(d[1]>0?t.pal[1]:t.pal[2]);s+='<circle cx="'+X(d[1])+'" cy="'+Y(lp)+'" r="'+(sig?3.6:2.4)+'" fill="'+c+'" fill-opacity="'+(sig?.95:.8)+'"/>';});
 BH.de.slice(0,t.top||8).forEach(function(d,i){var x=X(d[1]),y=Y(-Math.log10(d[2])),dx=d[1]>0?8:-8;s+=txt(x+dx,y-4-(i%2)*6,d[0],t,'font-size="'+(t.fs-1)+'" font-weight="600" text-anchor="'+(d[1]>0?"start":"end")+'" style="paint-order:stroke;stroke:'+t.bg+';stroke-width:3px"');});
 return s+'</svg>';};

BH.pca=function(o){var t=T(o),L=44,R=t.w-14,Tp=t.title?40:16,B=t.h-38,s=svgOpen(t),X=function(v){return L+(v+26)/52*(R-L);},Y=function(v){return B-(v+20)/36*(B-Tp);};
 if(t.title)s+=txt(L,22,t.title,t,'font-weight="600" font-size="'+(t.fs+2)+'"');
 [-20,0,20].forEach(function(v){s+='<line x1="'+X(v)+'" x2="'+X(v)+'" y1="'+Tp+'" y2="'+B+'" stroke="'+t.grid+'"/>';});
 [-15,0,15].forEach(function(v){s+='<line x1="'+L+'" x2="'+R+'" y1="'+Y(v)+'" y2="'+Y(v)+'" stroke="'+t.grid+'"/>';});
 s+=txt((L+R)/2,B+28,"PC1 (41.2%)",t,'text-anchor="middle"')+'<text transform="translate('+(L-18)+','+((Tp+B)/2)+') rotate(-90)" text-anchor="middle" fill="'+t.ink+'">PC2 (17.8%)</text>';
 BH.pcs.forEach(function(p){var c=t.pal[p.t],x=X(p.x),y=Y(p.y);s+=p.b?'<rect x="'+(x-4)+'" y="'+(y-4)+'" width="8" height="8" fill="'+c+'" stroke="'+t.bg+'"/>':'<circle cx="'+x+'" cy="'+y+'" r="4.6" fill="'+c+'" stroke="'+t.bg+'"/>';});
 ["Vehicle","Drug A","Drug B"].forEach(function(n,i){s+='<circle cx="'+(R-70)+'" cy="'+(Tp+10+i*16)+'" r="4.5" fill="'+t.pal[i]+'"/>'+txt(R-60,Tp+14+i*16,n,t,'font-size="'+(t.fs-1)+'"');});
 return s+'</svg>';};

BH.heat=function(o){var t=T(o),genes=["IL6","CXCL8","TNF","IL1B","CCL2","PTGS2","SOCS3","ICAM1","NFKBIA","KLF2","TXNIP","PER1"],L=58,Tp=t.title?40:14,R=t.w-10,B=t.h-26,cols=18,cw=(R-L)/cols,rh=(B-Tp)/genes.length,s=svgOpen(t);
 if(t.title)s+=txt(L,22,t.title,t,'font-weight="600" font-size="'+(t.fs+2)+'"');
 var hot=t.hot||"#c92a2a",cold=t.cold||"#1864ab";
 genes.forEach(function(g,gi){var fc=BH.de.find(function(d){return d[0]===g;})[1];s+=txt(L-6,Tp+rh*gi+rh/2+4,g,t,'text-anchor="end" font-size="'+(t.fs-1)+'"');
  for(var j=0;j<cols;j++){var grp=Math.floor(j/6),z=(grp===1?fc:grp===2?fc*.4:-fc*.35)+norm()*.35,a=Math.min(1,Math.abs(z)/2.2);s+='<rect x="'+(L+j*cw)+'" y="'+(Tp+gi*rh)+'" width="'+(cw-1)+'" height="'+(rh-1)+'" fill="'+(z>0?hot:cold)+'" fill-opacity="'+(.08+a*.9).toFixed(2)+'"/>';}});
 ["Vehicle","Drug A","Drug B"].forEach(function(n,i){s+='<rect x="'+(L+i*6*cw)+'" y="'+(B+4)+'" width="'+(6*cw-2)+'" height="5" fill="'+t.pal[i]+'"/>'+txt(L+i*6*cw+3*cw,B+21,n,t,'text-anchor="middle" font-size="'+(t.fs-1)+'"');});
 return s+'</svg>';};

BH.bar=function(o){var t=T(o),L=56,R=t.w-10,Tp=t.title?40:18,B=t.h-44,s=svgOpen(t),hi=50000,Y=function(v){return B-v/hi*(B-Tp);};
 if(t.title)s+=txt(L,22,t.title,t,'font-weight="600" font-size="'+(t.fs+2)+'"');
 s+=axisY(t,L,R,Tp,B,0,hi,10000,"");s+='<text transform="translate(14,'+((Tp+B)/2)+') rotate(-90)" text-anchor="middle" fill="'+t.ink+'">Luminescence (RLU)</text>';
 var gw=(R-L)/BH.lum.length;BH.lum.forEach(function(d,i){var x=L+gw*i+gw*.18,bw=gw*.3;[d[1],d[2]].forEach(function(v,k){s+='<rect x="'+(x+k*bw)+'" y="'+Y(v)+'" width="'+(bw-2)+'" height="'+(B-Y(v))+'" fill="'+(k?t.pal[1]:t.pal[0])+'" rx="'+(t.rx||0)+'"/>';});
  s+=txt(L+gw*(i+.5),B+16,d[0].replace("pRep-",""),t,'text-anchor="middle" font-size="'+(t.fs-1)+'"');});
 s+='<rect x="'+(R-130)+'" y="'+(Tp)+'" width="10" height="10" fill="'+t.pal[0]+'"/>'+txt(R-115,Tp+9,"unstimulated",t,'font-size="'+(t.fs-1)+'"')+'<rect x="'+(R-130)+'" y="'+(Tp+16)+'" width="10" height="10" fill="'+t.pal[1]+'"/>'+txt(R-115,Tp+25,"+ LPS",t,'font-size="'+(t.fs-1)+'"');
 return s+'</svg>';};

BH.line=function(o){var t=T(o),L=50,R=t.w-60,Tp=t.title?40:16,B=t.h-40,s=svgOpen(t),X=function(c){return L+(Math.log10(c)+2)/3.5*(R-L);},Y=function(v){return B-v/110*(B-Tp);};
 if(t.title)s+=txt(L,22,t.title,t,'font-weight="600" font-size="'+(t.fs+2)+'"');
 s+=axisY(t,L,R,Tp,B,0,100,25,t.ylab||"Viability (%)");
 [0.01,0.1,1,10].forEach(function(c){s+=txt(X(c),B+16,c,t,'text-anchor="middle" opacity=".75"');});s+=txt((L+R)/2,B+32,"Concentration (µM)",t,'text-anchor="middle"');
 ["a","b"].forEach(function(k,i){var c=t.pal[i+1],d=BH.dose.map(function(p){return X(p.c)+","+Y(p[k]);});s+='<polyline points="'+d.join(" ")+'" fill="none" stroke="'+c+'" stroke-width="2.4"/>';BH.dose.forEach(function(p){s+='<circle cx="'+X(p.c)+'" cy="'+Y(p[k])+'" r="3.5" fill="'+c+'"/>';});
  var last=BH.dose[BH.dose.length-1];s+=txt(R+6,Y(last[k])+4,i?"Drug B":"Drug A",t,'fill="'+c+'" font-weight="600"');});
 return s+'</svg>';};

/* Fill every [data-fig] element. Colours come from data attributes or CSS variables on the element. */
BH.draw=function(root){(root||document).querySelectorAll("[data-fig]").forEach(function(el){var cs=getComputedStyle(el),v=function(n,d){var x=cs.getPropertyValue(n).trim();return x||d;};
 var o={w:+el.dataset.w||Math.max(240,el.clientWidth),h:+el.dataset.h||Math.max(160,el.clientHeight),ink:v("--fink","#1d1d1f"),grid:v("--fgrid","#dcdce0"),bg:v("--fbg","#fff"),font:v("--ffont","Inter, system-ui, sans-serif"),fs:+v("--ffs","12"),
  pal:[v("--f1","#7a7f87"),v("--f2","#d6336c"),v("--f3","#1c7ed6"),v("--f4","#2b8a3e"),v("--f5","#f08c00"),v("--f6","#ae3ec9"),v("--f7","#adb5bd")],hot:v("--fhot",""),cold:v("--fcold",""),title:el.dataset.title,violin:el.dataset.violin==="1",ns:el.dataset.ns!=="0",p:el.dataset.p!=="0",points:el.dataset.points!=="0",rx:+(el.dataset.rx||0),top:+(el.dataset.top||8),set:el.dataset.set,ylab:el.dataset.ylab,xlab:el.dataset.xlab};
 if(!o.hot)delete o.hot;if(!o.cold)delete o.cold;el.innerHTML=BH[el.dataset.fig](o);});};

/* Page chrome: a slim bar back to the gallery, then the 1280px design scaled to fit. */
BH.chrome=function(id){var i=BH.pages.findIndex(function(p){return p[0]===id;}),p=BH.pages[i],prev=BH.pages[(i+19)%20],next=BH.pages[(i+1)%20];
 var st=document.createElement("style");st.textContent='.bhnav{position:sticky;top:0;z-index:99;display:flex;gap:12px;align-items:center;flex-wrap:wrap;padding:8px max(16px,2vw);background:#111;color:#eee;font:13px/1.4 system-ui,sans-serif}.bhnav a{color:#fff;text-decoration:none;padding:4px 10px;border:1px solid #444;border-radius:6px;white-space:nowrap}.bhnav a:hover{background:#333}.bhnav b{font-weight:600}.bhnav span{opacity:.7;flex:1 1 200px;min-width:0}.bhnav i{font-style:normal}@media(max-width:760px){.bhnav span{display:none}.bhnav i{display:none}.bhnav b{flex:1}}.stage{width:1280px;margin:0 auto;transform-origin:top left}';document.head.appendChild(st);
 var n=document.createElement("nav");n.className="bhnav";n.innerHTML='<a href="index.html">All mock-ups</a><b>'+(i+1)+' of 20 · '+esc(p[1])+'</b><span>'+esc(p[2])+'</span><a href="'+prev[0]+'.html" aria-label="Previous: '+esc(prev[1])+'">← <i>'+esc(prev[1])+'</i></a><a href="'+next[0]+'.html" aria-label="Next: '+esc(next[1])+'"><i>'+esc(next[1])+'</i> →</a>';document.body.prepend(n);
 function fit(){var s=document.querySelector(".stage");if(!s)return;var k=Math.min(1,(document.documentElement.clientWidth)/1280);s.style.zoom=k<1?k:"";}
 addEventListener("resize",fit);fit();
 document.addEventListener("keydown",function(e){if(e.target.closest("input,textarea,[contenteditable]"))return;if(e.key==="ArrowRight")location.href=next[0]+".html";if(e.key==="ArrowLeft")location.href=prev[0]+".html";});};
BH._={txt:txt,svgOpen:svgOpen,T:T,axisY:axisY,q:q,norm:norm,rnd:rnd,esc:esc};
BH.init=function(id){BH.chrome(id);BH.draw();};
})();

/* More domains: clinical (Kaplan-Meier, forest), genetics (Manhattan, lollipop), microbiome (taxa), flow cytometry. */
(function(){var BH=window.BH,_=BH._,txt=_.txt,svgOpen=_.svgOpen,T=_.T,axisY=_.axisY,norm=_.norm,rnd=_.rnd;
function head(t,s,L){if(t.title)s+=txt(L,22,t.title,t,'font-weight="600" font-size="'+(t.fs+2)+'"');return s;}
BH.km=function(o){var t=T(o),L=54,R=t.w-104,Tp=t.title?40:16,B=t.h-(t.risk===false?40:96),s=svgOpen(t),X=function(m){return L+m/36*(R-L);},Y=function(p){return B-p*(B-Tp);};s=head(t,s,L);
 s+=axisY(t,L,R,Tp,B,0,1,.25,"");s+='<text transform="translate(16,'+((Tp+B)/2)+') rotate(-90)" text-anchor="middle" fill="'+t.ink+'">Overall survival</text>';
 [0,6,12,18,24,30,36].forEach(function(m){s+=txt(X(m),B+16,m,t,'text-anchor="middle" opacity=".75"');});s+=txt((L+R)/2,B+32,"Months since randomisation",t,'text-anchor="middle"');
 var arms=[{n:"Biomarker +",h:.022,c:t.pal[1]},{n:"Biomarker −",h:.055,c:t.pal[2]||t.pal[0]}];
 arms.forEach(function(a,ai){var p=1,d="M"+X(0)+","+Y(1),m=0;while(m<36){var st=1+rnd()*2.5;m=Math.min(36,m+st);p*=Math.exp(-a.h*st*(0.8+rnd()*.5));d+="H"+X(m)+"V"+Y(p);if(rnd()<.35)s+='<line x1="'+X(m)+'" x2="'+X(m)+'" y1="'+(Y(p)-4)+'" y2="'+(Y(p)+4)+'" stroke="'+a.c+'"/>';}
  s+='<path d="'+d+'" fill="none" stroke="'+a.c+'" stroke-width="2.4"/>'+txt(R+6,Y(p)+4,a.n,t,'fill="'+a.c+'" font-weight="600"');
  if(t.risk!==false){s+=txt(L-18,B+66+ai*16,a.n.replace("Biomarker ","BM"),t,'text-anchor="end" fill="'+a.c+'" font-size="'+(t.fs-1)+'"');[0,6,12,18,24,30,36].forEach(function(mm){s+=txt(X(mm),B+66+ai*16,Math.round(120*Math.exp(-a.h*mm*1.1)),t,'text-anchor="middle" font-size="'+(t.fs-1)+'"');});}});
 if(t.risk!==false)s+=txt(L,B+50,"Number at risk",t,'font-size="'+(t.fs-1)+'" opacity=".7"');
 s+=txt(X(20),Y(.93),"HR 0.42 (95% CI 0.29–0.61), log-rank p < 0.001",t,'font-size="'+(t.fs-1)+'"');
 return s+'</svg>';};
BH.forest=function(o){var t=T(o),rows=[["All patients",.62,.51,.75,412],["Age < 65",.58,.44,.77,231],["Age ≥ 65",.68,.51,.91,181],["Female",.60,.45,.80,198],["Male",.64,.49,.84,214],["PD-L1 ≥ 50%",.44,.31,.63,147],["PD-L1 < 50%",.79,.62,1.01,265],["ECOG 0",.57,.43,.76,226],["ECOG 1",.69,.53,.90,186]],L=t.w*.34,R=t.w-118,Tp=t.title?44:20,rh=(t.h-Tp-36)/rows.length,s=svgOpen(t),lx=function(v){return L+(Math.log(v)-Math.log(.25))/(Math.log(2)-Math.log(.25))*(R-L);};s=head(t,s,10);
 s+='<line x1="'+lx(1)+'" x2="'+lx(1)+'" y1="'+Tp+'" y2="'+(t.h-30)+'" stroke="'+t.ink+'" opacity=".5"/>';
 [.25,.5,1,2].forEach(function(v){s+=txt(lx(v),t.h-14,v,t,'text-anchor="middle" opacity=".75"');});
 s+=txt(R+10,Tp-6,"HR (95% CI)",t,'font-size="'+(t.fs-1)+'" opacity=".7"')+txt(10,Tp-6,"Subgroup",t,'font-size="'+(t.fs-1)+'" opacity=".7"');
 rows.forEach(function(r,i){var y=Tp+rh*i+rh/2,c=i?t.pal[2]||t.ink:t.pal[1];s+=txt(10,y+4,r[0]+"  ("+r[4]+")",t,i?'':'font-weight="600"');s+='<line x1="'+lx(r[2])+'" x2="'+lx(r[3])+'" y1="'+y+'" y2="'+y+'" stroke="'+c+'" stroke-width="1.6"/>';
  s+=i?'<rect x="'+(lx(r[1])-4-r[4]/80)+'" y="'+(y-4-r[4]/80)+'" width="'+(8+r[4]/40)+'" height="'+(8+r[4]/40)+'" fill="'+c+'"/>':'<path d="M'+lx(r[2])+','+y+'L'+lx(r[1])+','+(y-7)+'L'+lx(r[3])+','+y+'L'+lx(r[1])+','+(y+7)+'Z" fill="'+c+'"/>';
  s+=txt(R+10,y+4,r[1].toFixed(2)+" ("+r[2].toFixed(2)+"–"+r[3].toFixed(2)+")",t,'font-size="'+(t.fs-1)+'"');});
 s+=txt(lx(.5),t.h-1,"← favours drug",t,'text-anchor="middle" font-size="'+(t.fs-2)+'" opacity=".6"')+txt(lx(1.5),t.h-1,"favours placebo →",t,'text-anchor="middle" font-size="'+(t.fs-2)+'" opacity=".6"');
 return s+'</svg>';};
BH.manhattan=function(o){var t=T(o),L=44,R=t.w-10,Tp=t.title?40:14,B=t.h-34,s=svgOpen(t),hi=14,Y=function(v){return B-Math.min(v,hi)/hi*(B-Tp);},len=[248,242,198,190,181,171,159,145,138,134,135,133,114,107,102,90,83,80,59,64,47,51],tot=len.reduce(function(a,b){return a+b;}),off=0;s=head(t,s,L);
 s+=axisY(t,L,R,Tp,B,0,hi,4,"−log10 p");
 var peaks={2:[60,11.5,"IL23R"],6:[32,13.2,"HLA-DQA1"],10:[64,9.1,"NKX2-3"],16:[50,10.4,"NOD2"]};
 len.forEach(function(n,ci){var x0=L+off/tot*(R-L),w=n/tot*(R-L),c=ci%2?t.pal[2]||t.pal[0]:t.pal[0],k=Math.round(n/2.2);for(var i=0;i<k;i++){var p=-Math.log10(Math.max(1e-9,rnd()))*.9;var x=x0+rnd()*w;s+='<circle cx="'+x.toFixed(1)+'" cy="'+Y(p).toFixed(1)+'" r="1.7" fill="'+c+'" fill-opacity=".8"/>';}
  var pk=peaks[ci+1];if(pk){var px=x0+pk[0]/n*w;for(var j=0;j<14;j++){var pv=pk[1]*(1-Math.abs(j-7)/8)+norm()*.4;s+='<circle cx="'+(px+(j-7)*1.6).toFixed(1)+'" cy="'+Y(pv).toFixed(1)+'" r="2.4" fill="'+t.pal[1]+'"/>';}s+=txt(px+6,Y(pk[1])-6,pk[2],t,'font-size="'+(t.fs-1)+'" font-style="italic" font-weight="600"');}
  if(ci<9||ci%2===0)s+=txt(x0+w/2,B+15,ci+1,t,'text-anchor="middle" font-size="'+(t.fs-2)+'" opacity=".75"');off+=n;});
 s+='<line x1="'+L+'" x2="'+R+'" y1="'+Y(7.3)+'" y2="'+Y(7.3)+'" stroke="'+t.pal[1]+'" stroke-dasharray="4 3" opacity=".7"/>'+txt(R-4,Y(7.3)-4,"5e-8",t,'text-anchor="end" font-size="'+(t.fs-2)+'"');
 s+=txt((L+R)/2,B+29,"Chromosome",t,'text-anchor="middle"');return s+'</svg>';};
BH.taxa=function(o){var t=T(o),tx=["Bacteroides","Faecalibacterium","Prevotella","Escherichia","Bifidobacterium","Ruminococcus","Other"],L=44,R=t.w-(t.w>380?128:10),Tp=t.title?40:14,B=t.h-34,s=svgOpen(t),ns=12,bw=(R-L)/ns;s=head(t,s,L);
 var dp=["#4c6ef5","#f08c00","#2b8a3e","#e03131","#ae3ec9","#1098ad","#adb5bd"],pal=dp.map(function(c,k){return t.pal[k]||c;});s+=axisY(t,L,R,Tp,B,0,100,25,"");s+='<text transform="translate(12,'+((Tp+B)/2)+') rotate(-90)" text-anchor="middle" fill="'+t.ink+'">Relative abundance (%)</text>';
 for(var i=0;i<ns;i++){var ibd=i>=6,w=[ibd?18:30,ibd?4:16,ibd?6:12,ibd?24:2,ibd?3:9,ibd?5:11,0].map(function(v){return Math.max(1,v+norm()*3.5);});var sum=w.slice(0,6).reduce(function(a,b){return a+b;});w[6]=Math.max(6,100-sum);var tot=w.reduce(function(a,b){return a+b;}),y=B;
  w.forEach(function(v,k){var h=v/tot*(B-Tp);s+='<rect x="'+(L+i*bw+1)+'" y="'+(y-h)+'" width="'+(bw-2)+'" height="'+h+'" fill="'+pal[k]+'"/>';y-=h;});}
 s+=txt(L+bw*3,B+16,"Healthy",t,'text-anchor="middle" font-weight="500"')+txt(L+bw*9,B+16,"Crohn's",t,'text-anchor="middle" font-weight="500"');
 if(t.w>380)tx.forEach(function(n,k){s+='<rect x="'+(R+10)+'" y="'+(Tp+k*17)+'" width="10" height="10" fill="'+pal[k]+'"/>'+txt(R+25,Tp+k*17+9,n,t,'font-size="'+(t.fs-1)+'" font-style="'+(k<6?"italic":"normal")+'"');});
 return s+'</svg>';};
BH.lollipop=function(o){var t=T(o),L=30,R=t.w-20,s=svgOpen(t),X=function(a){return L+a/189*(R-L);},base=t.h-48;s=head(t,s,L);
 var muts=[[12,48,"G12D/V/C"],[13,14,"G13D"],[61,22,"Q61H/L"],[117,4,""],[146,6,"A146T"],[22,2,""],[35,3,""],[59,2,""]];
 muts.forEach(function(m){var y=base-12-m[1]/48*(base-(t.title?60:30));s+='<line x1="'+X(m[0])+'" x2="'+X(m[0])+'" y1="'+base+'" y2="'+y+'" stroke="'+t.ink+'" opacity=".5"/><circle cx="'+X(m[0])+'" cy="'+y+'" r="'+(4+Math.sqrt(m[1]))+'" fill="'+t.pal[1]+'" stroke="'+t.bg+'"/>';if(m[2])s+=txt(X(m[0])+10+Math.sqrt(m[1]),y+4,m[2]+" ("+m[1]+")",t,'font-size="'+(t.fs-1)+'"');});
 s+='<rect x="'+L+'" y="'+base+'" width="'+(R-L)+'" height="12" rx="3" fill="'+t.grid+'"/><rect x="'+X(1)+'" y="'+(base-3)+'" width="'+(X(166)-X(1))+'" height="18" rx="4" fill="'+(t.pal[2]||t.pal[0])+'"/>'+txt((X(1)+X(166))/2,base+10,"Ras GTPase domain",t,'text-anchor="middle" fill="#fff" font-size="'+(t.fs-1)+'"');
 [0,50,100,150,189].forEach(function(a){s+=txt(X(a),base+32,a,t,'text-anchor="middle" opacity=".7" font-size="'+(t.fs-1)+'"');});s+=txt(R,base+32,"",t);
 s+=txt(L,base+46,"KRAS (189 aa) · 101 tumours with a variant",t,'font-size="'+(t.fs-1)+'" opacity=".75"');return s+'</svg>';};
BH.flow=function(o){var t=T(o),L=48,R=t.w-12,Tp=t.title?40:14,B=t.h-36,s=svgOpen(t),X=function(v){return L+v*(R-L);},Y=function(v){return B-v*(B-Tp);};s=head(t,s,L);
 s+='<rect x="'+L+'" y="'+Tp+'" width="'+(R-L)+'" height="'+(B-Tp)+'" fill="none" stroke="'+t.grid+'"/>';
 var cl=[[.32,.28,.06,.05,500],[.62,.6,.07,.08,260],[.18,.12,.05,.05,140]];cl.forEach(function(c,ci){for(var i=0;i<c[4];i++){var x=c[0]+norm()*c[2],y=c[1]+norm()*c[3];if(x<0||x>1||y<0||y>1)continue;s+='<circle cx="'+X(x).toFixed(1)+'" cy="'+Y(y).toFixed(1)+'" r="1.3" fill="'+(ci===1?t.pal[1]:t.pal[0])+'" fill-opacity=".55"/>';}});
 s+='<path d="M'+X(.5)+','+Y(.47)+'L'+X(.78)+','+Y(.45)+'L'+X(.8)+','+Y(.78)+'L'+X(.52)+','+Y(.8)+'Z" fill="none" stroke="'+t.ink+'" stroke-width="1.5"/>'+txt(X(.8)+6,Y(.8)+4,"CD4+ IFNγ+ 18.4%",t,'font-weight="600" font-size="'+(t.fs-1)+'"');
 s+=txt((L+R)/2,B+26,"CD4 (BV421)",t,'text-anchor="middle"')+'<text transform="translate(18,'+((Tp+B)/2)+') rotate(-90)" text-anchor="middle" fill="'+t.ink+'">IFNγ (PE)</text>';return s+'</svg>';};
})();
