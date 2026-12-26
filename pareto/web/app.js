'use strict';
const $=s=>document.getElementById(s);
const E=JSON.parse($('evidence').textContent), M=E.models;
const sourceOrder=['historical','replica','external','transfer','validation'];
let panel='validation',weight='deployed',clock='cpu',chart='scatter',points=[];
let lang=location.hash==='#en'?'en':'es',selected=[],chosen=0;
const tr=(es,en)=>lang==='es'?es:en;
const fmt=(v,n=2)=>v.toLocaleString(tr('es-AR','en-US'),{minimumFractionDigits:n,maximumFractionDigits:n});
const pc=(v,n=2)=>fmt(v,n)+tr('\u00a0%','%');
const drop=(a,x)=>100*(a-x)/a;
const change=v=> (Math.abs(v)<.005?'':v>0?'−':'+')+pc(Math.abs(v));
const interval=a=>fmt(a[0])+'–'+pc(a[1]);
const clockName=()=>clock==='cpu'?'CPU':tr('Tiempo transcurrido','Elapsed time');
const labels={
 study:['Informe P1','P1 report'],uncertainty:['Intervalos por artista y controles','Artist intervals and checks'],
 scatter:['Archivo y tiempo','File and time'],bars:['Solo archivo','File only'],
 compare:['Comparación','Comparison'],library:['Colecciones','Collections'],method:['Método','Method'],
 test:['Compresión de audio','Audio compression'],set:['Muestra','Sample'],clock:['Tiempo','Time'],weight:['Peso del modelo','Model size'],
 dimension:['Costo por recurso','Resource'],reduction:['Cambio','Change'],scale:['Costo relativo a Meta','Cost relative to Meta'],
 libtitle:['El resultado en cada colección','Results by collection'],files:['Datos individuales','Track data'],
 inspect:['Pista por pista','Track by track'],download:['Bajar CSV','Save CSV'],
 account:['Peso del modelo','Model accounting'],weighttitle:['Qué se instala y qué se usa','Installed and active weights'],
 weighttext:['El modelo oficial trae 16 niveles. En esta configuración de 6 kb/s solo usa cuatro. DuoRVQ combina dos redes y guarda sus matrices en enteros de 8 bits. Elegí una fila para cambiar la comparación.','The official model ships with 16 levels and uses only four at 6 kb/s. DuoRVQ combines two networks and stores their matrices as 8-bit integers. Select a row to change the comparison.'],
 modelnote:['MB decimales. Los pesos instalados incluyen encabezados y escalas. El cálculo de cuatro niveles cuenta solo los tensores float32 del LM que entran en la operación. No hay una descarga oficial de ese tamaño en esta prueba. Las cifras excluyen la memoria de trabajo.','Decimal MB. Installed weights include headers and scales. The four-level estimate counts only the LM’s active float32 tensors. This estimate is hypothetical. Working memory is outside the comparison.'],
 methodtitle:['Cómo se midió','How we measured it'],methodlead:['Reproducir los resultados a partir de los registros no requiere música ni modelos. Para comprimir audio propio, make weights descarga los pesos de DuoRVQ. Repetir el estudio completo requiere además las grabaciones originales.','Auditing the measurements requires neither music nor models. To compress your own audio, make weights downloads the DuoRVQ weights. Repeating the full study also requires the original recordings.'],
 verify:['Desde la raíz del repo','From the repository root'],copy:['Copiar','Copy'],
 paper:['Preprint','Preprint'],supplement:['Suplemento','Supplement'],
 mpJump:['Ver los 20 temas antes y después del MP3 ↓','Explore the 20 tracks before and after MP3 ↓'],
 mpTag:['Prueba de formato · Pueblo Nuevo','Source test · Pueblo Nuevo'],
 mpTitle:['Los mismos 20 temas, antes y después del MP3','The same 20 tracks, before and after MP3'],
 mpSubset:['Selección','Selection'],mpTracks:['Qué pasó en cada tema','Track-by-track changes'],
 mpCosts:['Bytes, tiempo y peso de DuoRVQ frente a Meta','DuoRVQ vs Meta on bytes, time and weights'],
 p2report:['Prueba MP3 · P2','MP3 study · P2'],
 protocol:['Protocolo de tiempo','Playback protocol'],steps:['Reproducción','Reproduction'],
 offline:['Datos integrados · Funciona sin conexión','Embedded evidence · Works offline'],top:['Volver arriba ↑','Back to top ↑']
};
function nameOf(p){
 return ({historical:tr('Jamendo original','Original Jamendo'),replica:tr('Jamendo reservado','Reserved Jamendo'),external:'Pueblo Nuevo',transfer:'blocSonic',validation:tr('Validación conjunta','Validation library')})[p];
}
function budgets(){
 return {
  deployed:[tr('Predictor instalado','Installed predictor'),M.lm_bytes,M.ec6x_bytes,'MB',tr('Solo pesos en disco','Weights on disk')],
  base:[tr('Con EnCodec','With EnCodec'),M.shared_bytes+M.lm_bytes,M.shared_bytes+M.ec6x_bytes,'MB',tr('Incluye el modelo compartido','Includes the shared model')],
  params:[tr('Parámetros','Parameters'),M.lm_parameters,M.ec6x_parameters,'M',tr('Millones antes de cuantizar','Millions, before quantization')],
  active:[tr('LM de 4 niveles','Four-level LM'),M.lm_four_fp32_bytes,M.ec6x_bytes,'MB',tr('Estimación frente a EC6X instalado','Estimate vs. installed EC6X')]
 };
}
function select(id,items,value){
 const el=$(id);
 el.replaceChildren(...Object.entries(items).map(([v,label])=>new Option(label,v)));
 el.value=value;
}
function controls(){
 document.documentElement.lang=lang;
 document.querySelector('nav').setAttribute('aria-label',tr('Secciones','Sections'));
 document.querySelectorAll('[data-i]').forEach(el=>el.textContent=tr(...labels[el.dataset.i]));
 for(const l of ['en','es']) $(l).setAttribute('aria-pressed',lang===l);
 select('set',Object.fromEntries(sourceOrder.map(p=>[p,nameOf(p)+' · '+E.summary[p].bytes.n])),panel);
 select('clock',{cpu:'CPU',wall:tr('Reloj','Elapsed')},clock);
 if(E.local){
  document.querySelectorAll('.mp-link,#mp3').forEach(a=>a.hidden=true);
  document.querySelectorAll('section:not([hidden]) .section-tag span:first-child').forEach((n,i)=>n.textContent='0'+(i+1));
  $('command').textContent='make playback-analyze';
  document.querySelectorAll('#links a').forEach(a=>{if(a.dataset.i==='study')a.href='REPORT.md';else a.hidden=true});
  document.querySelector('.kicker span').textContent=tr('Repetición local','Local rerun');
 }
 select('weight',Object.fromEntries(Object.entries(budgets()).map(([k,v])=>[k,v[0]])),weight);
 $('prev').ariaLabel=tr('Pista anterior','Previous track');$('next').ariaLabel=tr('Pista siguiente','Next track');
 $('rank').ariaLabel=tr('Explorar las pistas','Browse the tracks');
 $('reveal').textContent=tr('Ver el desglose ↓','See breakdown ↓');
}
function costRow(title,desc,a,x,unit,precision=2){
 const start='<div class="metric row"><div><b>'+title+'</b><small>'+desc+'</small></div>';
 const v=drop(a,x),top=Math.max(a,x);
 const value=(brand,num,css)=>'<div class="value '+css+'"><em>'+brand+'</em>'+fmt(num,precision)+' <span>'+unit+'</span></div>';
 return start+value('Meta',a,'')+value('DuoRVQ',x,'duoval')+
 '<div class="bars" aria-hidden="true"><i style="--w:'+(a/top*100)+'%"></i><i style="--w:'+(x/top*100)+'%"></i></div><div class="saving '+(v<0?'loss':'')+'">'+change(v).replace('%','<span>%</span>')+'</div></div>';
}
function signal(data){
 const values=data.map(r=>drop(r.lm_bytes,r.ec6x_bytes));
 const m=Math.max(...values.map(Math.abs),1),w=460/data.length;
 const marks=values.map((g,i)=>{
  const y=54*Math.abs(g)/m;
  return '<path class="bar" style="--delay:'+Math.round(i*320/values.length)+'ms" d="M'+((i+.5)*w).toFixed(2)+' '+(60-y).toFixed(2)+'v'+(2*y).toFixed(2)+'" stroke="'+(g>=0?'var(--signal)':'var(--ink)')+'" stroke-width="'+Math.max(.85,.65*w).toFixed(2)+'"/>';
 });
 $('signal').innerHTML='<path d="M0 60H460" stroke="var(--line)"/>'+marks.join('');
 $('signal-caption').innerHTML='<span>'+tr('Ahorro en bytes por pista','File savings per track')+'</span><b>'+data.length+' '+tr('pistas','tracks')+' · '+tr('máx. ','max ')+pc(Math.max(...values),1)+'</b>';
}
function comparison(){
 const s=E.summary[panel], f=s.bytes, t=s[clock], w=budgets()[weight];
 const a=t.lm_sum/t.n, x=t.ec6x_sum/t.n;
 const dn=tr('Media · ','Mean · ')+f.n+tr(' pistas',' tracks');
 const n=[f.gain>0,w[1]>w[2],a>x].filter(Boolean).length;
 $('standfirst').textContent=tr('Comparamos los archivos, el tiempo de decodificación y el peso del predictor con el modelo de lenguaje oficial de EnCodec. Ambos producen el mismo audio de EnCodec.',
 'We compare file size, decoding time and predictor size against the official EnCodec language model. Both deliver identical EnCodec audio.');
 $('metrics').innerHTML=costRow(tr('Archivo','File size'),dn,f.lm_sum/f.n/1000,f.ec6x_sum/f.n/1000,'kB')+
  costRow(tr('Decodificación','Decoding'),clockName()+' · '+dn.toLowerCase(),a,x,'s')+costRow(w[0],w[4],w[1]/1e6,w[2]/1e6,w[3]);
 $('score').textContent=n+'/3';
 $('verdict').textContent=n===3?tr('DuoRVQ tuvo menor costo en las tres medidas. En el tiempo, el lector es C++ y la referencia es Python/PyTorch.','DuoRVQ had the lower cost on all three measures. For time, its reader is C++ and the reference is Python/PyTorch.'):
  tr('DuoRVQ tiene menor costo en '+n+' de tres dimensiones.','DuoRVQ has a lower cost in '+n+' out of three dimensions.');
 let scope=tr('Cada pista dura 180 s. ','Each track is 180 s. ');
 scope+=tr('Tiempo '+(clock==='cpu'?'de CPU':'transcurrido')+' con síntesis incluida, un hilo en '+E.chip+'. ','Single-thread '+(clock==='cpu'?'CPU':'elapsed')+' time through synthesis on '+E.chip+'. ');
 scope+=({
  deployed:tr('Se cuenta el predictor oficial completo de 16 niveles.','This counts the complete 16-level official predictor.'),
  base:tr('Cada lado suma los mismos '+fmt(M.shared_bytes/1e6)+' MB de EnCodec.','Both sides include the same '+fmt(M.shared_bytes/1e6)+' MB EnCodec checkpoint.'),
  params:tr('EC6X usa más parámetros y guarda los pesos con menor precisión.','EC6X uses more parameters and stores weights at lower precision.'),
  active:tr('Se contrasta el paquete de EC6X con una estimación de los tensores activos de Meta. Solo cambia la cuenta del peso.','This compares installed EC6X with an estimate of active Meta tensors. Only the weight accounting changes.')
 })[weight];
 $('scope').textContent=scope;
 const stat=(label,value)=>'<div><span>'+label+'</span><b>'+value+'</b></div>';
 $('throughput').innerHTML=stat(tr('Menos bytes y tiempo','Smaller and faster'),t.joint_wins+' / '+t.n)+
  stat(tr('Mediana por pista','Median per track'),fmt(t.lm_median)+' → '+fmt(t.ec6x_median)+' s')+
  stat(tr('Velocidad de decodificación','Decoding speed'),fmt(t.lm_speed)+'× → '+fmt(t.ec6x_speed)+'×')+
  stat(tr('Tiempo total ahorrado','Total time saved'),fmt((t.lm_sum-t.ec6x_sum)/60,1)+' min');
}
function collections(){
 const v=E.summary.validation.bytes;
 $('lib-note').textContent=tr('En las '+v.n+' pistas nuevas, los archivos pasaron de '+fmt(v.lm_sum/1e6)+' a '+fmt(v.ec6x_sum/1e6)+' MB. El ahorro conjunto fue del '+pc(v.gain)+'. Elegí una fila para ver los datos.','Across '+v.n+' new tracks, files shrank from '+fmt(v.lm_sum/1e6)+' to '+fmt(v.ec6x_sum/1e6)+' MB. The combined saving was '+pc(v.gain)+'. Select a row to view it.');
 const titles=lang==='es'?['Colección','Pistas','LM · MB','EC6X · MB','Bytes ↓','CPU ↓']:['Collection','Tracks','LM · MB','EC6X · MB','Bytes ↓','CPU ↓'];
 if(clock==='wall')titles[5]=tr('Reloj ↓','Wall ↓');
 $('matrix').innerHTML='<div class="tr th">'+titles.map(s=>'<span>'+s+'</span>').join('')+'</div>'+sourceOrder.map(k=>{
  const s=E.summary[k],f=s.bytes,t=s[clock];
  return '<button class="tr" data-set="'+k+'" aria-pressed="'+(k===panel)+'"><span>'+nameOf(k)+'</span><span>'+f.n+'</span><i>'+fmt(f.lm_sum/1e6)+'</i><i>'+fmt(f.ec6x_sum/1e6)+'</i><b>'+pc(f.gain)+'</b><i>'+pc(t.gain)+'</i></button>';
 }).join('');
 $('ci-note').textContent=tr('La validación conjunta excluye Jamendo original. El ahorro compara los totales de la primera lectura. La velocidad indica cuántos segundos de audio se decodifican por segundo de '+(clock==='cpu'?'CPU':'reloj')+'.',
 'Validation excludes original Jamendo. Savings compare first-pass totals. Speed is given in seconds of audio per '+(clock==='cpu'?'CPU':'elapsed')+' second.');
 const evidence=E.decision.supported?
 tr('Las tres colecciones de validación cumplieron el criterio conjunto.','All three validation collections met the joint criterion.'):
 tr('El resultado no alcanzó el criterio conjunto en todas las colecciones.','The joint criterion was not met in all validation collections.');
 $('confidence').textContent=evidence+' '+tr('Para este control se usaron el archivo, la CPU y el predictor instalado. Las seis estimaciones de ahorro en archivo y CPU tienen intervalos ajustados por Bonferroni. El ajuste mantiene una cobertura conjunta nominal del 95 %. Los intervalos de Jamendo original y del tiempo transcurrido son del 95 % individual.','This check uses file size, CPU and the installed predictor. The six file and CPU savings intervals use a Bonferroni adjustment for nominal 95% family coverage. Original Jamendo and elapsed time have pointwise 95% intervals.');
 const row=(k,bytes,time,head='')=>'<div class="limits '+head+'"><span>'+k+'</span><span>'+bytes+'</span><span>'+time+'</span></div>';
 $('bands').innerHTML=row(tr('Colección','Collection'),tr('Archivo','File size'),clockName(),'head')+sourceOrder.slice(0,4).map(p=>{
  const f=E.summary[p].bytes,t=E.summary[p][clock];
  return row(nameOf(p),interval(f.adjusted||f.ci),interval(t.adjusted||t.ci));
 }).join('');
 const v0=E.sensitivity[panel],rep=v0.repeat_median[clock];
 $('sensitivity').textContent=nameOf(panel)+' · '+tr('Cuando Meta se ejecutó primero, el ahorro de tiempo fue del ','When Meta ran first, time savings were ')+pc(v0.first_lm[clock].gain)+tr('. Cuando DuoRVQ se ejecutó primero, fue del ','. When DuoRVQ ran first, savings were ')+pc(v0.first_ec6x[clock].gain)+tr('. Al tomar la mediana de tres lecturas por sistema en las '+rep.n+' pistas repetidas, el ahorro fue del ','. Using each system’s median of three readings on the '+rep.n+' repeated tracks, the saving was ')+pc(rep.gain)+'.';
}
function modelTable(){
 const titles=tr(['Criterio','Meta','DuoRVQ','Cambio'],['Accounting','Meta','DuoRVQ','Change']);
 $('budgets').innerHTML='<div class="budget th">'+titles.map(x=>'<span>'+x+'</span>').join('')+'</div>'+
 Object.entries(budgets()).map(([k,[label,a,x,unit,desc]])=>{
  const str=n=>'<span>'+fmt(n/1e6)+' <i>'+unit+'</i></span>';
  return '<button class="budget" aria-pressed="'+(weight===k)+'" data-weight="'+k+'"><span>'+label+'<small>'+desc+'</small></span>'+str(a)+str(x)+'<b>'+change(drop(a,x))+'</b></button>';
 }).join('');
}
function scatter(svg,W,H){
 const u=selected.map(r=>drop(r.lm_bytes,r.ec6x_bytes));
 const v=selected.map(r=>drop(r['lm_'+clock],r['ec6x_'+clock]));
 const range=(values,count)=>{
  const lo=Math.min(...values),hi=Math.max(...values),delta=Math.max(.05,(hi-lo)/count);
  const scale=10**Math.floor(Math.log10(delta));
  const step=([1,2,2.5,5,10].find(t=>t*scale>=delta)??10)*scale;
  const start=Math.floor(lo/step-.04)*step, end=Math.ceil(hi/step+.04)*step;
  return {start,end,step};
 };
 const xs=range(u,W<560?4:8),ys=range(v,H<240?3:4);
 const l=49,r=W-20,t=31,b=H-40;
 const X=a=>l+(a-xs.start)/(xs.end-xs.start)*(r-l);
 const Y=a=>b-(a-ys.start)/(ys.end-ys.start)*(b-t);
 const axis=(x,y,txt,align)=>'<text x="'+x+'" y="'+y+'" text-anchor="'+align+'">'+txt+'</text>';
 const grid=(x1,y1,x2,y2,heavy)=>'<path d="M'+x1+' '+y1+' L'+x2+' '+y2+'" fill="none" stroke="'+(heavy?'var(--ink)':'var(--line)')+'" stroke-width=".8"/>';
 const label=(a,s)=>fmt(a,Number.isInteger(s)?0:Number.isInteger(s*10)?1:2)+'%';
 let out=axis(1,13,tr('Ahorro de '+(clock==='cpu'?'CPU':'tiempo transcurrido'),clockName()+' savings'),'start')+axis(W-2,H-2,tr('Ahorro en bytes','File size savings'),'end');
 for(let a=xs.start;a<=xs.end+.00001;a+=xs.step)out+=grid(X(a),t,X(a),b,Math.abs(a)<1e-5)+axis(X(a),b+17,label(a,xs.step),'middle');
 for(let a=ys.start;a<=ys.end+.00001;a+=ys.step)out+=grid(l,Y(a),r,Y(a),Math.abs(a)<1e-5)+axis(l-7,Y(a)+4,label(a,ys.step),'end');
 points=u.map((d,i)=>[X(d),Y(v[i])]);
 for(const [i,[x,y]] of points.entries()){
  const col=u[i]>0&&v[i]>0?'var(--signal)':'var(--ink)';
  out+='<circle cx="'+x+'" cy="'+y+'" r="'+(W<500?2.4:3.6)+'" fill="'+col+'" fill-opacity=".7"/>';
 }
 const [x,y]=points[chosen];
 out+='<path d="M'+l+' '+y+'H'+x+'V'+b+'" fill="none" stroke="var(--ink)" stroke-dasharray="3 3"/>'+
 '<circle cx="'+x+'" cy="'+y+'" r="6" fill="var(--ink)" stroke="var(--paper)" stroke-width="2"/>';
 svg.innerHTML=out;
}
function plot(){
 const svg=$('plot'),W=svg.clientWidth,H=svg.clientHeight;
 if(!W||!selected.length)return;
 if(chart==='scatter')return scatter(svg,W,H);
 const gains=selected.map(r=>drop(r.lm_bytes,r.ec6x_bytes));
 const step=Math.max(5,Math.ceil(Math.max(...gains)/20)*5),hi=step*4,lo=Math.min(0,Math.floor(Math.min(...gains)/step)*step);
 const x=i=>45+(W-55)*(i+.5)/selected.length;
 const y=g=>17+(H-45)*(hi-g)/(hi-lo);
 const width=Math.max(1,Math.min((W-55)/gains.length*.77,12));
 const elem=(tag,atts,text='')=>'<'+tag+' '+atts+'>'+text+'</'+tag+'>';
 let out='';
 for(let t=lo;t<=hi;t+=step){
  out+=elem('path','d="M41 '+y(t)+'H'+(W-5)+'" stroke="var(--line)" stroke-width="0.85"');
  out+=elem('text','x="33" y="'+(y(t)+4)+'" text-anchor="end"',t+'%');
 }
 gains.forEach((g,i)=>{
  out+=elem('path','d="M'+x(i)+' '+y(0)+' V'+y(g)+'" stroke-width="'+width+'" stroke="'+(i===chosen?'var(--ink)':'var(--signal)')+'"');
 });
 const mean=E.summary[panel].bytes.gain;
 out+=elem('path','d="M41 '+y(mean)+'H'+(W-5)+'" stroke="var(--ink)" stroke-width="1.2" stroke-dasharray="4 4"');
 out+=elem('path','d="M'+x(chosen)+' 10V'+(H-23)+'" stroke="var(--ink)" stroke-width="1" opacity=".84"');
 out+=elem('circle','cx="'+x(chosen)+'" cy="'+y(gains[chosen])+'" r="4" fill="var(--ink)" stroke="var(--paper)" stroke-width="1.6"');
 out+=elem('text','x="45" y="'+(H-7)+'"',tr('Menor ahorro','Least saved'));
 out+=elem('text','x="'+(W-5)+'" y="'+(H-7)+'" text-anchor="end"',tr('Mayor ahorro','Most saved'));
 svg.innerHTML=out;
}
function inspect(i){
 chosen=Math.max(0,Math.min(selected.length-1,i));
 const item=selected[chosen],t=item['lm_'+clock],z=item['ec6x_'+clock];
 $('rank').value=chosen+1;
 $('rank').setAttribute('aria-valuetext',item.id+', '+pc(drop(item.lm_bytes,item.ec6x_bytes)));
 const col=(small,b,span,css='')=>'<div><small>'+small+'</small><b class="'+css+'">'+b+'</b><span>'+span+'</span></div>';
 $('track').innerHTML=col(tr('Pista ','Track ')+(chosen+1)+' / '+selected.length,item.id,nameOf(item.panel),'id')+
 col(tr('Archivo','File'),pc(drop(item.lm_bytes,item.ec6x_bytes)),fmt(item.lm_bytes,0)+' → '+fmt(item.ec6x_bytes,0)+' B')+
 col(clockName(),pc(drop(t,z)),fmt(t)+' → '+fmt(z)+' s')+
 col(tr('Audio de EnCodec','EnCodec audio'),tr('Idéntico','Identical'),'float32 · 48 kHz');
 plot();
}
function details(){
 const historical=E.historical.cpu;
 const port=E.historical.controls.meta8;
 const description=[
  [tr('Por qué importa la implementación','Why the implementation matters'),tr('En la tabla S3 del suplemento también se probó una versión local del LM con cálculo entero. En las mismas 12 pistas usó '+fmt(port.median_s)+' s de CPU de mediana y su predictor ocupó '+fmt(port.predictor_bytes/1e6)+' MB. Superó a DuoRVQ en ambos costos. Sus archivos ocuparon más bytes en promedio. La referencia de esta página es el LM oficial de Meta.','Table S3 of the supplement also tested a local integer port of the LM. It took a median of '+fmt(port.median_s)+' CPU seconds across the same 12 tracks and its predictor occupied '+fmt(port.predictor_bytes/1e6)+' MB. It beat DuoRVQ on both costs. Its files were larger on average. This page compares against the official Meta LM.')],
  [tr('Qué se conserva','What stays identical'),tr('Partimos de los mismos cuatro niveles de EnCodec a 48 kHz estéreo. El lector de EC6X recupera todos los índices y escalas. La síntesis produce exactamente las mismas muestras float32 que el lector de Meta. La primera codificación con EnCodec ya tiene pérdida respecto del máster.','The two systems start from the same four EnCodec levels at 48 kHz stereo. EC6X restores every index and scale. Synthesis yields exactly the same float32 samples as Meta’s reader. EnCodec’s initial encoding of the master is lossy.')],
  [tr('Qué cambia en DuoRVQ','What DuoRVQ changes'),tr('El perfil EC6X combina un predictor de ancho 320 con otro inicializado a partir del LM de Meta y ajustado con una corrección por nivel. Actualiza la mezcla con cada índice y codifica la pista en un flujo aritmético. La comparación incluye los cambios de predictor, adaptación y formato. No permite atribuir todo el ahorro al contexto del cuadro actual.','EC6X combines a width-320 predictor with a second predictor initialized from Meta’s LM and fine-tuned with a per-level correction. It updates its mixing weights for each index and codes a track as one arithmetic stream. The comparison includes changes in prediction, adaptation and framing. It cannot isolate the effect of within-frame context.')],
  [tr('Qué incluye el reloj','Inside the stopwatch'),tr('Los archivos y modelos ya están en memoria. Se mide la decodificación completa hasta la señal estéreo, con síntesis, en un hilo de CPU. Se excluyen la lectura del disco, la carga inicial, los controles externos de igualdad y la salida al parlante. En la prueba histórica de 12 pistas, las medianas fueron '+fmt(historical.lm_median)+' s con Meta y '+fmt(historical.ec6x_median)+' s con EC6X.','Models and files are in memory. We measure single-thread decoding through stereo waveform synthesis. The clock excludes disk reads, initial loading, external hash checks and speaker playback. In the historical 12-track benchmark, CPU medians were '+fmt(historical.lm_median)+' s with Meta and '+fmt(historical.ec6x_median)+' s with EC6X.')],
  [tr('Cómo se interpreta la ventaja de Pareto','Reading the Pareto result'),tr('El dominio entre dos sistemas exige que ninguno de los costos empeore y que al menos uno baje. Comparamos con el LM oficial de EnCodec 0.1.1 en CPU, implementado con Python y PyTorch. EC6X usa un lector nativo C++ y la misma síntesis. Otras precisiones, otro hardware o una implementación optimizada de Meta podrían cambiar el resultado. El estudio no establece la frontera global.','Pairwise Pareto dominance requires at least one lower cost and no higher costs. The reference is the official EnCodec 0.1.1 LM on CPU with Python and PyTorch. EC6X uses a native C++ reader and the same synthesis. Different precision, hardware or an optimized Meta implementation could change the result. This does not establish a global frontier.')],
  [tr('Qué se volvió a medir','What was measured again'),tr('El estudio P1 usa las mismas 366 pistas y agrega 96 pares de lecturas repetidas. Se verificaron '+E.decision.verified_outputs+' salidas contra la referencia. Se hicieron 50.000 remuestreos por artista en cada colección. El ahorro en archivos ya era conocido al fijar el protocolo de tiempos. Los intervalos de esta página complementan los del preprint.','P1 uses the same 366 tracks with 96 additional paired readings. We checked '+E.decision.verified_outputs+' outputs against the reference and ran 50,000 artist bootstrap draws per collection. File savings were already known when playback was planned. These intervals supplement the preprint.')],
  [tr('Qué sabemos del formato de origen','Source format'),tr('El ajuste y los dos paneles de Jamendo usaron MP3 a 320 kb/s. Pueblo Nuevo entregó 58 FLAC y 4 WAV. blocSonic entregó 49 FLAC. Solo en 20 grabaciones de Pueblo Nuevo medimos el cambio al pasar el mismo audio por MP3. El formato recibido no demuestra cómo se produjo cada máster.','Fitting and both Jamendo samples used 320 kb/s MP3. Pueblo Nuevo supplied 58 FLAC and 4 WAV files. blocSonic supplied 49 FLAC files. Only 20 Pueblo Nuevo tracks were measured after converting the same audio to MP3. A delivered format cannot establish a master’s production history.')],
  [tr('Por qué aparece también un 12,66 %','Why the preprint also reports 12.66%'),tr('EC6P era el perfil primario del primer estudio y ahorró 12,66 % en Jamendo original. Elegimos el perfil secundario EC6X tras observar su 14,46 %. Fijamos su protocolo de validación antes de medir los tamaños en las otras colecciones. Ninguna estimación nueva llegó al 14,46 %. En la tabla 1 del preprint, el intervalo ajustado para tres comparaciones lo incluyó solo en Jamendo reservado. En P1 ajustamos por seis comparaciones. Los intervalos más amplios también lo incluyen en Pueblo Nuevo.','EC6P was the original primary profile. It saved 12.66% on original Jamendo. We selected the secondary EC6X profile after observing 14.46%, then fixed the storage protocol before scoring the other panels. All three new estimates were below 14.46%. In Table 1 of the preprint, only the interval for reserved Jamendo included 14.46% after adjustment for three comparisons. P1 adjusts for six comparisons. Its wider intervals also include 14.46% for Pueblo Nuevo.')]
 ];
 $('notes').replaceChildren(...description.map(([title,body])=>{
  const el=document.createElement('details'),s=document.createElement('summary'),p=document.createElement('p');
  s.textContent=title;p.textContent=body;el.append(s,p);return el;
 }));
}
function update(){
 const id=selected[chosen]?.id,open=Array.from($('notes').children).map(el=>el.open);
 controls();comparison();collections();modelTable();details();pairedView();
 Array.from($('notes').children).forEach((n,i)=>n.open=!!open[i]);
 const current=E.records.filter(r=>panel==='validation'?r.panel!=='historical':r.panel===panel);
 signal(current);
 selected=current.slice().sort((a,b)=>drop(a.lm_bytes,a.ec6x_bytes)-drop(b.lm_bytes,b.ec6x_bytes));
 const f=E.summary[panel].bytes;
 $('plot-set').textContent=nameOf(panel)+' · '+selected.length;
 $('scatter').setAttribute('aria-pressed',chart==='scatter');$('bars').setAttribute('aria-pressed',chart==='bars');
 $('chart-note').textContent=chart==='scatter'?tr('Cada punto es una pista. Hacia la derecha se ahorran más bytes y hacia arriba, más tiempo. El naranja indica que bajaron ambos costos. Tocá un punto o usá las flechas.','Each dot is a track. Farther right means greater byte savings and higher means greater time savings. Orange indicates that both costs fell. Select a point or use the arrow keys.'):tr('Cada barra muestra el ahorro de una pista frente a Meta. La línea punteada marca el ahorro agregado ('+pc(f.gain)+'). Mové el cursor o usá las flechas para consultar cada archivo.','Each bar shows one track’s saving against Meta. The dashed line marks total savings ('+pc(f.gain)+'). Move the pointer or use the arrow keys to inspect a file.');
 const retained=selected.findIndex(r=>r.id===id);
 $('rank').max=selected.length;inspect(retained<0?Math.floor(selected.length/2):retained);
}
function focusComparison(id){
 $(id).focus({preventScroll:true});
 const section=$('costs');
 if(section.getBoundingClientRect().top<0)section.scrollIntoView({block:'start'});
}
$('set').onchange=e=>{panel=e.target.value;update()};
$('weight').onchange=e=>{weight=e.target.value;update()};
$('clock').onchange=e=>{clock=e.target.value;update()};
$('matrix').onclick=e=>{const el=e.target.closest('button');if(el){panel=el.dataset.set;update();focusComparison('set')}};
$('budgets').onclick=e=>{const el=e.target.closest('button');if(el){weight=el.dataset.weight;update();focusComparison('weight')}};
$('scatter').onclick=()=>{chart='scatter';update()};
$('bars').onclick=()=>{chart='bars';update()};
$('en').onclick=()=>{lang='en';update()};
$('es').onclick=()=>{lang='es';update()};
$('prev').onclick=()=>inspect(chosen-1);
$('next').onclick=()=>inspect(chosen+1);
$('rank').oninput=e=>inspect(Number(e.target.value)-1);
function pointer(e){
 const r=$('plot').getBoundingClientRect();
 if(chart==='scatter'){
  const a=e.clientX-r.left,b=e.clientY-r.top;
  let index=chosen,dist=Infinity;
  points.forEach(([x,y],i)=>{const d=(x-a)**2+(y-b)**2;if(d<dist){dist=d;index=i}});
  if(index!==chosen)inspect(index);
  return;
 }
 const rank=Math.floor((e.clientX-r.left-45)/(r.width-55)*selected.length);
 if(rank!==chosen)inspect(rank);
}
$('plot').onpointermove=pointer;$('plot').onclick=pointer;
$('csv').onclick=()=>{
 const names=['panel','id','artist','lm_bytes','ec6x_bytes','bytes_saved_pct','lm_cpu_s','ec6x_cpu_s','cpu_saved_pct','lm_wall_s','ec6x_wall_s','wall_saved_pct','first_decoder'];
 const cells=selected.map(r=>[r.panel,r.id,r.artist,r.lm_bytes,r.ec6x_bytes,drop(r.lm_bytes,r.ec6x_bytes).toFixed(6),r.lm_cpu,r.ec6x_cpu,drop(r.lm_cpu,r.ec6x_cpu).toFixed(6),r.lm_wall,r.ec6x_wall,drop(r.lm_wall,r.ec6x_wall).toFixed(6),r.first]);
 const raw=[names,...cells].map(row=>row.join(',')).join('\r\n')+'\r\n';
 const url=URL.createObjectURL(new Blob([raw],{type:'text/csv;charset=utf-8'})),a=document.createElement('a');
 a.href=url;a.download='DuoRVQ-'+panel+'.csv';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),2000);
};
$('copy').onclick=async()=>{
 const text=$('command').textContent;
 try{await navigator.clipboard.writeText(text);$('copy').textContent=tr('Copiado','Copied')}
 catch{const r=document.createRange(),s=getSelection();r.selectNodeContents($('command'));s.removeAllRanges();s.addRange(r);$('copy').textContent=/Mac|iPhone|iPad/.test(navigator.platform)?'⌘ C':'Ctrl+C'}
 setTimeout(()=>$('copy').textContent=tr(...labels.copy),1900);
};
window.addEventListener('resize',plot);
let previouslyOpen=[];
window.addEventListener('beforeprint',()=>{previouslyOpen=[...document.querySelectorAll('details[open]')];document.querySelectorAll('details').forEach(t=>t.open=true);plot()});
window.addEventListener('afterprint',()=>{document.querySelectorAll('details').forEach(t=>t.open=previouslyOpen.includes(t));plot()});
update();
